using System.Net;
using System.Net.Sockets;
using System.Text.RegularExpressions;

namespace SecureITHelpdesk.Desktop;

internal static class UrlPolicy
{
    private static readonly HttpClient ProbeClient = new(new HttpClientHandler
    {
        AllowAutoRedirect = false,
        UseProxy = false
    })
    {
        Timeout = TimeSpan.FromSeconds(7)
    };

    public static async Task<Uri> ValidateAndNormalizeAsync(string input, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(input))
            throw new InvalidOperationException("Enter the helpdesk URL or internal DNS name.");

        string candidate = input.Trim();
        if (!candidate.Contains("://", StringComparison.Ordinal))
            candidate = "http://" + candidate;

        if (!Uri.TryCreate(candidate, UriKind.Absolute, out Uri? uri))
            throw new InvalidOperationException("That URL is not valid. Example: http://192.168.1.50 or http://helpdesk.intranet");

        if (uri.Scheme is not ("http" or "https"))
            throw new InvalidOperationException("Only HTTP or HTTPS helpdesk URLs are allowed.");

        if (!string.IsNullOrEmpty(uri.UserInfo))
            throw new InvalidOperationException("URLs containing usernames or passwords are not allowed.");

        if (!string.IsNullOrEmpty(uri.Query) || !string.IsNullOrEmpty(uri.Fragment))
            throw new InvalidOperationException("Enter the server address only, without a query string or fragment.");

        if (uri.AbsolutePath is not ("/" or ""))
            throw new InvalidOperationException("Enter only the server origin, such as http://helpdesk.intranet, without a page path.");

        string host = uri.DnsSafeHost.Trim('[', ']');
        IPAddress[] addresses;
        if (IPAddress.TryParse(host, out IPAddress? literalAddress))
        {
            addresses = [literalAddress];
        }
        else
        {
            try
            {
                addresses = await Dns.GetHostAddressesAsync(host, cancellationToken)
                    .WaitAsync(TimeSpan.FromSeconds(5), cancellationToken);
            }
            catch (Exception ex) when (ex is SocketException or TimeoutException or OperationCanceledException)
            {
                if (ex is OperationCanceledException && cancellationToken.IsCancellationRequested) throw;
                throw new InvalidOperationException("The hostname could not be resolved. Check the DNS name and try again.");
            }
        }

        if (addresses.Length == 0 || addresses.Any(address => !IsPrivateOrLocal(address)))
            throw new InvalidOperationException(
                "For safety, the helpdesk address must resolve only to a private or local IP address. Public websites are blocked.");

        // Store the origin only: page paths are navigated by the helpdesk itself.
        return new Uri(uri.GetLeftPart(UriPartial.Authority) + "/", UriKind.Absolute);
    }

    public static bool IsPrivateOrLocal(IPAddress address)
    {
        if (address.IsIPv4MappedToIPv6)
            address = address.MapToIPv4();

        if (IPAddress.IsLoopback(address)) return true;

        if (address.AddressFamily == AddressFamily.InterNetwork)
        {
            byte[] b = address.GetAddressBytes();
            return b[0] == 10
                   || (b[0] == 172 && b[1] >= 16 && b[1] <= 31)
                   || (b[0] == 192 && b[1] == 168)
                   || (b[0] == 169 && b[1] == 254);
        }

        if (address.AddressFamily == AddressFamily.InterNetworkV6)
        {
            return address.IsIPv6UniqueLocal || address.IsIPv6LinkLocal;
        }

        return false;
    }

    public static bool IsSameOrigin(Uri expectedOrigin, string candidate)
    {
        if (!Uri.TryCreate(candidate, UriKind.Absolute, out Uri? actual)) return false;
        if (actual.Scheme == "about" && actual.AbsoluteUri == "about:blank") return true;
        return actual.Scheme.Equals(expectedOrigin.Scheme, StringComparison.OrdinalIgnoreCase)
               && actual.DnsSafeHost.Equals(expectedOrigin.DnsSafeHost, StringComparison.OrdinalIgnoreCase)
               && actual.Port == expectedOrigin.Port;
    }

    public static async Task VerifyHelpdeskPageAsync(Uri origin, CancellationToken cancellationToken = default)
    {
        // Do not follow redirects during this check; a redirect to a different site is rejected.
        using var request = new HttpRequestMessage(HttpMethod.Get, new Uri(origin, "login.html"));
        using HttpResponseMessage response = await ProbeClient.SendAsync(
            request, HttpCompletionOption.ResponseContentRead, cancellationToken);

        if (!response.IsSuccessStatusCode)
            throw new InvalidOperationException($"The server returned HTTP {(int)response.StatusCode} while checking the login page.");

        string html = await response.Content.ReadAsStringAsync(cancellationToken);
        bool expectedTitle = Regex.IsMatch(
            html,
            @"<title>\s*Login\s*-\s*Secure IT Helpdesk\s*</title>",
            RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

        if (!expectedTitle)
            throw new InvalidOperationException(
                "This server did not identify itself as the Secure IT Helpdesk login page. The URL was not saved.");

        // Also check an API used by the real frontend. This catches generic internal web
        // pages that happen to return a login-looking title; it is not cryptographic identity.
        using var csrfRequest = new HttpRequestMessage(HttpMethod.Get, new Uri(origin, "api/csrf-token"));
        using HttpResponseMessage csrfResponse = await ProbeClient.SendAsync(
            csrfRequest, HttpCompletionOption.ResponseContentRead, cancellationToken);
        if (!csrfResponse.IsSuccessStatusCode)
            throw new InvalidOperationException(
                "The server did not respond correctly to the helpdesk CSRF-token endpoint. The URL was not saved.");

        string csrfJson = await csrfResponse.Content.ReadAsStringAsync(cancellationToken);
        if (!Regex.IsMatch(csrfJson, "\"csrfToken\"\\s*:\\s*\"[A-Za-z0-9_-]{20,}\"",
                RegexOptions.CultureInvariant))
            throw new InvalidOperationException(
                "The server did not return a valid helpdesk CSRF token. The URL was not saved.");
    }
}

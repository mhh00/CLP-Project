# Secure IT Helpdesk Desktop Wrapper (Windows)

A small Windows desktop window for the existing Secure IT Helpdesk web app. It uses Microsoft Edge WebView2 and does not reimplement the Flask backend or ticket UI.

## What it does

- Lets the user enter an HTTP/HTTPS URL or internal DNS name for the helpdesk server.
- Accepts only hosts whose resolved addresses are loopback, private IPv4, private IPv6, or link-local; URLs resolving to public addresses are rejected.
- Probes /login.html and requires the expected “Login - Secure IT Helpdesk” page title before saving a new URL.
- Checks /api/csrf-token for the JSON token used by the real app, helping reject ordinary unrelated internal web pages.
- Constrains top-level navigation and pop-ups to the configured origin (scheme + hostname + port).
- Supports existing attachment workflow: same-origin attachment previews can open in an app window, and downloads prompt for a save location.
- Keeps the URL setting and WebView2 session/profile under %LOCALAPPDATA%\SecureITHelpdeskDesktop.
- Keeps WebView2 developer tools, default context menus, browser accelerators, and status bar disabled.

## Important limitations

This is a convenience wrapper, not a complete kiosk or endpoint security boundary. A standard user can still modify per-user settings or use another browser unless the organisation manages the device. The private-address check prevents ordinary public websites, but it does not prove that an internal server is the genuine helpdesk; the title/API checks are basic identity checks, not cryptographic authentication. A determined user or malicious internal server could spoof them. For stronger protection, IT should centrally configure an approved hostname/allowlist and restrict who can change it. HTTPS with a trusted certificate should be considered before handling sensitive real employee data.

The current project deployment is HTTP-only. The wrapper deliberately does not ignore invalid HTTPS certificate errors.

## Requirements

- Windows 10 or Windows 11, x64.
- .NET 8 SDK to build the project.
- Microsoft Edge WebView2 Runtime on the target PC. Many current Windows installations already have it. If the app reports that WebView2 is unavailable, install the Evergreen Runtime from Microsoft: https://developer.microsoft.com/microsoft-edge/webview2/

## Build on Windows

Open PowerShell in the folder containing SecureITHelpdesk.Desktop.csproj and run:

    dotnet restore
    dotnet build -c Release
    dotnet publish -c Release -r win-x64 --self-contained true /p:PublishSingleFile=true /p:IncludeNativeLibrariesForSelfExtract=true

The publish output is under bin\Release\net8.0-windows\win-x64\publish\. This packages the .NET app, but WebView2 Runtime remains a Windows prerequisite.

## Quick test plan

1. Start the existing Docker helpdesk on the server. For a local machine test, use http://127.0.0.1:8080; for another LAN computer, use the server's actual private IP or internal DNS name.
2. Enter the URL and select Connect. The app should verify DNS/private addressing, the helpdesk login page, and the CSRF-token API.
3. Sign in as Employee, IT Support, and Administrator; test the workflows already supported by the web app.
4. Open a ticket's image/PDF attachment. Same-origin previews should open in a child app window.
5. Download an attachment. A Save dialog should appear.
6. Try https://www.microsoft.com, http://8.8.8.8, and another public website: the app should reject them as public addresses. A public redirect or a pop-up to a different origin should be blocked.
7. Try an ordinary private LAN web server without the helpdesk login page and API: it should fail the identity checks and should not be saved.

## Settings

The configured URL is saved in %LOCALAPPDATA%\SecureITHelpdeskDesktop\settings.json. WebView2 stores session data and cookies in the sibling WebView2Data directory.

using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace SecureITHelpdesk.Desktop;

internal sealed class BrowserPopupForm : Form
{
    private readonly Uri _trustedOrigin;
    private readonly CoreWebView2Environment _environment;

    public WebView2 Browser { get; } = new();

    public BrowserPopupForm(Uri trustedOrigin, CoreWebView2Environment environment)
    {
        _trustedOrigin = trustedOrigin;
        _environment = environment;
        Text = "Secure IT Helpdesk — Attachment";
        StartPosition = FormStartPosition.CenterParent;
        Size = new Size(1000, 760);
        MinimumSize = new Size(600, 420);
        Browser.Dock = DockStyle.Fill;
        Controls.Add(Browser);
    }

    private static string GetDownloadDirectory()
    {
        string downloads = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "Downloads");
        return Directory.Exists(downloads) ? downloads : Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
    }

    public async Task InitializeAsync()
    {
        await Browser.EnsureCoreWebView2Async(_environment);
        Browser.CoreWebView2.Settings.AreDevToolsEnabled = false;
        Browser.CoreWebView2.Settings.AreDefaultContextMenusEnabled = false;
        Browser.CoreWebView2.Settings.AreBrowserAcceleratorKeysEnabled = false;
        Browser.CoreWebView2.Settings.IsStatusBarEnabled = false;

        Browser.CoreWebView2.NavigationStarting += (_, e) =>
        {
            if (!UrlPolicy.IsSameOrigin(_trustedOrigin, e.Uri)) e.Cancel = true;
        };
        Browser.CoreWebView2.NewWindowRequested += (_, e) =>
        {
            // Keep nested pop-ups within this already trusted, same-origin preview window.
            if (UrlPolicy.IsSameOrigin(_trustedOrigin, e.Uri))
            {
                e.Handled = true;
                Browser.CoreWebView2.Navigate(e.Uri);
            }
            else
            {
                e.Handled = true;
            }
        };
        Browser.CoreWebView2.DownloadStarting += (_, e) =>
        {
            CoreWebView2Deferral? deferral = null;
            try
            {
                deferral = e.GetDeferral();
                using var dialog = new SaveFileDialog
                {
                    Title = "Save helpdesk attachment",
                    FileName = string.IsNullOrWhiteSpace(e.ResultFilePath) ? "attachment" : Path.GetFileName(e.ResultFilePath),
                    InitialDirectory = GetDownloadDirectory(),
                    Filter = "All files (*.*)|*.*",
                    AddExtension = false,
                    OverwritePrompt = true
                };
                if (dialog.ShowDialog(this) == DialogResult.OK)
                {
                    e.ResultFilePath = dialog.FileName;
                    e.Handled = true;
                }
                else
                {
                    e.Cancel = true;
                    e.Handled = true;
                }
            }
            catch
            {
                e.Cancel = true;
                e.Handled = true;
            }
            finally
            {
                deferral?.Complete();
            }
        };
    }
}

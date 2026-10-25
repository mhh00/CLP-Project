using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace SecureITHelpdesk.Desktop;

internal sealed class MainForm : Form
{
    private readonly AppSettings _settings = AppSettings.Load();
    private readonly TextBox _urlBox = new();
    private readonly Button _connectButton = new();
    private readonly Button _backButton = new();
    private readonly Button _reloadButton = new();
    private readonly Label _statusLabel = new();
    private readonly Panel _contentPanel = new();
    private readonly Label _emptyTitle = new();
    private readonly Label _emptyBody = new();
    private readonly WebView2 _browser = new();
    private readonly List<BrowserPopupForm> _popups = [];
    private CoreWebView2Environment? _environment;
    private Uri? _trustedOrigin;
    private bool _isConnecting;

    public MainForm()
    {
        Text = "Secure IT Helpdesk";
        MinimumSize = new Size(850, 600);
        Size = new Size(1280, 820);
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = Color.FromArgb(245, 247, 251);

        BuildLayout();
        Shown += MainForm_Shown;
        FormClosing += (_, _) =>
        {
            foreach (BrowserPopupForm popup in _popups.ToArray())
                popup.Close();
        };
    }

    private void BuildLayout()
    {
        var root = new TableLayoutPanel
        {
            Dock = DockStyle.Fill,
            ColumnCount = 1,
            RowCount = 3,
            BackColor = Color.White,
            Margin = Padding.Empty,
            Padding = Padding.Empty
        };
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 70));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 30));
        Controls.Add(root);

        var toolbar = new TableLayoutPanel
        {
            Dock = DockStyle.Fill,
            ColumnCount = 5,
            RowCount = 1,
            Padding = new Padding(12, 12, 12, 10),
            BackColor = Color.FromArgb(248, 250, 252)
        };
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 48));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 48));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 108));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 8));
        root.Controls.Add(toolbar, 0, 0);

        _backButton.Text = "←";
        _backButton.Font = new Font("Segoe UI", 13, FontStyle.Regular);
        _backButton.Dock = DockStyle.Fill;
        _backButton.Enabled = false;
        _backButton.Click += (_, _) =>
        {
            if (_browser.CoreWebView2?.CanGoBack == true) _browser.CoreWebView2.GoBack();
        };
        toolbar.Controls.Add(_backButton, 0, 0);

        _reloadButton.Text = "↻";
        _reloadButton.Font = new Font("Segoe UI", 13, FontStyle.Regular);
        _reloadButton.Dock = DockStyle.Fill;
        _reloadButton.Click += (_, _) => _browser.CoreWebView2?.Reload();
        toolbar.Controls.Add(_reloadButton, 1, 0);

        _urlBox.Dock = DockStyle.Fill;
        _urlBox.Font = new Font("Segoe UI", 10);
        _urlBox.Margin = new Padding(8, 3, 8, 3);
        _urlBox.PlaceholderText = "http://192.168.1.50 or http://helpdesk.intranet";
        _urlBox.Text = _settings.HelpdeskUrl ?? string.Empty;
        _urlBox.AccessibleName = "Secure IT Helpdesk server URL or internal DNS name";
        _urlBox.KeyDown += async (_, e) =>
        {
            if (e.KeyCode == Keys.Enter)
            {
                e.SuppressKeyPress = true;
                await ConnectAsync();
            }
        };
        toolbar.Controls.Add(_urlBox, 2, 0);

        _connectButton.Text = "Connect";
        _connectButton.Font = new Font("Segoe UI", 10, FontStyle.Bold);
        _connectButton.BackColor = Color.FromArgb(37, 99, 235);
        _connectButton.ForeColor = Color.White;
        _connectButton.FlatStyle = FlatStyle.Flat;
        _connectButton.FlatAppearance.BorderSize = 0;
        _connectButton.Dock = DockStyle.Fill;
        _connectButton.Click += async (_, _) => await ConnectAsync();
        toolbar.Controls.Add(_connectButton, 3, 0);

        _contentPanel.Dock = DockStyle.Fill;
        _contentPanel.BackColor = Color.White;
        root.Controls.Add(_contentPanel, 0, 1);

        _emptyTitle.Text = "Secure IT Helpdesk";
        _emptyTitle.Font = new Font("Segoe UI", 22, FontStyle.Bold);
        _emptyTitle.ForeColor = Color.FromArgb(15, 23, 42);
        _emptyTitle.AutoSize = true;
        _emptyTitle.Location = new Point(40, 45);
        _contentPanel.Controls.Add(_emptyTitle);

        _emptyBody.Text = "Enter your helpdesk server URL or internal DNS name above, then select Connect.\r\n\r\nFor safety, public websites and pages outside the configured helpdesk are blocked.";
        _emptyBody.Font = new Font("Segoe UI", 11);
        _emptyBody.ForeColor = Color.FromArgb(71, 85, 105);
        _emptyBody.AutoSize = true;
        _emptyBody.MaximumSize = new Size(800, 100);
        _emptyBody.Location = new Point(43, 100);
        _contentPanel.Controls.Add(_emptyBody);

        _browser.Dock = DockStyle.Fill;
        _browser.Visible = false;
        _contentPanel.Controls.Add(_browser);

        _statusLabel.Text = "Not connected";
        _statusLabel.Dock = DockStyle.Fill;
        _statusLabel.TextAlign = ContentAlignment.MiddleLeft;
        _statusLabel.Padding = new Padding(12, 0, 0, 0);
        _statusLabel.Font = new Font("Segoe UI", 8.5f);
        _statusLabel.ForeColor = Color.FromArgb(71, 85, 105);
        _statusLabel.BackColor = Color.FromArgb(248, 250, 252);
        root.Controls.Add(_statusLabel, 0, 2);
    }

    private async void MainForm_Shown(object? sender, EventArgs e)
    {
        try
        {
            Directory.CreateDirectory(AppSettings.SettingsDirectory);
            Directory.CreateDirectory(AppSettings.WebViewDataPath);
            _environment = await CoreWebView2Environment.CreateAsync(
                browserExecutableFolder: null,
                userDataFolder: AppSettings.WebViewDataPath);
            await _browser.EnsureCoreWebView2Async(_environment);
            ConfigureBrowser(_browser.CoreWebView2);
            _browser.CoreWebView2.NavigationStarting += MainNavigationStarting;
            _browser.CoreWebView2.NavigationCompleted += (_, args) =>
            {
                _backButton.Enabled = _browser.CoreWebView2.CanGoBack;
                if (args.IsSuccess) SetStatus("Connected to " + _trustedOrigin?.GetLeftPart(UriPartial.Authority));
                else SetStatus("The helpdesk page did not finish loading. Check the server connection.");
            };
            _browser.CoreWebView2.NewWindowRequested += MainNewWindowRequested;
            _browser.CoreWebView2.DownloadStarting += DownloadStarting;

            if (!string.IsNullOrWhiteSpace(_settings.HelpdeskUrl))
                await ConnectAsync();
        }
        catch (Exception ex)
        {
            MessageBox.Show(this,
                "The embedded browser could not start. Make sure the Microsoft Edge WebView2 Runtime is installed.\r\n\r\nDetails: " + ex.Message,
                "Secure IT Helpdesk", MessageBoxButtons.OK, MessageBoxIcon.Error);
            SetStatus("WebView2 is unavailable");
        }
    }

    private static void ConfigureBrowser(CoreWebView2 core)
    {
        core.Settings.AreDevToolsEnabled = false;
        core.Settings.AreDefaultContextMenusEnabled = false;
        core.Settings.AreBrowserAcceleratorKeysEnabled = false;
        core.Settings.IsStatusBarEnabled = false;
        // Keep JavaScript enabled; the existing helpdesk relies on it for login, CSRF and ticket actions.
    }

    private async Task ConnectAsync()
    {
        if (_isConnecting) return;
        _isConnecting = true;
        _connectButton.Enabled = false;
        string candidate = _urlBox.Text;
        SetStatus("Checking server address and helpdesk identity…");

        try
        {
            Uri origin = await UrlPolicy.ValidateAndNormalizeAsync(candidate);
            await UrlPolicy.VerifyHelpdeskPageAsync(origin);

            if (_trustedOrigin is not null && !_trustedOrigin.Equals(origin))
            {
                DialogResult choice = MessageBox.Show(this,
                    "This changes the configured helpdesk server to:\r\n" + origin.GetLeftPart(UriPartial.Authority) +
                    "\r\n\r\nOnly private/local addresses that identify as Secure IT Helpdesk are accepted. Continue?",
                    "Change helpdesk server", MessageBoxButtons.YesNo, MessageBoxIcon.Warning);
                if (choice != DialogResult.Yes)
                {
                    _urlBox.Text = _trustedOrigin.GetLeftPart(UriPartial.Authority);
                    SetStatus("Server change cancelled");
                    return;
                }
            }

            _trustedOrigin = origin;
            _settings.HelpdeskUrl = origin.GetLeftPart(UriPartial.Authority);
            _settings.Save();
            _urlBox.Text = _settings.HelpdeskUrl;
            _emptyTitle.Visible = false;
            _emptyBody.Visible = false;
            _browser.Visible = true;
            _browser.CoreWebView2.Navigate(origin.AbsoluteUri);
            SetStatus("Verified helpdesk server: " + origin.GetLeftPart(UriPartial.Authority));
        }
        catch (Exception ex)
        {
            SetStatus("Connection blocked or failed");
            MessageBox.Show(this, ex.Message, "Cannot connect to this helpdesk", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        finally
        {
            _isConnecting = false;
            _connectButton.Enabled = true;
        }
    }

    private void MainNavigationStarting(object? sender, CoreWebView2NavigationStartingEventArgs e)
    {
        if (_trustedOrigin is null || !UrlPolicy.IsSameOrigin(_trustedOrigin, e.Uri))
        {
            e.Cancel = true;
            SetStatus("Blocked navigation outside the configured helpdesk");
            return;
        }
        SetStatus("Loading helpdesk…");
    }

    private async void MainNewWindowRequested(object? sender, CoreWebView2NewWindowRequestedEventArgs e)
    {
        // Existing ticket details use window.open() to preview attachments.
        // Same-origin pop-ups are allowed in a controlled app window; other sites are blocked.
        if (_trustedOrigin is null || !UrlPolicy.IsSameOrigin(_trustedOrigin, e.Uri))
        {
            e.Handled = true;
            SetStatus("Blocked a pop-up outside the configured helpdesk");
            return;
        }

        CoreWebView2Deferral? deferral = null;
        BrowserPopupForm? popup = null;
        try
        {
            deferral = e.GetDeferral();
            popup = new BrowserPopupForm(_trustedOrigin, _environment!);
            await popup.InitializeAsync();
            e.NewWindow = popup.Browser.CoreWebView2;
            e.Handled = true;
            popup.FormClosed += (_, _) => _popups.Remove(popup);
            _popups.Add(popup);
            popup.Show(this);
        }
        catch (Exception ex)
        {
            popup?.Dispose();
            e.Handled = true;
            SetStatus("Could not open the attachment preview");
            MessageBox.Show(this, "The attachment preview window could not be opened.\r\n\r\n" + ex.Message,
                "Attachment preview", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        finally
        {
            deferral?.Complete();
        }
    }

    private void DownloadStarting(object? sender, CoreWebView2DownloadStartingEventArgs e)
    {
        CoreWebView2Deferral? deferral = null;
        try
        {
            deferral = e.GetDeferral();
            using var dialog = new SaveFileDialog
            {
                Title = "Save helpdesk attachment",
                FileName = string.IsNullOrWhiteSpace(e.ResultFilePath)
                    ? "attachment"
                    : Path.GetFileName(e.ResultFilePath),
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
    }

    private static string GetDownloadDirectory()
    {
        string downloads = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "Downloads");
        return Directory.Exists(downloads) ? downloads : Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
    }

    private void SetStatus(string message)
    {
        if (InvokeRequired)
        {
            BeginInvoke(new Action(() => SetStatus(message)));
            return;
        }
        _statusLabel.Text = message;
    }
}

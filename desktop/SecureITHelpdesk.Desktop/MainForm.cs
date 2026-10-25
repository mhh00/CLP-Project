using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace SecureITHelpdesk.Desktop;

internal sealed class MainForm : Form
{
    private readonly AppSettings _settings = AppSettings.Load();
    private readonly Button _settingsButton = new();
    private readonly Panel _contentPanel = new();
    private readonly Panel _welcomePanel = new();
    private readonly Label _welcomeTitle = new();
    private readonly Label _welcomeText = new();
    private readonly WebView2 _browser = new();
    private readonly ToolTip _toolTip = new();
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
        BackColor = Color.White;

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
            RowCount = 2,
            BackColor = Color.White,
            Margin = Padding.Empty,
            Padding = Padding.Empty
        };
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 42));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        Controls.Add(root);

        // A narrow edge bar contains only Settings. The server URL is never
        // displayed in the main window or status text.
        var edgeBar = new Panel
        {
            Dock = DockStyle.Fill,
            BackColor = Color.FromArgb(248, 250, 252),
            Padding = new Padding(4, 3, 8, 3)
        };
        edgeBar.Paint += (_, e) =>
        {
            using var pen = new Pen(Color.FromArgb(226, 232, 240));
            e.Graphics.DrawLine(pen, 0, edgeBar.Height - 1, edgeBar.Width, edgeBar.Height - 1);
        };
        root.Controls.Add(edgeBar, 0, 0);

        _settingsButton.Text = "⚙";
        _settingsButton.AccessibleName = "Helpdesk settings";
        _settingsButton.AccessibleDescription = "Edit the saved helpdesk server address";
        _settingsButton.Font = new Font("Segoe UI Symbol", 13, FontStyle.Regular);
        _settingsButton.Size = new Size(38, 34);
        _settingsButton.Anchor = AnchorStyles.Top | AnchorStyles.Right;
        _settingsButton.Location = new Point(edgeBar.ClientSize.Width - _settingsButton.Width - 2, 2);
        _settingsButton.FlatStyle = FlatStyle.Flat;
        _settingsButton.FlatAppearance.BorderSize = 0;
        _settingsButton.BackColor = Color.FromArgb(248, 250, 252);
        _settingsButton.ForeColor = Color.FromArgb(51, 65, 85);
        _settingsButton.Cursor = Cursors.Hand;
        _settingsButton.Click += async (_, _) => await OpenSettingsAsync();
        edgeBar.Controls.Add(_settingsButton);
        edgeBar.Resize += (_, _) =>
        {
            _settingsButton.Location = new Point(edgeBar.ClientSize.Width - _settingsButton.Width - 2, 2);
        };
        _toolTip.SetToolTip(_settingsButton, "Settings");

        _contentPanel.Dock = DockStyle.Fill;
        _contentPanel.BackColor = Color.White;
        root.Controls.Add(_contentPanel, 0, 1);

        _browser.Dock = DockStyle.Fill;
        _browser.Visible = false;
        _contentPanel.Controls.Add(_browser);

        _welcomePanel.Dock = DockStyle.Fill;
        _welcomePanel.BackColor = Color.White;
        _contentPanel.Controls.Add(_welcomePanel);

        _welcomeTitle.Text = "Secure IT Helpdesk";
        _welcomeTitle.Font = new Font("Segoe UI", 24, FontStyle.Bold);
        _welcomeTitle.ForeColor = Color.FromArgb(15, 23, 42);
        _welcomeTitle.AutoSize = true;
        _welcomeTitle.Anchor = AnchorStyles.None;
        _welcomeText.Text = "To connect, open Settings using the gear icon in the top-right corner.\r\nYour server address will be saved on this Windows account.";
        _welcomeText.Font = new Font("Segoe UI", 11);
        _welcomeText.ForeColor = Color.FromArgb(71, 85, 105);
        _welcomeText.AutoSize = true;
        _welcomeText.MaximumSize = new Size(720, 100);

        var welcomeLayout = new TableLayoutPanel
        {
            AutoSize = true,
            AutoSizeMode = AutoSizeMode.GrowAndShrink,
            ColumnCount = 1,
            RowCount = 2,
            BackColor = Color.White,
            Anchor = AnchorStyles.None,
            Padding = new Padding(24)
        };
        welcomeLayout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        welcomeLayout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        _welcomeTitle.Margin = new Padding(0, 0, 0, 16);
        _welcomeText.Margin = Padding.Empty;
        welcomeLayout.Controls.Add(_welcomeTitle, 0, 0);
        welcomeLayout.Controls.Add(_welcomeText, 0, 1);
        _welcomePanel.Controls.Add(welcomeLayout);
        _welcomePanel.Resize += (_, _) =>
        {
            welcomeLayout.Location = new Point(
                Math.Max(16, (_welcomePanel.ClientSize.Width - welcomeLayout.PreferredSize.Width) / 2),
                Math.Max(16, (_welcomePanel.ClientSize.Height - welcomeLayout.PreferredSize.Height) / 2));
        };
        welcomeLayout.Location = new Point(40, 40);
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
                if (!args.IsSuccess && _trustedOrigin is not null)
                {
                    MessageBox.Show(this,
                        "The helpdesk page could not finish loading. Check that the server is running and reachable.",
                        "Secure IT Helpdesk", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }
            };
            _browser.CoreWebView2.NewWindowRequested += MainNewWindowRequested;
            _browser.CoreWebView2.DownloadStarting += DownloadStarting;

            if (!string.IsNullOrWhiteSpace(_settings.HelpdeskUrl))
                await RestoreSavedServerAsync();
        }
        catch (Exception ex)
        {
            MessageBox.Show(this,
                "The embedded browser could not start. Make sure the Microsoft Edge WebView2 Runtime is installed.\r\n\r\nDetails: " + ex.Message,
                "Secure IT Helpdesk", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private static void ConfigureBrowser(CoreWebView2 core)
    {
        core.Settings.AreDevToolsEnabled = false;
        core.Settings.AreDefaultContextMenusEnabled = false;
        core.Settings.AreBrowserAcceleratorKeysEnabled = false;
        core.Settings.IsStatusBarEnabled = false;
        // JavaScript remains enabled because the existing helpdesk requires it for login, CSRF and ticket actions.
    }

    private async Task RestoreSavedServerAsync()
    {
        if (_isConnecting || _environment is null) return;
        _isConnecting = true;
        try
        {
            Uri origin = await UrlPolicy.ValidateAndNormalizeAsync(_settings.HelpdeskUrl!);
            await UrlPolicy.VerifyHelpdeskPageAsync(origin);
            _trustedOrigin = origin;
            NavigateToHelpdesk();
        }
        catch
        {
            // Don't echo the configured URL in the error. The user can edit it in Settings.
            MessageBox.Show(this,
                "The saved helpdesk server could not be verified or reached. Open Settings to check or change the server address.",
                "Cannot reconnect to helpdesk", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        finally
        {
            _isConnecting = false;
        }
    }

    private async Task OpenSettingsAsync()
    {
        if (_isConnecting) return;
        using var dialog = new SettingsDialog(_settings.HelpdeskUrl);
        if (dialog.ShowDialog(this) != DialogResult.OK || dialog.SelectedOrigin is null)
            return;

        Uri nextOrigin = dialog.SelectedOrigin;
        if (_trustedOrigin is not null && !_trustedOrigin.Equals(nextOrigin))
        {
            DialogResult confirmation = MessageBox.Show(this,
                "Change the configured helpdesk server?\r\n\r\nOnly verified private/local helpdesk addresses can be saved.",
                "Change helpdesk server", MessageBoxButtons.YesNo, MessageBoxIcon.Warning);
            if (confirmation != DialogResult.Yes) return;
        }

        _settings.HelpdeskUrl = nextOrigin.GetLeftPart(UriPartial.Authority);
        _settings.Save();
        _trustedOrigin = nextOrigin;
        NavigateToHelpdesk();
    }

    private void NavigateToHelpdesk()
    {
        if (_trustedOrigin is null || _browser.CoreWebView2 is null) return;
        _welcomePanel.Visible = false;
        _browser.Visible = true;
        _browser.CoreWebView2.Navigate(_trustedOrigin.AbsoluteUri);
    }

    private void MainNavigationStarting(object? sender, CoreWebView2NavigationStartingEventArgs e)
    {
        if (_trustedOrigin is null || !UrlPolicy.IsSameOrigin(_trustedOrigin, e.Uri))
        {
            e.Cancel = true;
            return;
        }
    }

    private async void MainNewWindowRequested(object? sender, CoreWebView2NewWindowRequestedEventArgs e)
    {
        // The existing ticket details use window.open() for attachment previews.
        // Same-origin previews use a separate, restricted app window; external popups are blocked.
        if (_trustedOrigin is null || _environment is null
            || !UrlPolicy.IsSameOrigin(_trustedOrigin, e.Uri))
        {
            e.Handled = true;
            return;
        }

        CoreWebView2Deferral? deferral = null;
        BrowserPopupForm? popup = null;
        try
        {
            deferral = e.GetDeferral();
            popup = new BrowserPopupForm(_trustedOrigin, _environment);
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
}

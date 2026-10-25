namespace SecureITHelpdesk.Desktop;

internal sealed class SettingsDialog : Form
{
    private readonly TextBox _urlBox = new();
    private readonly Button _saveButton = new();
    private readonly Button _cancelButton = new();
    private readonly Label _messageLabel = new();
    private bool _saving;

    public Uri? SelectedOrigin { get; private set; }

    public SettingsDialog(string? currentUrl)
    {
        Text = "Helpdesk Settings";
        StartPosition = FormStartPosition.CenterParent;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MinimizeBox = false;
        MaximizeBox = false;
        ShowInTaskbar = false;
        ClientSize = new Size(560, 235);
        Font = new Font("Segoe UI", 10);
        BackColor = Color.White;

        var heading = new Label
        {
            Text = "Helpdesk server",
            Font = new Font("Segoe UI", 16, FontStyle.Bold),
            ForeColor = Color.FromArgb(15, 23, 42),
            AutoSize = true,
            Location = new Point(24, 20)
        };
        Controls.Add(heading);

        var instruction = new Label
        {
            Text = "Enter the server URL or internal DNS name. It will be saved for future launches.",
            AutoSize = false,
            Size = new Size(510, 38),
            ForeColor = Color.FromArgb(71, 85, 105),
            Location = new Point(26, 58)
        };
        Controls.Add(instruction);

        _urlBox.Text = currentUrl ?? string.Empty;
        _urlBox.PlaceholderText = "http://192.168.1.50 or http://helpdesk.intranet";
        _urlBox.Location = new Point(26, 103);
        _urlBox.Size = new Size(508, 30);
        _urlBox.Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right;
        _urlBox.AccessibleName = "Helpdesk server URL or internal DNS name";
        _urlBox.KeyDown += async (_, e) =>
        {
            if (e.KeyCode == Keys.Enter)
            {
                e.SuppressKeyPress = true;
                await SaveAndVerifyAsync();
            }
            else if (e.KeyCode == Keys.Escape)
            {
                DialogResult = DialogResult.Cancel;
                Close();
            }
        };
        Controls.Add(_urlBox);

        _messageLabel.Text = "Public IP addresses and public websites are not allowed.";
        _messageLabel.Location = new Point(26, 140);
        _messageLabel.Size = new Size(508, 25);
        _messageLabel.ForeColor = Color.FromArgb(71, 85, 105);
        _messageLabel.Font = new Font("Segoe UI", 8.5f);
        Controls.Add(_messageLabel);

        _cancelButton.Text = "Cancel";
        _cancelButton.Size = new Size(88, 32);
        _cancelButton.Location = new Point(340, 184);
        _cancelButton.DialogResult = DialogResult.Cancel;
        _cancelButton.FlatStyle = FlatStyle.Flat;
        _cancelButton.FlatAppearance.BorderColor = Color.FromArgb(203, 213, 225);
        _cancelButton.Click += (_, _) => Close();
        Controls.Add(_cancelButton);

        _saveButton.Text = "Verify and Save";
        _saveButton.Size = new Size(142, 32);
        _saveButton.Location = new Point(392, 184);
        _saveButton.BackColor = Color.FromArgb(37, 99, 235);
        _saveButton.ForeColor = Color.White;
        _saveButton.FlatStyle = FlatStyle.Flat;
        _saveButton.FlatAppearance.BorderSize = 0;
        _saveButton.Font = new Font("Segoe UI", 9.5f, FontStyle.Bold);
        _saveButton.Click += async (_, _) => await SaveAndVerifyAsync();
        Controls.Add(_saveButton);

        AcceptButton = _saveButton;
        CancelButton = _cancelButton;
    }

    private async Task SaveAndVerifyAsync()
    {
        if (_saving) return;
        _saving = true;
        _saveButton.Enabled = false;
        _cancelButton.Enabled = false;
        _messageLabel.Text = "Checking server address and helpdesk identity…";
        _messageLabel.ForeColor = Color.FromArgb(71, 85, 105);

        try
        {
            Uri origin = await UrlPolicy.ValidateAndNormalizeAsync(_urlBox.Text);
            await UrlPolicy.VerifyHelpdeskPageAsync(origin);
            SelectedOrigin = origin;
            DialogResult = DialogResult.OK;
            Close();
        }
        catch (Exception ex)
        {
            _messageLabel.Text = ex.Message;
            _messageLabel.ForeColor = Color.FromArgb(185, 28, 28);
            MessageBox.Show(this, ex.Message, "Cannot save helpdesk address",
                MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        finally
        {
            _saving = false;
            if (!IsDisposed)
            {
                _saveButton.Enabled = true;
                _cancelButton.Enabled = true;
            }
        }
    }
}

using System.Text.Json;

namespace SecureITHelpdesk.Desktop;

internal sealed class AppSettings
{
    public string? HelpdeskUrl { get; set; }

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true
    };

    public static string SettingsDirectory => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "SecureITHelpdeskDesktop");

    public static string SettingsPath => Path.Combine(SettingsDirectory, "settings.json");
    public static string WebViewDataPath => Path.Combine(SettingsDirectory, "WebView2Data");

    public static AppSettings Load()
    {
        try
        {
            if (!File.Exists(SettingsPath)) return new AppSettings();
            return JsonSerializer.Deserialize<AppSettings>(File.ReadAllText(SettingsPath))
                   ?? new AppSettings();
        }
        catch
        {
            // A malformed settings file should not prevent the app from opening.
            return new AppSettings();
        }
    }

    public void Save()
    {
        Directory.CreateDirectory(SettingsDirectory);
        string temporaryPath = SettingsPath + ".tmp";
        File.WriteAllText(temporaryPath, JsonSerializer.Serialize(this, JsonOptions));
        File.Move(temporaryPath, SettingsPath, overwrite: true);
    }
}

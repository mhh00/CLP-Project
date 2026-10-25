# Secure IT Helpdesk Desktop Wrapper (Windows)

A small Windows application window for the existing Secure IT Helpdesk web app. It uses Microsoft Edge WebView2 and does not reimplement the Flask backend or website.

## What it does

- Shows the existing helpdesk website in its own application window.
- Hides the server URL during normal use. A small gear button at the top-right edge opens Settings to edit the server URL.
- Saves the selected URL in `%LOCALAPPDATA%\SecureITHelpdeskDesktop\settings.json` and reconnects to it on the next launch.
- Accepts only hosts whose resolved addresses are loopback, private IPv4, private IPv6, or link-local; URLs resolving to public addresses are rejected.
- Verifies `/login.html` for the expected “Login - Secure IT Helpdesk” title and checks `/api/csrf-token` before saving a URL.
- Constrains normal navigation and pop-ups to the configured origin (scheme + hostname + port).
- Supports the existing attachment workflow: same-origin attachment previews open in a separate app window, and downloads prompt for a save location.
- Keeps WebView2 developer tools, default context menus, browser accelerator shortcuts, and status text disabled.

## First launch

1. Start the existing Docker helpdesk. Use `http://127.0.0.1:8080` on the server PC, or the server's private LAN IP / internal DNS name on another staff PC.
2. Open the desktop app and click the gear icon in the top-right edge.
3. Enter the helpdesk address and select **Verify and Save**.
4. After it passes the address and helpdesk checks, the app opens the login page. The URL is then hidden from the main window.
5. Future launches reuse the saved URL. Use Settings whenever the server address changes.

## Important limitations

This is a convenience wrapper, not a complete kiosk or endpoint security boundary. A standard user can still change per-user settings or open another browser unless the organisation manages the device. The private-address check blocks ordinary public destinations, but it does not prove that an internal server is genuine; the page-title and API checks are basic identity checks, not cryptographic authentication. A malicious server on the LAN could spoof them. For stronger control, IT should centrally configure an approved hostname/allowlist and restrict who can change it.

The current project deployment is HTTP-only, so traffic is not encrypted in transit. The wrapper deliberately does not ignore invalid HTTPS certificate errors.

## Requirements

- Windows 10 or Windows 11, x64.
- .NET 8 SDK to build the project.
- Microsoft Edge WebView2 Runtime on the target PC. Many current Windows installations already have it. If the app reports that WebView2 is unavailable, install the Evergreen Runtime from Microsoft: https://developer.microsoft.com/microsoft-edge/webview2/

## Build on Windows

Open PowerShell in the folder containing `SecureITHelpdesk.Desktop.csproj` and run:

```powershell
dotnet restore
dotnet build -c Release
dotnet publish -c Release -r win-x64 --self-contained true /p:PublishSingleFile=true /p:IncludeNativeLibrariesForSelfExtract=true
```

The publish output is under `bin\Release\net8.0-windows\win-x64\publish\`. This packages the .NET app, but WebView2 Runtime remains a Windows prerequisite.

## Workflow test plan

1. Confirm Settings shows the saved address when opened, but the normal main window never displays the address.
2. Sign in as Employee, IT Support, and Administrator; test the workflows supported by the web app.
3. Open a ticket's image/PDF attachment. Same-origin previews should open in a child app window.
4. Download an attachment. A Save dialog should appear.
5. Try `https://www.microsoft.com`, `http://8.8.8.8`, and another public website. They should be rejected as public destinations.
6. Try an ordinary private LAN web server without the helpdesk page and API; it should fail identity checks and should not be saved.
7. Navigate or open a link to another origin from the helpdesk; the app should block the cross-origin navigation or popup.

## Stored settings

- URL: `%LOCALAPPDATA%\SecureITHelpdeskDesktop\settings.json`
- WebView2 session/profile: `%LOCALAPPDATA%\SecureITHelpdeskDesktop\WebView2Data`

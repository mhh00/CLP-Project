# Secure IT Helpdesk Desktop Wrapper (Windows)

A small Windows application window for the existing Secure IT Helpdesk web app. It uses C# WinForms and Microsoft Edge WebView2; it does not reimplement the Flask backend or website.

## Installer

The \`desktop-deployment\` GitHub Actions workflow builds a Windows setup executable. Download the latest successful run's \`SecureITHelpdesk-Installer-win-x64\` artifact, extract the ZIP, and run \`SecureITHelpdesk-Setup-x64.exe\`.

The setup wizard:

- Asks for the helpdesk URL or internal DNS name.
- Accepts HTTP/HTTPS server origins only; do not include a page path such as \`/login.html\`.
- Saves the server address to \`%LOCALAPPDATA%\\SecureITHelpdeskDesktop\\settings.json\` for first launch.
- Installs the application per user under \`%LOCALAPPDATA%\\Programs\\Secure IT Helpdesk\`, adds a Start menu shortcut, and offers an optional desktop shortcut.
- Registers an uninstaller visible in Windows **Settings → Apps → Installed apps**.
- Checks for the WebView2 Runtime. If missing, it runs the bundled Microsoft Evergreen Bootstrapper, which needs internet access to download the runtime.

No administrator permissions are requested for the app's normal per-user install. If company policy blocks per-user runtime installation, ask IT to deploy WebView2.

## What the app does

- Shows the existing helpdesk website in its own application window.
- Hides the server URL during normal use. A small gear button at the top-right edge opens Settings to edit the server URL.
- Saves the selected URL and reconnects on future launches.
- Accepts only hosts whose resolved addresses are loopback, private IPv4, private IPv6, or link-local; URLs resolving to public addresses are rejected.
- Verifies \`/login.html\` for the expected “Login - Secure IT Helpdesk” title and checks \`/api/csrf-token\` before connecting.
- Constrains normal navigation and pop-ups to the configured origin (scheme + hostname + port).
- Supports same-origin attachment previews in a separate app window; downloads prompt for a save location.
- Keeps WebView2 developer tools, default context menus, browser accelerator shortcuts, and status text disabled.

## First launch and URL format

Setup asks for the URL and stores it before the application launches. Examples:

- \`http://127.0.0.1:8080\` for the local server PC.
- \`http://192.168.1.50:8080\` for a trusted internal LAN server.
- \`http://helpdesk.intranet\` for an internal DNS hostname.
- \`https://helpdesk.example.internal\` when the organisation has an approved HTTPS deployment.

The app verifies that the address resolves only to private or local IP addresses and that the expected helpdesk page and CSRF API respond. Use Settings (gear icon at top right) to change the URL later.

## Uninstall and stored data

The uninstaller removes the application files and shortcuts. It preserves \`%LOCALAPPDATA%\\SecureITHelpdeskDesktop\`, which contains \`settings.json\` and the WebView2 browser/session profile. This avoids silently deleting the user's saved session/profile. To completely reset the app, close it and remove that folder after uninstalling.

## Important limitations

This is a convenience wrapper, not a complete kiosk or endpoint security boundary. A standard user can still change per-user settings or open another browser unless the organisation manages the device. The private-address check blocks ordinary public destinations, but it does not prove that an internal server is genuine; the page-title and API checks are basic identity checks, not cryptographic authentication. A malicious server on the LAN could spoof them. For stronger control, IT should centrally configure an approved hostname/allowlist and restrict who can change it.

The current project deployment is HTTP-only, so traffic is not encrypted in transit. The wrapper does not ignore invalid HTTPS certificate errors.

## Requirements for development

- Windows 10 or Windows 11, x64.
- .NET 8 SDK to build the project.
- Inno Setup 6 to build the installer locally.
- Internet access during local installer compilation to download Microsoft's WebView2 Bootstrapper (GitHub Actions handles this automatically).
- WebView2 Runtime on the target PC; setup installs it through Microsoft's bootstrapper if missing.

## Build locally on Windows

From the repository root:

\`\`\`powershell
dotnet restore desktop/SecureITHelpdesk.Desktop/SecureITHelpdesk.Desktop.csproj
dotnet publish desktop/SecureITHelpdesk.Desktop/SecureITHelpdesk.Desktop.csproj --configuration Release --runtime win-x64 --self-contained true /p:PublishSingleFile=true /p:IncludeNativeLibrariesForSelfExtract=true

New-Item -ItemType Directory -Force desktop/installer | Out-Null
Invoke-WebRequest -Uri "https://go.microsoft.com/fwlink/p/?LinkId=2124703" -OutFile "desktop/installer/MicrosoftEdgeWebview2Setup.exe"
Get-AuthenticodeSignature "desktop/installer/MicrosoftEdgeWebview2Setup.exe"
iscc.exe desktop/installer/SecureITHelpdesk.iss
\`\`\`

The build creates \`artifacts\\SecureITHelpdesk-Setup-x64.exe\`. Do not commit the downloaded bootstrapper, publish output, or compiled installer into Git.

## Workflow test plan

1. Install on a Windows PC that already has WebView2 Runtime; setup should not reinstall it.
2. Install on a test PC without the Runtime but with internet; setup should install the runtime before launching the app.
3. Verify the installer asks for a URL and refuses blank, non-HTTP(S), query/fragment, or page-path input.
4. Enter a reachable helpdesk URL; app should verify the login page and CSRF token and show the login page.
5. Sign in as Employee, IT Support, and Administrator; test the workflows supported by the web app.
6. Open a ticket's image/PDF attachment; same-origin previews should open in a child app window.
7. Download an attachment; a Save dialog should appear.
8. Try \`https://www.microsoft.com\`, \`http://8.8.8.8\`, and another public website. They should be rejected as public destinations.
9. Use the Windows uninstaller; confirm shortcuts/program files are removed and per-user settings/profile are preserved.

## Stored settings

- URL: \`%LOCALAPPDATA%\\SecureITHelpdeskDesktop\\settings.json\`
- WebView2 session/profile: \`%LOCALAPPDATA%\\SecureITHelpdeskDesktop\\WebView2Data\`
- App installation: \`%LOCALAPPDATA%\\Programs\\Secure IT Helpdesk\`

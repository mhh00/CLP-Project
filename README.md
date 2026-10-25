# Secure IT Helpdesk Desktop App

This branch is intentionally app-only. It contains the Windows desktop wrapper source, installer definition, and build workflow; it does not contain the Flask website, frontend source, or server database.

## Download and install

1. Open this repository's **Actions** tab.
2. Select the latest successful **Desktop app installer** run on branch \`desktop-deployment\`.
3. Download the \`SecureITHelpdesk-Installer-win-x64\` artifact and extract the ZIP.
4. Run \`SecureITHelpdesk-Setup-x64.exe\`.
5. Enter the helpdesk server URL or internal DNS name when setup asks for it. Use the server address only, for example \`http://192.168.1.50:8080\` or \`http://helpdesk.intranet\`, not a page such as \`/login.html\`.
6. Finish setup and launch Secure IT Helpdesk from the Start menu (or the optional desktop shortcut).

The installer installs the application under the current Windows user's LocalAppData, creates Start menu shortcuts, saves the URL for first launch, and registers an uninstaller under Windows **Settings → Apps → Installed apps**. It does not require administrator privileges.

## WebView2 requirement

The installer includes Microsoft's small WebView2 Evergreen Bootstrapper. If the WebView2 Runtime is missing, setup runs the bootstrapper to download and install the runtime from Microsoft; this step requires internet access. The bootstrapper is downloaded and signature-checked during the GitHub Actions build. See [Microsoft's WebView2 deployment guidance](https://learn.microsoft.com/microsoft-edge/webview2/concepts/distribution).

## Uninstall and saved data

Uninstalling removes the installed application and shortcuts. It deliberately keeps the current Windows user's settings and WebView2 profile under \`%LOCALAPPDATA%\\SecureITHelpdeskDesktop\`, so reinstallation does not automatically delete the saved browser profile. The next installation asks for the server URL again and updates the saved URL. To completely reset the profile, close the app and remove that folder manually.

## Important security notes

The app only accepts private/local addresses and verifies the expected helpdesk login page and CSRF-token endpoint before connecting. Those checks are basic identity checks, not cryptographic proof that the server is genuine. The current HTTP-only server does not encrypt LAN traffic; keep it on a trusted network with appropriate firewall rules and no public router port forwarding.

See [desktop/README.md](desktop/README.md) for more information and test guidance.

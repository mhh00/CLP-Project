# Secure IT Helpdesk Desktop App

This branch is intentionally app-only. It contains the Windows desktop wrapper source, installer definition, and build workflow; it does not contain the Flask website, frontend source, or server database.

## Download and install

1. Open the [Secure IT Helpdesk Desktop 1.0.0 release](https://github.com/mhh00/CLP-Project/releases/tag/desktop-v1.0.0). Newer releases are listed under [Releases](https://github.com/mhh00/CLP-Project/releases). Releases are visible only to people with access to this private repository.
2. Under **Assets**, download `SecureITHelpdesk-Setup-x64.exe`.
3. Run the installer. The installer is not code-signed, so Windows may show a warning. Select **More info**, then **Run anyway**.
4. Enter the helpdesk server URL or internal DNS name when setup asks for it. Use the server address only, for example `http://192.168.1.50:8080` or `http://helpdesk.intranet`, not a page such as `/login.html`.
5. Finish setup and launch Secure IT Helpdesk from the Start menu (or the optional desktop shortcut).

The installer installs the application under the current Windows user's LocalAppData, creates Start menu shortcuts, saves the URL for first launch, and registers an uninstaller under Windows **Settings → Apps → Installed apps**. It does not require administrator privileges.

## WebView2 requirement

The installer includes Microsoft's small WebView2 Evergreen Bootstrapper. If the WebView2 Runtime is missing, setup runs the bootstrapper to download and install the runtime from Microsoft; this step requires internet access. The bootstrapper is downloaded and signature-checked during the GitHub Actions build. See [Microsoft's WebView2 deployment guidance](https://learn.microsoft.com/microsoft-edge/webview2/concepts/distribution).

### Offline installation

On a PC without internet access, install the runtime first, then run the desktop setup. Setup detects an installed runtime and skips its internet download.

1. On a computer with internet access, download the **Evergreen Standalone Installer (x64)** from [Download the WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2#download-the-webview2-runtime). The file is usually named `MicrosoftEdgeWebView2RuntimeInstallerX64.exe`.
2. Keep a copy on a USB drive or other approved removable media.
3. On the offline PC, run the installer. It can run without administrator rights, which installs the runtime for the current user only. Elevated installation installs it for the whole machine.

To confirm the runtime is installed, run in PowerShell:

```powershell
Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" -ErrorAction SilentlyContinue | Select-Object pv
```

A version number such as `130.0.x.x` means the runtime is installed. If nothing is printed, check the per-user location as well: `HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}`.

## Uninstall and saved data

Uninstalling removes the installed application and shortcuts. It deliberately keeps the current Windows user's settings and WebView2 profile under `%LOCALAPPDATA%\\SecureITHelpdeskDesktop`, so reinstallation does not automatically delete the saved browser profile. The next installation asks for the server URL again and updates the saved URL. To completely reset the profile, close the app and remove that folder manually.

## Important security notes

The app only accepts private/local addresses and verifies the expected helpdesk login page and CSRF-token endpoint before connecting. Those checks are basic identity checks, not cryptographic proof that the server is genuine. The current HTTP-only server does not encrypt LAN traffic; keep it on a trusted network with appropriate firewall rules and no public router port forwarding.

See [desktop/README.md](desktop/README.md) for more information and test guidance.

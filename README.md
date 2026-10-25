# Secure IT Helpdesk Desktop App

This branch is intentionally app-only. It contains the Windows desktop wrapper source and its build workflow; it does not contain the Flask website, frontend source, or server database.

## Get the Windows app

Open the repository's **Actions** tab, select the latest successful **Desktop wrapper build** run on branch `desktop-deployment`, and download the `SecureITHelpdeskDesktop-win-x64` artifact.

The artifact is a ZIP archive. Extract it and run `SecureITHelpdesk.Desktop.exe` on Windows. Microsoft Edge WebView2 Runtime is required.

## Configure the helpdesk server

Open Settings (the gear icon at the top edge of the app), enter the private LAN URL or internal DNS name, and select **Verify and Save**. The app stores the chosen address in the current Windows user's LocalAppData and hides it during normal use.

The app rejects public IP destinations and ordinary external navigation. Its title/API checks are only basic identity checks, not cryptographic proof that a server is genuine. The current HTTP-only service does not encrypt LAN traffic.

See [desktop/README.md](desktop/README.md) for build and test details.

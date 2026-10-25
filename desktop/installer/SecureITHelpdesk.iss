#define MyAppName "Secure IT Helpdesk"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Secure IT Helpdesk Project"
#define MyAppExeName "SecureITHelpdesk.Desktop.exe"
#define WebView2BootstrapperName "MicrosoftEdgeWebview2Setup.exe"

[Setup]
AppId={{B82D4B1F-94E0-44AF-9CC0-53F3B3E8D7C1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\Secure IT Helpdesk
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\..\artifacts
OutputBaseFilename=SecureITHelpdesk-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
Uninstallable=yes
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupLogging=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\SecureITHelpdesk.Desktop\bin\Release\net8.0-windows\win-x64\publish\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#WebView2BootstrapperName}"; DestDir: "{tmp}"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent runasoriginaluser

[Code]
var
  WebsitePage: TWizardPage;
  WebsiteUrlEdit: TNewEdit;
  WebsiteInfoLabel: TNewStaticText;
  WebsiteHintLabel: TNewStaticText;
  NormalizedWebsiteUrl: string;

function StartsWithText(const Value: string; const Prefix: string): Boolean;
begin
  Result := CompareText(Copy(Value, 1, Length(Prefix)), Prefix) = 0;
end;

function NormalizeWebsiteUrl(const InputValue: string; var OutputValue: string;
  var ErrorMessage: string): Boolean;
var
  Candidate: string;
  Scheme: string;
  Authority: string;
begin
  Result := False;
  OutputValue := '';
  ErrorMessage := '';
  Candidate := Trim(InputValue);

  if Candidate = '' then
  begin
    ErrorMessage := 'Enter the helpdesk website URL or internal DNS name.';
    Exit;
  end;

  if Pos('://', Candidate) = 0 then
    Candidate := 'http://' + Candidate;

  if StartsWithText(Candidate, 'http://') then
    Scheme := 'http://'
  else if StartsWithText(Candidate, 'https://') then
    Scheme := 'https://'
  else
  begin
    ErrorMessage := 'Use an HTTP or HTTPS address, for example http://helpdesk.intranet.';
    Exit;
  end;

  Authority := Copy(Candidate, Length(Scheme) + 1, MaxInt);
  if Authority = '' then
  begin
    ErrorMessage := 'Enter a server name or IP address.';
    Exit;
  end;

  { A single trailing slash is harmless; page paths are not accepted. }
  if Copy(Authority, Length(Authority), 1) = '/' then
    Delete(Authority, Length(Authority), 1);

  if (Authority = '') or
     (Pos('/', Authority) > 0) or
     (Pos('\', Authority) > 0) or
     (Pos('?', Authority) > 0) or
     (Pos('#', Authority) > 0) or
     (Pos('@', Authority) > 0) or
     (Pos(' ', Authority) > 0) or
     (Pos(#9, Authority) > 0) or
     (Pos('"', Authority) > 0) or
     (Pos('://', Authority) > 0) then
  begin
    ErrorMessage := 'Enter only the server address, without a page path, username, query, or fragment.';
    Exit;
  end;

  OutputValue := Scheme + Authority;
  Result := True;
end;

function HasWebView2RuntimeAt(RootKey: Integer): Boolean;
var
  Version: string;
begin
  Result :=
    RegQueryStringValue(RootKey,
      'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}',
      'pv', Version) and
    (Version <> '') and (Version <> '0.0.0.0');
end;

function IsWebView2RuntimeInstalled: Boolean;
begin
  { Check both registry views and both per-machine/per-user installations. }
  Result := HasWebView2RuntimeAt(HKLM32) or
    HasWebView2RuntimeAt(HKLM64) or
    HasWebView2RuntimeAt(HKCU32) or
    HasWebView2RuntimeAt(HKCU64);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Result := '';
  if IsWebView2RuntimeInstalled then
    Exit;

  try
    ExtractTemporaryFile('{#WebView2BootstrapperName}');
  except
    Result := 'The Microsoft Edge WebView2 Runtime is missing and its installer could not be extracted.';
    Exit;
  end;

  if not Exec(ExpandConstant('{tmp}\{#WebView2BootstrapperName}'),
      '/silent /install', ExpandConstant('{tmp}'), SW_HIDE,
      ewWaitUntilTerminated, ResultCode) then
  begin
    Result := 'The Microsoft Edge WebView2 Runtime is required. Setup could not start its installer.';
    Exit;
  end;

  if not IsWebView2RuntimeInstalled then
  begin
    Result := 'The Microsoft Edge WebView2 Runtime could not be verified after installation. Connect to the internet or ask IT to install the runtime, then run this setup again.';
    if ResultCode <> 0 then
      Result := Result + #13#10#13#10 + 'Runtime installer exit code: ' + IntToStr(ResultCode);
  end;
end;

procedure InitializeWizard;
begin
  WebsitePage := CreateCustomPage(wpSelectDir,
    'Helpdesk website address',
    'Enter the server address that this desktop app should open.');

  WebsiteInfoLabel := TNewStaticText.Create(WebsitePage);
  WebsiteInfoLabel.Parent := WebsitePage.Surface;
  WebsiteInfoLabel.Caption :=
    'Enter your organisation''s private helpdesk URL or internal DNS name. The app will verify the helpdesk page before connecting.';
  WebsiteInfoLabel.AutoSize := False;
  WebsiteInfoLabel.WordWrap := True;
  WebsiteInfoLabel.SetBounds(0, 0, WebsitePage.SurfaceWidth, ScaleY(42));

  WebsiteUrlEdit := TNewEdit.Create(WebsitePage);
  WebsiteUrlEdit.Parent := WebsitePage.Surface;
  WebsiteUrlEdit.SetBounds(0, ScaleY(52), WebsitePage.SurfaceWidth, ScaleY(25));
  WebsiteUrlEdit.Anchors := [akLeft, akTop, akRight];
  WebsiteUrlEdit.Text := '';

  WebsiteHintLabel := TNewStaticText.Create(WebsitePage);
  WebsiteHintLabel.Parent := WebsitePage.Surface;
  WebsiteHintLabel.Caption :=
    'Example: http://192.168.1.50:8080 or http://helpdesk.intranet. Enter the server address only, not /login.html.';
  WebsiteHintLabel.AutoSize := False;
  WebsiteHintLabel.WordWrap := True;
  WebsiteHintLabel.SetBounds(0, ScaleY(86), WebsitePage.SurfaceWidth, ScaleY(44));
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  ErrorMessage: string;
begin
  Result := True;
  if CurPageID = WebsitePage.ID then
  begin
    if not NormalizeWebsiteUrl(WebsiteUrlEdit.Text, NormalizedWebsiteUrl, ErrorMessage) then
    begin
      MsgBox(ErrorMessage, mbError, MB_OK);
      WebsiteUrlEdit.SetFocus;
      Result := False;
    end;
  end;
end;

function JsonEscape(Value: string): string;
begin
  Result := Value;
  StringChangeEx(Result, '\', '\\', True);
  StringChangeEx(Result, '"', '\"', True);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  SettingsDirectory: string;
  SettingsFile: string;
  JsonContent: string;
begin
  if CurStep = ssPostInstall then
  begin
    SettingsDirectory := ExpandConstant('{localappdata}\SecureITHelpdeskDesktop');
    if not ForceDirectories(SettingsDirectory) then
      RaiseException('Could not create the per-user settings directory.');

    SettingsFile := SettingsDirectory + '\settings.json';
    JsonContent := '{' + #13#10 +
      '  "HelpdeskUrl": "' + JsonEscape(NormalizedWebsiteUrl) + '"' + #13#10 +
      '}' + #13#10;

    if not SaveStringToFile(SettingsFile, JsonContent, False) then
      RaiseException('Could not save the helpdesk URL. Run setup again or contact IT.');
  end;
end;

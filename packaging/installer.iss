; AirSign v1.0.0 — Inno Setup 6 Windows Installer Script
; Per-user installation (no Administrator privileges required).

#define MyAppName "AirSign"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "AirSign"
#define MyAppExeName "AirSign.exe"
#define MyAppDesc "AirSign — Webcam Gaze & Gesture Anti-Shoulder-Surfing Shield"

[Setup]
AppId={{8D6E4A21-7C39-4E55-B1A8-94F2D3E7C102}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist\installer
OutputBaseFilename=AirSign-Setup-{#MyAppVersion}
SetupIconFile=..\assets\brand\airsign.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
InfoBeforeFile=INSTALLER_PRIVACY.txt
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
VersionInfoVersion=1.0.0.0
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoDescription={#MyAppDesc}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "Launch AirSign minimized at Windows sign-in (optional)"; GroupDescription: "Startup options:"; Flags: unchecked

[Files]
Source: "..\dist\AirSign\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\assets\brand\airsign.ico"; Comment: "{#MyAppDesc}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\assets\brand\airsign.ico"; Comment: "{#MyAppDesc}"; Tasks: desktopicon

[Registry]
; Optional HKCU Run entry — added ONLY with explicit user consent!
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "AirSign"; ValueData: """{app}\{#MyAppExeName}"" --minimized"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
// Clean uninstall prompt allowing the user to preserve or remove local config/history
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\AirSign');
    if DirExists(DataDir) and not UninstallSilent then
    begin
      if MsgBox('Do you want to keep your AirSign settings and activity history?' + #13#10 + #13#10 +
                'Folder: ' + DataDir + #13#10 +
                'Click YES to preserve your configuration, or NO to remove all AirSign data.',
                mbConfirmation, MB_YESNO) = IDNO then
      begin
        DelTree(DataDir, True, True, True);
      end;
    end;
  end;
end;

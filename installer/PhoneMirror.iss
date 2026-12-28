; PhoneMirror installer script (Inno Setup)
#define MyAppName "PhoneMirror"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Shishir"
#define MyAppURL "https://github.com/Shishir-ip/PhoneMirror"
#define MyAppExeName "PhoneMirror.exe"

[Setup]
AppId={{486EEAF5-549D-49C1-9078-5B9C8532FE78}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
OutputDir=C:\Users\SHISHIR\AppData\Local\Temp\qwenwork\phonemirror\dist
OutputBaseFilename=PhoneMirror-Setup-{#MyAppVersion}
SetupIconFile=C:\Users\SHISHIR\AppData\Local\Temp\qwenwork\phonemirror\icon.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "C:\Users\SHISHIR\AppData\Local\Temp\qwenwork\phonemirror\dist\PhoneMirror.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
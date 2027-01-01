; Inno Setup script for Clean Lyrics (Phase 3 draft).
; Build payload first:  build-installer.bat  (creates dist\CleanLyrics\)
; Then compile:         iscc installer.iss  ->  dist\CleanLyrics-Setup.exe
; NOTE: the Setup .exe is UNSIGNED. Windows SmartScreen will warn on first
; run ("Windows protected your PC") - users click "More info" then
; "Run anyway". Code signing is a later, paid step.

#define MyAppName "Clean Lyrics"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "Clean Lyrics contributors"

[Setup]
AppId={{7B8E2E10-CLEAN-LYRICS-0001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\CleanLyrics
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=CleanLyrics-Setup
SetupIconFile=
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "dist\CleanLyrics\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Clean Lyrics"; Filename: "{app}\CleanLyrics.exe"
Name: "{autodesktop}\Clean Lyrics"; Filename: "{app}\CleanLyrics.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CleanLyrics.exe"; Description: "Launch Clean Lyrics now"; Flags: nowait postinstall skipifsilent

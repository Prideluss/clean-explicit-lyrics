; Inno Setup script for Clean Explicit Lyrics (Phase 3 draft).
; Build payload first:  build-installer.bat  (creates dist\CleanExplicitLyrics\)
; Then compile:         iscc installer.iss  ->  dist\CleanExplicitLyrics-Setup.exe
; NOTE: the Setup .exe is UNSIGNED. Windows SmartScreen will warn on first
; run ("Windows protected your PC") - users click "More info" then
; "Run anyway". Code signing is a later, paid step.

#define MyAppName "Clean Explicit Lyrics"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "Clean Explicit Lyrics contributors"

[Setup]
AppId={{7B8E2E10-CLEAN-LYRICS-0001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\CleanExplicitLyrics
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=CleanExplicitLyrics-Setup
SetupIconFile=
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "dist\CleanExplicitLyrics\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Clean Explicit Lyrics"; Filename: "{app}\CleanExplicitLyrics.exe"
Name: "{autodesktop}\Clean Explicit Lyrics"; Filename: "{app}\CleanExplicitLyrics.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CleanExplicitLyrics.exe"; Description: "Launch Clean Explicit Lyrics now"; Flags: nowait postinstall skipifsilent

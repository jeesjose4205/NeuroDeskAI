[Setup]
AppId={{FCFBC018-7BB6-47E7-87EE-60974801E068}
AppName=NeuroDesk AI
AppVersion=0.1.0
InfoAfterFile=installer-notes.txt
DefaultDirName={localappdata}\Programs\NeuroDeskAI
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\NeuroDeskAI.exe
SetupIconFile=assets\logo.ico
OutputDir=dist
OutputBaseFilename=NeuroDeskAI-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\NeuroDeskAI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\NeuroDesk AI"; Filename: "{app}\NeuroDeskAI.exe"
Name: "{userdesktop}\NeuroDesk AI"; Filename: "{app}\NeuroDeskAI.exe"; Tasks: desktopicon

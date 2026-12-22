; Installeur Windows par utilisateur (Inno Setup), sans droits administrateur.
; Fabrication : ISCC /DVersion=x.y installeur\medpasteur.iss
; Ne JAMAIS y ajouter portable.txt (une copie installée n'est pas portable).
#ifndef Version
  #define Version "1.0"
#endif

[Setup]
AppId={{7B0E3A52-9C4D-4F1E-A6B8-2D5C9E1F4A73}
AppName=MedPasteur
AppVersion={#Version}
AppPublisher=Dr Geoffroy Dagher
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\MedPasteur
DisableDirPage=yes
DisableProgramGroupPage=yes
SetupIconFile=..\medpasteur\donnees\images\icone.ico
UninstallDisplayIcon={app}\MedPasteur.exe
OutputDir=..
OutputBaseFilename=MedPasteur-Installation
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "..\dist\MedPasteur.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\MedPasteur"; Filename: "{app}\MedPasteur.exe"
Name: "{autodesktop}\MedPasteur"; Filename: "{app}\MedPasteur.exe"; Tasks: bureau

[Registry]
; Désinstallation : retire le lancement au démarrage réglé dans le logiciel
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "MedPasteur"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\MedPasteur.exe"; Description: "{cm:LaunchProgram,MedPasteur}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Le logiciel reste en tâche de fond : le fermer avant de supprimer ses fichiers
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM MedPasteur.exe"; Flags: runhidden; RunOnceId: "fermer"

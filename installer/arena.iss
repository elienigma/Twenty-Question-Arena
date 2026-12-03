[Setup]
AppId=TwentyQuestionsArena
AppName=Twenty Questions Arena
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Twenty Questions Arena
DefaultGroupName=Twenty Questions Arena
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=..\dist
OutputBaseFilename=Twenty-Questions-Arena-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes

[Files]
Source: "..\dist\TwentyQuestionsArena\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Twenty Questions Arena"; Filename: "{app}\TwentyQuestionsArena.exe"
Name: "{userdesktop}\Twenty Questions Arena"; Filename: "{app}\TwentyQuestionsArena.exe"

[Run]
Filename: "{app}\TwentyQuestionsArena.exe"; Description: "Open Twenty Questions Arena"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then begin
    if MsgBox('Also remove my data? This erases your accounts, scores and settings.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{userappdata}\TwentyQuestionsArena'), True, True, True);
  end;
end;

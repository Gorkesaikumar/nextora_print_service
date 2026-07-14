; ============================================================
; Nextora Print Service — Inno Setup 6 Installer Script
; ============================================================
; Build with:
;   iscc installer\setup.iss
; Output:
;   dist\NextoraPrintServiceSetup.exe
; ============================================================

#define AppName    "Nextora Print Service"
#define AppVersion "1.0.0"
#define AppPublisher "Nextora Technologies"
#define AppURL "https://nextora.app"
#define AppExeName "NextoraPrintService.exe"
#define ManagerExe "NextoraPrintManager.exe"
#define ServiceName "NextoraPrintService"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/support
AppUpdatesURL={#AppURL}/updates

; Installation folder (default Program Files)
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
AllowNoIcons=no

; Output
OutputDir=dist
OutputBaseFilename=NextoraPrintServiceSetup
Compression=lzma2/ultra64
SolidCompression=yes
InternalCompressLevel=ultra64

; UI
WizardStyle=modern
WizardSizePercent=120
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#ManagerExe}

; Privileges
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog

; Misc
ChangesEnvironment=yes
ChangesAssociations=no
RestartIfNeededByRun=no
VersionInfoVersion={#AppVersion}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} Installer

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

; ============================================================
; WIZARD PAGES
; ============================================================
[CustomMessages]
english.WelcomeLabel2=This wizard will install [name/ver] on your computer.%n%nNextora Print Service manages receipt and kitchen printing for your restaurant POS.%n%nPlease close all other applications before proceeding.
english.FinishedLabel=Setup has finished installing [name] on your computer. The service will start automatically. You can manage it via the Print Manager application.

; ============================================================
; FILES
; ============================================================
[Files]
; Service executable
Source: "dist\{#AppExeName}";    DestDir: "{app}"; Flags: ignoreversion

; Desktop Manager executable
Source: "dist\{#ManagerExe}";    DestDir: "{app}"; Flags: ignoreversion

; Configuration (only if not already present)
Source: "config.json";           DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall

; Post-install / uninstall helpers
Source: "installer\post_install.py";     DestDir: "{app}\installer"; Flags: ignoreversion
Source: "installer\uninstall_helper.py"; DestDir: "{app}\installer"; Flags: ignoreversion

; Assets
Source: "assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs

; License
Source: "installer\LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

; ============================================================
; SHORTCUTS
; ============================================================
[Icons]
; Start Menu
Name: "{group}\{#AppName} Manager"; Filename: "{app}\{#ManagerExe}"; WorkingDir: "{app}"; IconFilename: "{app}\{#ManagerExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"

; Desktop shortcut
Name: "{autodesktop}\Nextora Print Manager"; Filename: "{app}\{#ManagerExe}"; WorkingDir: "{app}"; IconFilename: "{app}\{#ManagerExe}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut for Print Manager"; GroupDescription: "Additional icons:"; Flags: unchecked

; ============================================================
; REGISTRY
; ============================================================
[Registry]
; Application registry (HKLM)
Root: HKLM; Subkey: "SOFTWARE\Nextora\PrintService"; ValueType: string;  ValueName: "InstallDir";  ValueData: "{app}";            Flags: createvalueifdoesntexist uninsdeletekey
Root: HKLM; Subkey: "SOFTWARE\Nextora\PrintService"; ValueType: string;  ValueName: "Version";     ValueData: "{#AppVersion}";    Flags: createvalueifdoesntexist
Root: HKLM; Subkey: "SOFTWARE\Nextora\PrintService"; ValueType: dword;   ValueName: "ServicePort"; ValueData: "8989";             Flags: createvalueifdoesntexist
Root: HKLM; Subkey: "SOFTWARE\Nextora\PrintService"; ValueType: string;  ValueName: "ServiceName"; ValueData: "{#ServiceName}";   Flags: createvalueifdoesntexist

; Desktop Manager auto-start (HKCU — starts with user login)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "NextoraPrintManager"; ValueData: """{app}\{#ManagerExe}"""; Flags: uninsdeletevalue

; ============================================================
; RUN (post-install actions, executed as Administrator)
; ============================================================
[Run]
; 1. Register & start the Windows Service
Filename: "sc"; Parameters: "create {#ServiceName} binPath= ""{app}\{#AppExeName}"" DisplayName= ""{#AppName}"" start= auto type= own"; StatusMsg: "Registering Windows Service..."; Flags: runhidden shellexec waituntilterminated; Check: not IsServiceInstalled
Filename: "sc"; Parameters: "description {#ServiceName} ""{#AppName} — manages receipt and kitchen printing for Nextora POS."""; Flags: runhidden; Check: not IsServiceInstalled
Filename: "sc"; Parameters: "failure {#ServiceName} reset= 86400 actions= restart/5000/restart/30000/restart/60000"; StatusMsg: "Configuring crash recovery..."; Flags: runhidden
Filename: "sc"; Parameters: "failureflag {#ServiceName} 1"; Flags: runhidden
Filename: "sc"; Parameters: "start {#ServiceName}"; StatusMsg: "Starting Nextora Print Service..."; Flags: runhidden

; 2. Configure Windows Firewall (localhost-only)
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""{#AppName}"" dir=in action=allow protocol=TCP localport=8989 remoteip=127.0.0.1 enable=yes profile=any"; StatusMsg: "Configuring firewall..."; Flags: runhidden

; 3. Launch Desktop Manager (optional — for first-run experience)
Filename: "{app}\{#ManagerExe}"; Description: "Launch Nextora Print Manager"; Flags: nowait postinstall skipifsilent

; ============================================================
; UNINSTALL RUN
; ============================================================
[UninstallRun]
Filename: "sc"; Parameters: "stop {#ServiceName}";   Flags: runhidden; RunOnceId: "StopService"
Filename: "sc"; Parameters: "delete {#ServiceName}"; Flags: runhidden; RunOnceId: "DeleteService"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""{#AppName}"""; Flags: runhidden; RunOnceId: "RemoveFirewall"

; ============================================================
; Pascal Script — helper functions
; ============================================================
[Code]
function IsServiceInstalled: Boolean;
var
  ResultCode: Integer;
begin
  Exec('sc', 'query {#ServiceName}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := (ResultCode = 0);
end;

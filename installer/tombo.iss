; Instalador do TOMBO para Windows (Inno Setup 6).
; Compilar depois do PyInstaller:  iscc installer\tombo.iss
; Instala por usuário (sem pedir administrador), cria atalho no Menu Iniciar e,
; se a pessoa marcar, baixa a IA local logo no fim da instalação.

#define Versao GetEnv("TOMBO_VERSAO")
#if Versao == ""
  #define Versao "3.0.0"
#endif

[Setup]
AppId={{6B0E7C1A-5D2E-4E8B-9F3A-7A1C2D4E5F60}
AppName=TOMBO
AppVersion={#Versao}
AppPublisher=João Emanuel Leão
AppPublisherURL=https://github.com/eujoaoemanuel/TOMBO
DefaultDirName={localappdata}\Programs\TOMBO
DefaultGroupName=TOMBO
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=TOMBO-Setup-{#Versao}
SetupIconFile=tombo.ico
UninstallDisplayIcon={app}\TOMBO.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "atalho"; Description: "Criar atalho na área de trabalho"; Flags: unchecked
Name: "ia"; Description: "Baixar agora a IA local (cerca de 1,1 GB; dá para fazer depois pelo app)"; Flags: unchecked

[Files]
Source: "..\dist\TOMBO\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\TOMBO"; Filename: "{app}\TOMBO.exe"
Name: "{userdesktop}\TOMBO"; Filename: "{app}\TOMBO.exe"; Tasks: atalho

[Run]
Filename: "{app}\TOMBO.exe"; Parameters: "--baixar-ia"; StatusMsg: "Baixando a IA local (pode levar alguns minutos)…"; Tasks: ia; Flags: runhidden waituntilterminated
Filename: "{app}\TOMBO.exe"; Description: "Abrir o TOMBO"; Flags: postinstall nowait skipifsilent

; A gaveta e a IA baixada ficam em %APPDATA%\Tombo e não são apagadas ao desinstalar,
; para ninguém perder as referências numa reinstalação.

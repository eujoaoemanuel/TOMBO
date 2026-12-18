# PyInstaller: gera dist/TOMBO/ (pasta com TOMBO.exe e o que ele precisa).
# Rodar a partir da raiz do projeto:  pyinstaller installer/tombo.spec --noconfirm
from pathlib import Path

raiz = Path(SPECPATH).parent

a = Analysis(
    [str(raiz / "app.py")],
    pathex=[str(raiz)],
    datas=[(str(raiz / "tombo" / "app" / "ui"), "tombo/app/ui")],
    hiddenimports=["webview.platforms.edgechromium"],
    excludes=["discord", "tkinter", "matplotlib", "numpy"],     # o bot não vai junto com o app
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="TOMBO", console=False,
          icon=str(raiz / "installer" / "tombo.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="TOMBO")

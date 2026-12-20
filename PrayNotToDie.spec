# PyInstaller build: one PrayNotToDie.exe with every asset inside.
#     .venv\Scripts\python -m PyInstaller PrayNotToDie.spec --noconfirm
# The exe lands in dist\. save.json and settings.json are written next to it.
import os

# Bundle assets/ except the old JPEG versions of the menu and wave art (unused)
# and the .ico (only the exe's own icon needs it).
SKIP = {"Launch screen.jpeg", "Wave screen.jpeg", "icon.ico"}
datas = []
for folder, _, files in os.walk("assets"):
    for name in files:
        if name not in SKIP:
            datas.append((os.path.join(folder, name), folder))

a = Analysis(
    ["main.py"],
    datas=datas,
    excludes=["pytest", "tests", "tkinter", "unittest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="PrayNotToDie",
    icon="assets/icon.ico",
    console=False,          # no black console window behind the game
    upx=False,
)

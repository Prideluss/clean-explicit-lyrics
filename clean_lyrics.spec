# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Clean Explicit Lyrics (Windows, Phase 3 draft).

Build (from the release folder):
    pip install pyinstaller
    pyinstaller clean_lyrics.spec --noconfirm

Output: dist/CleanExplicitLyrics/CleanExplicitLyrics.exe (onedir).

KNOWN LIMITATION (tested): the frozen exe serves the UI/setup and runs
UVR separation, but GPU transcription currently crashes the process
because CUDA runtime DLLs (cublas/cudnn) are not bundled — in the script
install they come from UVR's torch/lib on PATH. Bundling them (via the
nvidia-cublas-cu12 / nvidia-cudnn-cu12 wheels, several hundred MB) is
future work. Until then, Install.bat + start.bat is the supported path.
"""
import os

block_cipher = None

a = Analysis(
    ["app.py"],
    pathex=[],
    binaries=[],
    datas=[("index.html", ".")],
    hiddenimports=[
        "faster_whisper", "ctranslate2", "soundfile", "scipy", "numpy",
        "flask", "yt_dlp",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CleanExplicitLyrics",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="CleanExplicitLyrics",
)

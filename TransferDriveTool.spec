# -*- mode: python ; coding: utf-8 -*-
"""
Google ドライブデータ移行ツール PyInstaller設定ファイル

このファイルはPyInstallerでexeファイルを生成するための設定です。
ビルド方法: pyinstaller TransferDriveTool.spec
"""

import os
from pathlib import Path

# プロジェクトのルートディレクトリ
ROOT_DIR = Path(SPECPATH)

# 分析設定
a = Analysis(
    ['run.py'],  # エントリーポイント
    pathex=[str(ROOT_DIR)],
    binaries=[],
    datas=[
        # 設定ファイルのテンプレート（配布用）
        ('config_dist/settings.json', 'config'),
        # サンプルCSVファイル
        ('templates/sample_input.csv', 'templates'),
    ],
    hiddenimports=[
        'tkinter',
        'tkinter.ttk',
        'tkinter.messagebox',
        'tkinter.filedialog',
        'tkinter.scrolledtext',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

# 実行ファイル用のデータをまとめる
pyz = PYZ(a.pure)

# 実行ファイルの設定
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='GoogleDriveTransferTool',  # 生成されるexeファイル名
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,  # UPX圧縮を使用（インストールされている場合）
    console=False,  # GUIアプリなのでコンソールは非表示
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# 配布用フォルダの設定
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='GoogleDriveTransferTool',  # 出力フォルダ名
)

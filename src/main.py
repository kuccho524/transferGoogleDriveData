# -*- coding: utf-8 -*-
"""
Google ドライブデータ移行ツール

メインエントリーポイント
"""

import sys
from pathlib import Path


def main() -> None:
    """
    アプリケーションのエントリーポイント

    処理内容:
    1. パスの設定
    2. 設定ファイルとログディレクトリの準備
    3. メインウィンドウの生成と起動
    """
    # アプリケーションのルートディレクトリを取得
    if getattr(sys, 'frozen', False):
        # PyInstallerでパッケージ化された場合
        app_dir = Path(sys.executable).parent
    else:
        # 通常の実行
        app_dir = Path(__file__).parent.parent

    # 設定ファイルとログディレクトリのパス
    config_path = app_dir / "config" / "settings.json"
    log_dir = app_dir / "logs"

    # ディレクトリの作成
    config_path.parent.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    # メインウィンドウの作成と起動
    from .gui.main_window import MainWindow
    window = MainWindow(str(config_path), str(log_dir))
    window.run()


if __name__ == "__main__":
    main()

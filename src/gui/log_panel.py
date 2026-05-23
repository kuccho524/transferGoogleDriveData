# -*- coding: utf-8 -*-
"""
ログパネルモジュール

実行ログを表示するパネルを提供
"""

import tkinter as tk
from tkinter import ttk, filedialog
from typing import Optional
from datetime import datetime
from pathlib import Path


class LogPanel:
    """ログパネルクラス"""

    # ログレベルごとの色設定
    LEVEL_COLORS = {
        'INFO': '#000000',      # 黒
        'SUCCESS': '#008000',   # 緑
        'ERROR': '#FF0000',     # 赤
        'WARNING': '#FFA500',   # オレンジ
        'DEBUG': '#808080',     # グレー
    }

    def __init__(self, parent: ttk.Frame, initial_dir: Optional[str] = None) -> None:
        """
        ログパネルの初期化

        Args:
            parent: 親フレーム
            initial_dir: 初期保存先ディレクトリ
        """
        self.parent = parent
        self._log_content: list = []
        self._last_save_dir: Optional[str] = initial_dir  # 前回の保存先を記憶

        self._create_widgets()

    def _create_widgets(self) -> None:
        """ウィジェットを作成"""
        # メインフレーム
        self.frame = ttk.LabelFrame(self.parent, text="実行ログ", padding=5)
        self.frame.pack(fill=tk.X, padx=5, pady=(0, 2))

        # テキストウィジェットとスクロールバーのフレーム
        text_frame = ttk.Frame(self.frame)
        text_frame.pack(fill=tk.BOTH, expand=True)

        # スクロールバー
        scrollbar = ttk.Scrollbar(text_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # テキストウィジェット
        self.text = tk.Text(
            text_frame,
            height=4,
            wrap=tk.WORD,
            state=tk.DISABLED,
            yscrollcommand=scrollbar.set,
            font=('Consolas', 9)
        )
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.text.yview)

        # タグの設定（色付け用）
        for level, color in self.LEVEL_COLORS.items():
            self.text.tag_configure(level, foreground=color)

    def append_log(self, message: str, level: str = "INFO") -> None:
        """
        ログメッセージを追加

        Args:
            message: ログメッセージ
            level: ログレベル (INFO, SUCCESS, ERROR, WARNING, DEBUG)
        """
        self._log_content.append((message, level))

        # テキストを有効化して追加
        self.text.config(state=tk.NORMAL)
        self.text.insert(tk.END, message + "\n", level)
        self.text.config(state=tk.DISABLED)

        # 最新行にスクロール
        self.text.see(tk.END)

    def clear(self) -> None:
        """ログ表示をクリア"""
        self._log_content.clear()
        self.text.config(state=tk.NORMAL)
        self.text.delete(1.0, tk.END)
        self.text.config(state=tk.DISABLED)

    def save_to_file(self, file_path: Optional[str] = None) -> tuple:
        """
        ログをファイルに保存

        Args:
            file_path: 保存先パス（Noneの場合はダイアログを表示）

        Returns:
            tuple: (保存成功時True, 保存先パス)
        """
        if file_path is None:
            # デフォルトのファイル名（日時付き）
            default_filename = f"transfer_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

            file_path = filedialog.asksaveasfilename(
                initialdir=self._last_save_dir,  # 前回の保存先
                initialfile=default_filename,     # デフォルトファイル名
                defaultextension=".log",
                filetypes=[
                    ("ログファイル", "*.log"),
                    ("テキストファイル", "*.txt"),
                    ("すべてのファイル", "*.*")
                ],
                title="ログを保存"
            )

        if not file_path:
            return False, None

        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                for message, _ in self._log_content:
                    f.write(message + '\n')

            # 保存先ディレクトリを記憶
            self._last_save_dir = str(Path(file_path).parent)

            return True, file_path
        except IOError:
            return False, None

    def set_initial_dir(self, dir_path: str) -> None:
        """
        初期保存先ディレクトリを設定

        Args:
            dir_path: ディレクトリパス
        """
        self._last_save_dir = dir_path

    def get_last_save_dir(self) -> Optional[str]:
        """
        前回の保存先ディレクトリを取得

        Returns:
            Optional[str]: ディレクトリパス
        """
        return self._last_save_dir

    def get_content(self) -> str:
        """
        ログの内容を取得

        Returns:
            str: ログの内容
        """
        return '\n'.join(message for message, _ in self._log_content)

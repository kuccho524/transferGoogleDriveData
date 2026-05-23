# -*- coding: utf-8 -*-
"""
一括入力タブモジュール

CSVファイルから複数件を読み込むタブを提供
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Callable, List, Optional
from pathlib import Path

from ..core.transfer_item import TransferItem
from ..core.csv_handler import CsvHandler


class BulkInputTab:
    """一括入力タブクラス"""

    def __init__(
        self,
        parent: ttk.Frame,
        on_load_callback: Callable[[List[TransferItem]], None]
    ) -> None:
        """
        一括入力タブの初期化

        Args:
            parent: 親フレーム
            on_load_callback: CSV読み込み完了時のコールバック
        """
        self.parent = parent
        self.on_load_callback = on_load_callback
        self._items: List[TransferItem] = []
        self._file_path: str = ""
        self._non_organizer_mode = False

        self._create_widgets()

    def _create_widgets(self) -> None:
        """ウィジェットを作成"""
        # メインフレーム
        self.frame = ttk.Frame(self.parent, padding=10)
        self.frame.pack(fill=tk.BOTH, expand=True)

        # ファイル選択フレーム
        file_frame = ttk.Frame(self.frame)
        file_frame.pack(fill=tk.X, pady=10)

        ttk.Label(file_frame, text="CSVファイル:").pack(side=tk.LEFT, padx=(0, 5))

        self._file_path_var = tk.StringVar()
        self._file_entry = ttk.Entry(
            file_frame,
            textvariable=self._file_path_var,
            width=40,
            state='readonly'
        )
        self._file_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        self._browse_btn = ttk.Button(
            file_frame,
            text="参照...",
            command=self.browse_file,
            width=10
        )
        self._browse_btn.pack(side=tk.LEFT, padx=5)

        # ボタンフレーム
        button_frame = ttk.Frame(self.frame)
        button_frame.pack(fill=tk.X, pady=10)

        self._load_btn = ttk.Button(
            button_frame,
            text="読み込み",
            command=self.load_csv,
            width=15
        )
        self._load_btn.pack(side=tk.LEFT, padx=5)

        self._template_btn = ttk.Button(
            button_frame,
            text="テンプレート作成",
            command=self._create_template,
            width=18
        )
        self._template_btn.pack(side=tk.LEFT, padx=5)

        self._clear_btn = ttk.Button(
            button_frame,
            text="クリア",
            command=self.clear,
            width=15
        )
        self._clear_btn.pack(side=tk.LEFT, padx=5)

        # 情報表示フレーム
        info_frame = ttk.Frame(self.frame)
        info_frame.pack(fill=tk.X, pady=10)

        self._count_label = ttk.Label(
            info_frame,
            text="読み込み件数: 0件"
        )
        self._count_label.pack(side=tk.LEFT)

        # エラー表示エリア
        error_frame = ttk.LabelFrame(self.frame, text="読み込み結果", padding=5)
        error_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        scrollbar = ttk.Scrollbar(error_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._error_text = tk.Text(
            error_frame,
            height=6,
            wrap=tk.WORD,
            state=tk.DISABLED,
            yscrollcommand=scrollbar.set
        )
        self._error_text.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self._error_text.yview)

        # タグ設定
        self._error_text.tag_configure('error', foreground='red')
        self._error_text.tag_configure('success', foreground='green')
        self._error_text.tag_configure('info', foreground='black')

        # CSVフォーマット説明
        help_frame = ttk.LabelFrame(self.frame, text="CSVフォーマット", padding=5)
        help_frame.pack(fill=tk.X, pady=10)

        self._help_text_normal = (
            "必須カラム: target_user, source_folder_id, destination_folder_id\n"
            "例:\n"
            "target_user,source_folder_id,destination_folder_id\n"
            "user@example.com,1AbCdEfGhIjK...,2BcDeFgHiJkL..."
        )
        self._help_text_non_organizer = (
            "必須カラム: admin_user, target_user, source_folder_id, destination_folder_id\n"
            "例:\n"
            "admin_user,target_user,source_folder_id,destination_folder_id\n"
            "admin@example.com,user@example.com,1AbCdEfGhIjK...,2BcDeFgHiJkL..."
        )
        self._help_label = ttk.Label(
            help_frame, text=self._help_text_normal, font=('Consolas', 9)
        )
        self._help_label.pack(anchor=tk.W)

    def browse_file(self) -> None:
        """ファイル選択ダイアログを表示"""
        file_path = filedialog.askopenfilename(
            title="CSVファイルを選択",
            filetypes=[
                ("CSVファイル", "*.csv"),
                ("すべてのファイル", "*.*")
            ]
        )

        if file_path:
            self._file_path = file_path
            self._file_path_var.set(file_path)

    def load_csv(self) -> None:
        """CSVファイルを読み込み"""
        if not self._file_path:
            messagebox.showwarning("警告", "ファイルを選択してください")
            return

        # エラー表示をクリア
        self._clear_error_text()

        # CSVファイルの読み込み
        items, errors = CsvHandler.read_csv(
            self._file_path, non_organizer_mode=self._non_organizer_mode
        )

        self._items = items

        # 結果の表示
        self._error_text.config(state=tk.NORMAL)

        if items:
            self._error_text.insert(
                tk.END,
                f"正常に {len(items)} 件を読み込みました\n\n",
                'success'
            )

        if errors:
            self._error_text.insert(tk.END, "エラー:\n", 'error')
            for error in errors:
                self._error_text.insert(tk.END, f"  {error}\n", 'error')

        self._error_text.config(state=tk.DISABLED)

        # 件数更新
        self._count_label.config(text=f"読み込み件数: {len(items)}件")

        # コールバック呼び出し
        if items:
            self.on_load_callback(items)

    def _create_template(self) -> None:
        """テンプレートファイルを作成"""
        file_path = filedialog.asksaveasfilename(
            title="テンプレートを保存",
            defaultextension=".csv",
            filetypes=[
                ("CSVファイル", "*.csv"),
                ("すべてのファイル", "*.*")
            ],
            initialfile="template.csv"
        )

        if file_path:
            success, error = CsvHandler.create_template(
                file_path, non_organizer_mode=self._non_organizer_mode
            )
            if success:
                messagebox.showinfo("成功", f"テンプレートを作成しました:\n{file_path}")
            else:
                messagebox.showerror("エラー", f"テンプレートの作成に失敗しました:\n{error}")

    def _clear_error_text(self) -> None:
        """エラー表示をクリア"""
        self._error_text.config(state=tk.NORMAL)
        self._error_text.delete(1.0, tk.END)
        self._error_text.config(state=tk.DISABLED)

    def clear(self) -> None:
        """読み込み内容をクリア"""
        self._items.clear()
        self._file_path = ""
        self._file_path_var.set("")
        self._count_label.config(text="読み込み件数: 0件")
        self._clear_error_text()

    def set_non_organizer_mode(self, enabled: bool) -> None:
        """
        非管理者モードの切替

        Args:
            enabled: 非管理者モードを有効にする場合True
        """
        self._non_organizer_mode = enabled

        # ヘルプテキストを更新
        if enabled:
            self._help_label.config(text=self._help_text_non_organizer)
        else:
            self._help_label.config(text=self._help_text_normal)

    def get_items(self) -> List[TransferItem]:
        """
        読み込み済みアイテムを取得

        Returns:
            List[TransferItem]: アイテムリスト
        """
        return self._items.copy()

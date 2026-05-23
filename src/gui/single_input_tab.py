# -*- coding: utf-8 -*-
"""
単体入力タブモジュール

1件ずつ手動入力するためのタブを提供
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from typing import Callable, List, Optional

from ..core.transfer_item import TransferItem
from ..core.validator import Validator


class SingleInputTab:
    """単体入力タブクラス"""

    def __init__(
        self,
        parent: ttk.Frame,
        on_add_callback: Callable[[TransferItem], bool]
    ) -> None:
        """
        単体入力タブの初期化

        Args:
            parent: 親フレーム
            on_add_callback: アイテム追加時のコールバック
        """
        self.parent = parent
        self.on_add_callback = on_add_callback
        self._non_organizer_mode = False

        self._create_widgets()

    def _create_widgets(self) -> None:
        """ウィジェットを作成"""
        # メインフレーム
        self.frame = ttk.Frame(self.parent, padding=(5, 5, 5, 0))
        self.frame.pack(fill=tk.BOTH, expand=True)

        # 入力フォーム
        form_frame = ttk.Frame(self.frame)
        form_frame.pack(fill=tk.X, pady=(0, 0))

        # オーナー権限譲渡先
        row = 0
        ttk.Label(form_frame, text="オーナー権限譲渡先:").grid(
            row=row, column=0, sticky=tk.W, pady=2
        )
        row += 1

        self._target_user_var = tk.StringVar()
        self._target_user_entry = ttk.Entry(
            form_frame,
            textvariable=self._target_user_var,
            width=53
        )
        self._target_user_entry.grid(row=row, column=0, sticky=tk.EW, pady=(0, 5))

        # 管理者メールアドレス（非管理者モード用、初期非表示）
        row += 1
        self._admin_label = ttk.Label(form_frame, text="管理者メールアドレス:")
        self._admin_frame_row = row
        # ラベル用の行
        row += 1
        self._admin_entry_row = row

        self._admin_user_var = tk.StringVar()
        self._admin_user_entry = ttk.Entry(
            form_frame,
            textvariable=self._admin_user_var,
            width=53
        )
        # 初期状態では非表示（grid_remove で管理）

        # 共有ドライブのフォルダID
        row += 1
        ttk.Label(form_frame, text="共有ドライブのフォルダID:").grid(
            row=row, column=0, sticky=tk.W, pady=2
        )
        row += 1

        self._source_id_var = tk.StringVar()
        self._source_id_entry = ttk.Entry(
            form_frame,
            textvariable=self._source_id_var,
            width=53
        )
        self._source_id_entry.grid(row=row, column=0, sticky=tk.EW, pady=(0, 5))

        # 移動先ドライブのフォルダID
        row += 1
        ttk.Label(form_frame, text="移動先ドライブのフォルダID:").grid(
            row=row, column=0, sticky=tk.W, pady=2
        )
        row += 1

        self._dest_id_var = tk.StringVar()
        self._dest_id_entry = ttk.Entry(
            form_frame,
            textvariable=self._dest_id_var,
            width=53
        )
        self._dest_id_entry.grid(row=row, column=0, sticky=tk.EW, pady=(0, 5))

        # ログ保存先
        row += 1
        ttk.Label(form_frame, text="ログ保存先:").grid(
            row=row, column=0, sticky=tk.W, pady=2
        )
        row += 1

        log_dir_frame = ttk.Frame(form_frame)
        log_dir_frame.grid(row=row, column=0, sticky=tk.EW, pady=(0, 2))

        self._log_dir_var = tk.StringVar()
        self._log_dir_entry = ttk.Entry(
            log_dir_frame,
            textvariable=self._log_dir_var,
            width=43
        )
        self._log_dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self._browse_btn = ttk.Button(
            log_dir_frame,
            text="参照...",
            command=self._browse_log_dir,
            width=8
        )
        self._browse_btn.pack(side=tk.LEFT, padx=(5, 0))

        # ボタンフレーム
        button_frame = ttk.Frame(self.frame)
        button_frame.pack(fill=tk.X, pady=(0, 0))

        self._add_btn = ttk.Button(
            button_frame,
            text="リストに追加",
            command=self.add_to_list,
            width=15
        )
        self._add_btn.pack(side=tk.LEFT, padx=5)

        self._clear_btn = ttk.Button(
            button_frame,
            text="入力クリア",
            command=self.clear_inputs,
            width=15
        )
        self._clear_btn.pack(side=tk.LEFT, padx=5)

        # エラー表示ラベル
        self._error_label = ttk.Label(
            self.frame,
            text="",
            foreground='red'
        )
        self._error_label.pack(fill=tk.X, pady=(0, 0))

        # Enterキーでの追加
        self._target_user_entry.bind('<Return>', lambda e: self.add_to_list())
        self._admin_user_entry.bind('<Return>', lambda e: self.add_to_list())
        self._source_id_entry.bind('<Return>', lambda e: self.add_to_list())
        self._dest_id_entry.bind('<Return>', lambda e: self.add_to_list())

    def add_to_list(self) -> None:
        """入力内容をリストに追加"""
        # エラー表示をクリア
        self._error_label.config(text="")

        # 検証
        valid, errors = self.validate()
        if not valid:
            self._error_label.config(text="\n".join(errors))
            return

        # TransferItemの作成
        admin_user = (
            self._admin_user_var.get().strip()
            if self._non_organizer_mode else None
        )
        item = TransferItem(
            target_user=self._target_user_var.get().strip(),
            source_folder_id=self._source_id_var.get().strip(),
            destination_folder_id=self._dest_id_var.get().strip(),
            admin_user=admin_user if admin_user else None
        )

        # コールバック呼び出し
        if self.on_add_callback(item):
            # 成功時は入力欄をクリア（ユーザーは残す）
            self._source_id_var.set("")
            self._dest_id_var.set("")
            self._source_id_entry.focus()

    def validate(self) -> tuple:
        """
        入力値の検証

        Returns:
            Tuple[bool, List[str]]: (検証結果, エラーメッセージリスト)
        """
        errors = []

        # メールアドレスの検証
        valid, msg = Validator.validate_email(self._target_user_var.get())
        if not valid:
            errors.append(msg)

        # 非管理者モード時の管理者メール検証
        if self._non_organizer_mode:
            valid, msg = Validator.validate_admin_email(
                self._admin_user_var.get()
            )
            if not valid:
                errors.append(msg)

        # 移行元フォルダIDの検証
        valid, msg = Validator.validate_folder_id(
            self._source_id_var.get(),
            "共有ドライブのフォルダID"
        )
        if not valid:
            errors.append(msg)

        # 移行先フォルダIDの検証
        valid, msg = Validator.validate_folder_id(
            self._dest_id_var.get(),
            "移動先ドライブのフォルダID"
        )
        if not valid:
            errors.append(msg)

        return len(errors) == 0, errors

    def _browse_log_dir(self) -> None:
        """ログ保存先ディレクトリを選択"""
        current_dir = self._log_dir_var.get()
        dir_path = filedialog.askdirectory(
            initialdir=current_dir if current_dir else None,
            title="ログ保存先を選択"
        )
        if dir_path:
            self._log_dir_var.set(dir_path)

    def clear_inputs(self) -> None:
        """入力欄をクリア"""
        self._target_user_var.set("")
        self._admin_user_var.set("")
        self._source_id_var.set("")
        self._dest_id_var.set("")
        self._error_label.config(text="")
        self._target_user_entry.focus()

    def set_target_user(self, email: str) -> None:
        """
        オーナー権限譲渡先を設定

        Args:
            email: メールアドレス
        """
        self._target_user_var.set(email)

    def update_recent_users(self, users: List[str]) -> None:
        """
        最近使用したユーザーリストを更新（互換性のため残置）

        Args:
            users: ユーザーリスト
        """
        # 現在は使用していないが、互換性のため関数は残す
        pass

    def get_target_user(self) -> str:
        """
        現在入力されているオーナー権限譲渡先を取得

        Returns:
            str: メールアドレス
        """
        return self._target_user_var.get().strip()

    def get_log_dir(self) -> str:
        """
        現在設定されているログ保存先を取得

        Returns:
            str: ディレクトリパス
        """
        return self._log_dir_var.get().strip()

    def set_log_dir(self, dir_path: str) -> None:
        """
        ログ保存先を設定

        Args:
            dir_path: ディレクトリパス
        """
        self._log_dir_var.set(dir_path)

    def set_non_organizer_mode(self, enabled: bool) -> None:
        """
        非管理者モードの切替

        Args:
            enabled: 非管理者モードを有効にする場合True
        """
        self._non_organizer_mode = enabled

        if enabled:
            # 管理者メールフィールドを表示
            self._admin_label.grid(
                row=self._admin_frame_row, column=0, sticky=tk.W, pady=2
            )
            self._admin_user_entry.grid(
                row=self._admin_entry_row, column=0, sticky=tk.EW, pady=(0, 5)
            )
        else:
            # 管理者メールフィールドを非表示
            self._admin_label.grid_remove()
            self._admin_user_entry.grid_remove()
            self._admin_user_var.set("")

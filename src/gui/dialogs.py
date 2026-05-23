# -*- coding: utf-8 -*-
"""
ダイアログモジュール

確認ダイアログ、進捗ダイアログ、結果ダイアログを提供
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import List, Optional

from ..core.transfer_item import TransferItem, ExecutionResult


class ConfirmDialog:
    """実行確認ダイアログ"""

    def __init__(
        self,
        parent: tk.Tk,
        items: List[TransferItem],
        non_organizer_mode: bool = False
    ) -> None:
        """
        確認ダイアログの初期化

        Args:
            parent: 親ウィンドウ
            items: 実行対象アイテムリスト
            non_organizer_mode: 非管理者モードの場合True
        """
        self.parent = parent
        self.items = items
        self.non_organizer_mode = non_organizer_mode
        self.result = False

    def show(self) -> bool:
        """
        ダイアログを表示

        Returns:
            bool: 実行が承認された場合True
        """
        # ダイアログウィンドウ作成
        self.dialog = tk.Toplevel(self.parent)
        self.dialog.title("実行確認")
        self.dialog.geometry("550x450")
        self.dialog.resizable(False, False)
        self.dialog.transient(self.parent)
        self.dialog.grab_set()

        # 中央に配置
        self.dialog.update_idletasks()
        x = self.parent.winfo_x() + (self.parent.winfo_width() - 550) // 2
        y = self.parent.winfo_y() + (self.parent.winfo_height() - 450) // 2
        self.dialog.geometry(f"+{x}+{y}")

        # コンテンツ
        content_frame = ttk.Frame(self.dialog, padding=20)
        content_frame.pack(fill=tk.BOTH, expand=True)

        # タイトル
        title_label = ttk.Label(
            content_frame,
            text="実行確認",
            font=('', 14, 'bold')
        )
        title_label.pack(pady=(0, 10))

        # 件数表示
        count_label = ttk.Label(
            content_frame,
            text=f"以下の {len(self.items)} 件を実行します",
            font=('', 10)
        )
        count_label.pack(pady=(0, 10))

        # 実行一覧
        tree_frame = ttk.Frame(content_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        if self.non_organizer_mode:
            columns = ('user', 'admin', 'source', 'dest')
            tree = ttk.Treeview(
                tree_frame,
                columns=columns,
                show='headings',
                height=10,
                yscrollcommand=scrollbar.set
            )
            tree.heading('user', text='対象ユーザー')
            tree.heading('admin', text='管理者')
            tree.heading('source', text='移行元ID')
            tree.heading('dest', text='移行先ID')

            tree.column('user', width=140)
            tree.column('admin', width=140)
            tree.column('source', width=110)
            tree.column('dest', width=110)

            for item in self.items:
                tree.insert('', tk.END, values=(
                    item.target_user,
                    item.admin_user or '',
                    item.source_folder_id[:12] + '...' if len(item.source_folder_id) > 12 else item.source_folder_id,
                    item.destination_folder_id[:12] + '...' if len(item.destination_folder_id) > 12 else item.destination_folder_id
                ))
        else:
            columns = ('user', 'source', 'dest')
            tree = ttk.Treeview(
                tree_frame,
                columns=columns,
                show='headings',
                height=10,
                yscrollcommand=scrollbar.set
            )
            tree.heading('user', text='対象ユーザー')
            tree.heading('source', text='移行元ID')
            tree.heading('dest', text='移行先ID')

            tree.column('user', width=180)
            tree.column('source', width=150)
            tree.column('dest', width=150)

            for item in self.items:
                tree.insert('', tk.END, values=(
                    item.target_user,
                    item.source_folder_id[:15] + '...' if len(item.source_folder_id) > 15 else item.source_folder_id,
                    item.destination_folder_id[:15] + '...' if len(item.destination_folder_id) > 15 else item.destination_folder_id
                ))

        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=tree.yview)

        # 注意文
        if self.non_organizer_mode:
            warning_text = (
                "※ この操作は取り消せません\n"
                "※ 管理者アカウント経由でデータ移行後、オーナー権限を譲渡します"
            )
        else:
            warning_text = "※ この操作は取り消せません"

        warning_label = ttk.Label(
            content_frame,
            text=warning_text,
            foreground='red'
        )
        warning_label.pack(pady=10)

        # ボタンフレーム
        button_frame = ttk.Frame(content_frame)
        button_frame.pack(fill=tk.X, pady=(10, 0))

        cancel_btn = ttk.Button(
            button_frame,
            text="キャンセル",
            command=self._on_cancel,
            width=15
        )
        cancel_btn.pack(side=tk.RIGHT, padx=5)

        execute_btn = ttk.Button(
            button_frame,
            text="実行する",
            command=self._on_execute,
            width=15
        )
        execute_btn.pack(side=tk.RIGHT, padx=5)

        # ダイアログを閉じるまで待機
        self.dialog.wait_window()

        return self.result

    def _on_execute(self) -> None:
        """実行ボタン押下時の処理"""
        self.result = True
        self.dialog.destroy()

    def _on_cancel(self) -> None:
        """キャンセルボタン押下時の処理"""
        self.result = False
        self.dialog.destroy()


class ProgressDialog:
    """実行進捗ダイアログ"""

    def __init__(
        self, parent: tk.Tk, total: int, multi_phase: bool = False
    ) -> None:
        """
        進捗ダイアログの初期化

        Args:
            parent: 親ウィンドウ
            total: 総処理件数
            multi_phase: 複数フェーズ表示の場合True（非管理者モード用）
        """
        self.parent = parent
        self.total = total
        self._multi_phase = multi_phase
        self._is_cancelled = False
        self._create_dialog()

    def _create_dialog(self) -> None:
        """ダイアログを作成"""
        dialog_height = 260 if self._multi_phase else 200

        self.dialog = tk.Toplevel(self.parent)
        self.dialog.title("実行中")
        self.dialog.geometry(f"400x{dialog_height}")
        self.dialog.resizable(False, False)
        self.dialog.transient(self.parent)
        self.dialog.grab_set()
        self.dialog.protocol("WM_DELETE_WINDOW", self._on_cancel)

        # 中央に配置
        self.dialog.update_idletasks()
        x = self.parent.winfo_x() + (self.parent.winfo_width() - 400) // 2
        y = self.parent.winfo_y() + (self.parent.winfo_height() - dialog_height) // 2
        self.dialog.geometry(f"+{x}+{y}")

        # コンテンツ
        content_frame = ttk.Frame(self.dialog, padding=20)
        content_frame.pack(fill=tk.BOTH, expand=True)

        # タイトル
        self._title_label = ttk.Label(
            content_frame,
            text="実行中...",
            font=('', 12, 'bold')
        )
        self._title_label.pack(pady=(0, 15))

        # メインプログレスバー
        self._progress_var = tk.DoubleVar(value=0)
        self._progressbar = ttk.Progressbar(
            content_frame,
            variable=self._progress_var,
            maximum=100,
            length=350
        )
        self._progressbar.pack(pady=5)

        # 進捗テキスト
        self._progress_label = ttk.Label(
            content_frame,
            text=f"処理中 (0/{self.total})"
        )
        self._progress_label.pack(pady=3)

        # フェーズ表示（multi_phase時のみ）
        if self._multi_phase:
            self._phase_label = ttk.Label(
                content_frame,
                text="",
                foreground='#555555'
            )
            self._phase_label.pack(pady=(3, 0))

            self._sub_progress_var = tk.DoubleVar(value=0)
            self._sub_progressbar = ttk.Progressbar(
                content_frame,
                variable=self._sub_progress_var,
                maximum=100,
                length=350
            )
            self._sub_progressbar.pack(pady=3)

        # 現在処理中
        self._current_label = ttk.Label(
            content_frame,
            text="",
            foreground='gray'
        )
        self._current_label.pack(pady=3)

        # キャンセルボタン
        self._cancel_btn = ttk.Button(
            content_frame,
            text="キャンセル",
            command=self._on_cancel,
            width=15
        )
        self._cancel_btn.pack(pady=5)

    def update(self, current: int, message: str) -> None:
        """
        進捗を更新

        Args:
            current: 現在の処理番号
            message: 表示メッセージ
        """
        progress = (current / self.total) * 100 if self.total > 0 else 0
        self._progress_var.set(progress)
        self._progress_label.config(text=f"処理中 ({current}/{self.total})")
        self._current_label.config(text=message)
        self.dialog.update()

    def update_phase(self, phase_name: str, current: int, phase_total: int) -> None:
        """
        フェーズ進捗を更新（非管理者モード用）

        Args:
            phase_name: フェーズ名
            current: 現在の進捗
            phase_total: フェーズ合計
        """
        if not self._multi_phase:
            return

        if phase_total > 0:
            sub_progress = (current / phase_total) * 100
        else:
            sub_progress = 0

        self._sub_progress_var.set(sub_progress)
        if phase_total > 1:
            self._phase_label.config(
                text=f"{phase_name} ({current}/{phase_total})"
            )
        else:
            self._phase_label.config(text=phase_name)
        self.dialog.update()

    def close(self) -> None:
        """ダイアログを閉じる"""
        if self.dialog.winfo_exists():
            self.dialog.destroy()

    def is_cancelled(self) -> bool:
        """
        キャンセルされたかどうかを確認

        Returns:
            bool: キャンセルされた場合True
        """
        return self._is_cancelled

    def _on_cancel(self) -> None:
        """キャンセルボタン押下時の処理"""
        if messagebox.askyesno("確認", "実行をキャンセルしますか？"):
            self._is_cancelled = True
            self._cancel_btn.config(state=tk.DISABLED)
            self._title_label.config(text="キャンセル中...")


class ResultDialog:
    """実行結果ダイアログ"""

    def __init__(self, parent: tk.Tk, results: List[ExecutionResult]) -> None:
        """
        結果ダイアログの初期化

        Args:
            parent: 親ウィンドウ
            results: 実行結果リスト
        """
        self.parent = parent
        self.results = results

    def show(self) -> None:
        """ダイアログを表示"""
        # 結果の集計
        success_count = sum(1 for r in self.results if r.success)
        failed_count = len(self.results) - success_count
        partial_count = sum(
            1 for r in self.results
            if r.item.status.name == 'PARTIAL'
        )
        total_time = sum(r.execution_time for r in self.results)

        # オーナー譲渡結果があるか判定
        has_ownership_results = any(
            r.ownership_results for r in self.results
        )

        # ダイアログウィンドウ作成
        dialog_height = 500 if has_ownership_results else 400
        dialog = tk.Toplevel(self.parent)
        dialog.title("実行結果")
        dialog.geometry(f"550x{dialog_height}")
        dialog.resizable(False, False)
        dialog.transient(self.parent)
        dialog.grab_set()

        # 中央に配置
        dialog.update_idletasks()
        x = self.parent.winfo_x() + (self.parent.winfo_width() - 550) // 2
        y = self.parent.winfo_y() + (self.parent.winfo_height() - dialog_height) // 2
        dialog.geometry(f"+{x}+{y}")

        # コンテンツ
        content_frame = ttk.Frame(dialog, padding=20)
        content_frame.pack(fill=tk.BOTH, expand=True)

        # タイトル
        title_label = ttk.Label(
            content_frame,
            text="実行完了",
            font=('', 14, 'bold')
        )
        title_label.pack(pady=(0, 15))

        # サマリー
        summary_frame = ttk.LabelFrame(content_frame, text="実行結果サマリー", padding=10)
        summary_frame.pack(fill=tk.X, pady=10)

        summary_text = f"総件数: {len(self.results)}件\n"
        summary_text += f"成功: {success_count}件\n"
        if partial_count > 0:
            summary_text += f"一部失敗: {partial_count}件\n"
        summary_text += f"失敗: {failed_count - partial_count}件\n"
        summary_text += f"実行時間: {total_time:.1f}秒"

        summary_label = ttk.Label(summary_frame, text=summary_text, font=('', 10))
        summary_label.pack(pady=5)

        # 詳細一覧
        has_failures = failed_count > 0 or has_ownership_results
        if has_failures:
            detail_frame = ttk.LabelFrame(content_frame, text="詳細", padding=10)
            detail_frame.pack(fill=tk.BOTH, expand=True, pady=10)

            scrollbar = ttk.Scrollbar(detail_frame)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

            text = tk.Text(
                detail_frame,
                height=10,
                wrap=tk.WORD,
                yscrollcommand=scrollbar.set
            )
            text.pack(fill=tk.BOTH, expand=True)
            scrollbar.config(command=text.yview)

            # タグ設定
            text.tag_configure('header', font=('', 10, 'bold'))
            text.tag_configure('success', foreground='green')
            text.tag_configure('error', foreground='red')
            text.tag_configure('warning', foreground='#FF8C00')

            for result in self.results:
                if not result.success or result.ownership_results:
                    text.insert(tk.END, f"■ {result.item.target_user}", 'header')
                    text.insert(
                        tk.END,
                        f" [{result.item.status.value}]\n",
                        'warning' if result.item.status.name == 'PARTIAL' else 'error'
                    )

                    if result.error and not result.ownership_results:
                        text.insert(tk.END, f"  エラー: {result.error}\n", 'error')

                    # オーナー譲渡の個別結果
                    if result.ownership_results:
                        text.insert(
                            tk.END,
                            f"  オーナー譲渡: {result.transferred_files}/{result.total_files}件成功\n"
                        )
                        for oresult in result.ownership_results:
                            if oresult.success:
                                text.insert(
                                    tk.END,
                                    f"    ✓ {oresult.file_name or oresult.file_id}\n",
                                    'success'
                                )
                            else:
                                text.insert(
                                    tk.END,
                                    f"    ✗ {oresult.file_name or oresult.file_id}: {oresult.error}\n",
                                    'error'
                                )

                    text.insert(tk.END, "\n")

            text.config(state=tk.DISABLED)

        # 閉じるボタン
        close_btn = ttk.Button(
            content_frame,
            text="閉じる",
            command=dialog.destroy,
            width=15
        )
        close_btn.pack(pady=10)

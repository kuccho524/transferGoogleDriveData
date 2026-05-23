# -*- coding: utf-8 -*-
"""
メインウィンドウモジュール

アプリケーションのメインウィンドウを提供
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import time
from typing import List, Optional
from pathlib import Path

from ..core.transfer_item import TransferItem, TransferStatus, ExecutionResult
from ..core.validator import Validator
from ..core.gam_executor import GamExecutor
from ..core.config_manager import ConfigManager
from ..utils.logger import AppLogger

from .single_input_tab import SingleInputTab
from .bulk_input_tab import BulkInputTab
from .preview_panel import PreviewPanel
from .log_panel import LogPanel
from .dialogs import ConfirmDialog, ProgressDialog, ResultDialog


class MainWindow:
    """メインウィンドウクラス"""

    WINDOW_TITLE = "Google ドライブデータ移行ツール"
    WINDOW_SIZE = "900x800"

    def __init__(self, config_path: str, log_dir: str) -> None:
        """
        メインウィンドウの初期化

        Args:
            config_path: 設定ファイルのパス
            log_dir: ログ出力ディレクトリ
        """
        # 設定とロガーの初期化
        self.config_manager = ConfigManager(config_path)
        self.logger = AppLogger(log_dir)

        # GAM実行クラスの初期化
        timeout = self.config_manager.get('settings.gam_timeout', 60)
        self.executor = GamExecutor(self.logger, timeout)

        # 移行アイテムリスト
        self._transfer_items: List[TransferItem] = []

        # 非管理者モードフラグ
        self._is_non_organizer_mode = False

        # 実行中フラグ
        self._is_executing = False

        # 進捗ダイアログ
        self._progress_dialog: Optional[ProgressDialog] = None

        # ウィンドウ作成
        self._create_window()
        self._create_widgets()

        # ログコールバック設定
        self.logger.set_gui_callback(self._on_log_message)

        # 起動ログ
        self.logger.info("アプリケーション起動")

        # GAMの確認
        self._check_gam()

    def _create_window(self) -> None:
        """ウィンドウを作成"""
        self.root = tk.Tk()
        self.root.title(self.WINDOW_TITLE)
        self.root.geometry(self.WINDOW_SIZE)
        self.root.minsize(800, 650)

        # ウィンドウを画面中央に配置
        self.root.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - 900) // 2
        y = (screen_height - 800) // 2
        self.root.geometry(f"+{x}+{y}")

        # ウィンドウ閉じる時の処理
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

    def _create_widgets(self) -> None:
        """ウィジェットを作成"""
        # メインコンテナ
        main_container = ttk.Frame(self.root, padding=5)
        main_container.pack(fill=tk.BOTH, expand=True)

        # 権限モード選択
        self._create_permission_mode(main_container)

        # 上部: タブ（入力エリア）
        self._create_input_area(main_container)

        # 中部: プレビューパネル
        self._create_preview_area(main_container)

        # 下部: ログパネルとボタン
        self._create_bottom_area(main_container)

        # ステータスバー
        self._create_status_bar()

    def _create_permission_mode(self, parent: ttk.Frame) -> None:
        """権限モード選択エリアを作成"""
        mode_frame = ttk.LabelFrame(parent, text="権限モード", padding=5)
        mode_frame.pack(fill=tk.X, pady=(0, 5))

        self._permission_mode_var = tk.StringVar(value="organizer")

        organizer_rb = ttk.Radiobutton(
            mode_frame,
            text="管理者権限あり（organizer）",
            variable=self._permission_mode_var,
            value="organizer",
            command=self._on_permission_mode_changed
        )
        organizer_rb.pack(side=tk.LEFT, padx=(5, 20))

        non_organizer_rb = ttk.Radiobutton(
            mode_frame,
            text="管理者権限なし（fileOrganizer）",
            variable=self._permission_mode_var,
            value="non_organizer",
            command=self._on_permission_mode_changed
        )
        non_organizer_rb.pack(side=tk.LEFT, padx=5)

    def _on_permission_mode_changed(self) -> None:
        """権限モード変更時の処理"""
        new_mode = self._permission_mode_var.get() == "non_organizer"

        # モードが変わらない場合は何もしない
        if new_mode == self._is_non_organizer_mode:
            return

        # リストにアイテムがある場合は確認
        if self._transfer_items:
            if not messagebox.askyesno(
                "確認",
                "権限モードを変更するとリストがクリアされます。変更しますか？"
            ):
                # ラジオボタンを元に戻す
                self._permission_mode_var.set(
                    "non_organizer" if self._is_non_organizer_mode else "organizer"
                )
                return
            # リストをクリア
            self._transfer_items.clear()
            self.preview_panel.clear()

        self._is_non_organizer_mode = new_mode

        # 各コンポーネントにモード切替を通知
        self.single_input_tab.set_non_organizer_mode(new_mode)
        self.bulk_input_tab.set_non_organizer_mode(new_mode)
        self.preview_panel.set_non_organizer_mode(new_mode)

        mode_text = "管理者権限なし" if new_mode else "管理者権限あり"
        self.logger.info(f"権限モードを「{mode_text}」に変更しました")
        self._update_status()

    def _create_input_area(self, parent: ttk.Frame) -> None:
        """入力エリアを作成"""
        # タブコントロール
        self.notebook = ttk.Notebook(parent)
        self.notebook.pack(fill=tk.X, pady=(0, 0))

        # 単体入力タブ
        single_frame = ttk.Frame(self.notebook)
        self.notebook.add(single_frame, text="単体入力")

        self.single_input_tab = SingleInputTab(
            single_frame,
            self._on_add_item
        )

        # ログ保存先の初期値を設定から読み込み
        last_log_dir = self.config_manager.get('settings.last_log_dir')
        if last_log_dir:
            self.single_input_tab.set_log_dir(last_log_dir)

        # 一括入力タブ
        bulk_frame = ttk.Frame(self.notebook)
        self.notebook.add(bulk_frame, text="一括入力(CSV)")

        self.bulk_input_tab = BulkInputTab(
            bulk_frame,
            self._on_load_items
        )

    def _create_preview_area(self, parent: ttk.Frame) -> None:
        """プレビューエリアを作成"""
        self.preview_panel = PreviewPanel(
            parent,
            self._on_delete_items
        )

    def _create_bottom_area(self, parent: ttk.Frame) -> None:
        """下部エリアを作成"""
        bottom_frame = ttk.Frame(parent)
        bottom_frame.pack(fill=tk.X)

        # ボタンフレーム（先にBOTTOMでpackして確実に表示）
        button_frame = ttk.Frame(bottom_frame)
        button_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=5)

        self._execute_btn = ttk.Button(
            button_frame,
            text="実行する",
            command=self._execute_transfers,
            width=15
        )
        self._execute_btn.pack(side=tk.LEFT, padx=5)

        self._clear_btn = ttk.Button(
            button_frame,
            text="選択をクリア",
            command=self._clear_transfer_items,
            width=15
        )
        self._clear_btn.pack(side=tk.LEFT, padx=5)

        self._save_log_btn = ttk.Button(
            button_frame,
            text="ログを保存",
            command=self._save_log,
            width=15
        )
        self._save_log_btn.pack(side=tk.LEFT, padx=5)

        # ログパネル（前回の保存先を設定から読み込み）
        last_log_dir = self.config_manager.get('settings.last_log_dir')
        self.log_panel = LogPanel(bottom_frame, initial_dir=last_log_dir)

    def _create_status_bar(self) -> None:
        """ステータスバーを作成"""
        self._status_var = tk.StringVar(value="準備完了")
        status_bar = ttk.Label(
            self.root,
            textvariable=self._status_var,
            relief=tk.SUNKEN,
            anchor=tk.W,
            padding=(5, 2)
        )
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def _check_gam(self) -> None:
        """GAMのインストール確認"""
        installed, message = self.executor.check_gam_installed()
        if installed:
            self.logger.info(f"GAM確認済み: {message}")
        else:
            self.logger.warning(f"GAM警告: {message}")
            messagebox.showwarning(
                "警告",
                f"GAMが正しく設定されていない可能性があります:\n{message}"
            )

    def _on_add_item(self, item: TransferItem) -> bool:
        """
        アイテム追加時のコールバック

        Args:
            item: 追加するアイテム

        Returns:
            bool: 追加成功時True
        """
        # 重複チェック
        for existing in self._transfer_items:
            if (existing.source_folder_id == item.source_folder_id and
                existing.destination_folder_id == item.destination_folder_id):
                messagebox.showwarning("警告", "同じ移行元・移行先の組み合わせが既に存在します")
                return False

        # 追加
        self._transfer_items.append(item)
        self.preview_panel.add_item(item)

        # 最近使用したユーザーに追加
        self.config_manager.add_recent_user(item.target_user)
        self.config_manager.save()
        self.single_input_tab.update_recent_users(
            self.config_manager.get_recent_users()
        )

        self.logger.info(f"アイテム追加: {item.target_user}")
        self._update_status()

        return True

    def _on_load_items(self, items: List[TransferItem]) -> None:
        """
        アイテム読み込み時のコールバック

        Args:
            items: 読み込んだアイテムリスト
        """
        # 既存のアイテムをクリア
        self._transfer_items.clear()

        # 追加
        self._transfer_items.extend(items)
        self.preview_panel.update_items(items)

        # 最近使用したユーザーに追加
        for item in items:
            self.config_manager.add_recent_user(item.target_user)
        self.config_manager.save()
        self.single_input_tab.update_recent_users(
            self.config_manager.get_recent_users()
        )

        self.logger.info(f"CSVファイル読み込み: {len(items)}件")
        self._update_status()

    def _on_delete_items(self, indices: List[int]) -> None:
        """
        アイテム削除時のコールバック

        Args:
            indices: 削除するインデックスのリスト
        """
        if not indices:
            return

        if not messagebox.askyesno("確認", f"{len(indices)}件を削除しますか？"):
            return

        # 降順でソートして削除
        for idx in sorted(indices, reverse=True):
            if 0 <= idx < len(self._transfer_items):
                self._transfer_items.pop(idx)

        self.preview_panel.remove_items(indices)
        self.logger.info(f"アイテム削除: {len(indices)}件")
        self._update_status()

    def _clear_transfer_items(self) -> None:
        """移行アイテムをクリア"""
        if not self._transfer_items:
            return

        if not messagebox.askyesno("確認", "リストをクリアしますか？"):
            return

        self._transfer_items.clear()
        self.preview_panel.clear()
        self.logger.info("リストをクリアしました")
        self._update_status()

    def _execute_transfers(self) -> None:
        """移行を実行"""
        # 選択されたアイテムを取得
        selected_items = self.preview_panel.get_selected_items()

        if not selected_items:
            messagebox.showwarning("警告", "実行するアイテムを選択してください")
            return

        # 確認ダイアログ
        confirm = ConfirmDialog(
            self.root, selected_items,
            non_organizer_mode=self._is_non_organizer_mode
        )
        if not confirm.show():
            return

        # 実行開始
        self._is_executing = True
        self._set_ui_state(False)

        # 進捗ダイアログを表示
        self._progress_dialog = ProgressDialog(
            self.root, len(selected_items),
            multi_phase=self._is_non_organizer_mode
        )

        # 別スレッドで実行
        thread = threading.Thread(
            target=self._execute_in_thread,
            args=(selected_items,)
        )
        thread.daemon = True
        thread.start()

        # 進捗の監視
        self._monitor_execution(thread)

    def _execute_in_thread(self, items: List[TransferItem]) -> None:
        """
        別スレッドで実行

        Args:
            items: 実行するアイテムリスト
        """
        start_time = time.time()

        def progress_callback(current: int, total: int, result: ExecutionResult) -> None:
            # UIスレッドで更新
            self.root.after(0, lambda: self._on_execution_progress(current, total, result))

            # キャンセル確認
            if self._progress_dialog and self._progress_dialog.is_cancelled():
                self.executor.cancel()

        def phase_callback(
            item_idx: int, phase_name: str, current: int, phase_total: int
        ) -> None:
            # UIスレッドでフェーズ進捗を更新
            self.root.after(
                0,
                lambda: self._on_phase_progress(item_idx, phase_name, current, phase_total)
            )

            # キャンセル確認
            if self._progress_dialog and self._progress_dialog.is_cancelled():
                self.executor.cancel()

        # 実行
        results = self.executor.execute_all(items, progress_callback, phase_callback)

        # 結果処理
        execution_time = time.time() - start_time
        self.root.after(0, lambda: self._on_execution_complete(results, execution_time))

    def _monitor_execution(self, thread: threading.Thread) -> None:
        """実行を監視"""
        if thread.is_alive():
            self.root.after(100, lambda: self._monitor_execution(thread))
        else:
            # 完了処理は_on_execution_completeで行う
            pass

    def _on_execution_progress(
        self,
        current: int,
        total: int,
        result: ExecutionResult
    ) -> None:
        """
        実行進捗のコールバック

        Args:
            current: 現在の処理番号
            total: 総処理件数
            result: 実行結果
        """
        if self._progress_dialog:
            self._progress_dialog.update(current, result.item.target_user)

        # プレビューのステータス更新
        # アイテムのインデックスを探す
        for idx, item in enumerate(self._transfer_items):
            if item is result.item:
                self.preview_panel.update_item_status(idx, result.item.status)
                break

    def _on_phase_progress(
        self,
        item_idx: int,
        phase_name: str,
        current: int,
        phase_total: int
    ) -> None:
        """
        フェーズ進捗のコールバック（非管理者モード用）

        Args:
            item_idx: アイテムのインデックス
            phase_name: フェーズ名
            current: 現在の進捗
            phase_total: フェーズ合計
        """
        if self._progress_dialog:
            self._progress_dialog.update_phase(phase_name, current, phase_total)

        # プレビューパネルのステータスをフェーズ名で更新
        if item_idx < len(self._transfer_items):
            if phase_total > 1:
                status_text = f"{phase_name} ({current}/{phase_total})"
            else:
                status_text = phase_name
            self.preview_panel.update_item_status_text(item_idx, status_text)

    def _on_execution_complete(
        self,
        results: List[ExecutionResult],
        execution_time: float
    ) -> None:
        """
        実行完了時のコールバック

        Args:
            results: 全実行結果のリスト
            execution_time: 実行時間
        """
        # 進捗ダイアログを閉じる
        if self._progress_dialog:
            self._progress_dialog.close()
            self._progress_dialog = None

        # UIを有効化
        self._is_executing = False
        self._set_ui_state(True)

        # 結果の集計
        success_count = sum(1 for r in results if r.success)
        failed_count = len(results) - success_count

        # ログにサマリーを出力
        self.logger.write_summary(
            len(results),
            success_count,
            failed_count,
            execution_time
        )

        # 結果ダイアログを表示
        result_dialog = ResultDialog(self.root, results)
        result_dialog.show()

        self._update_status()

    def _set_ui_state(self, enabled: bool) -> None:
        """
        UIの有効/無効を切り替え

        Args:
            enabled: 有効にする場合True
        """
        state = tk.NORMAL if enabled else tk.DISABLED
        self._execute_btn.config(state=state)
        self._clear_btn.config(state=state)

    def _save_log(self) -> None:
        """ログを保存"""
        # 単体入力タブで指定されたログ保存先を使用
        log_dir = self.single_input_tab.get_log_dir()
        if log_dir:
            self.log_panel.set_initial_dir(log_dir)

        success, saved_path = self.log_panel.save_to_file()
        if success:
            messagebox.showinfo("成功", f"ログを保存しました:\n{saved_path}")
            # 保存先を設定に記憶
            saved_dir = self.log_panel.get_last_save_dir()
            self.config_manager.set('settings.last_log_dir', saved_dir)
            self.config_manager.save()
            # 単体入力タブにも反映
            self.single_input_tab.set_log_dir(saved_dir)
        # キャンセルの場合は何もしない

    def _on_log_message(self, message: str, level: str) -> None:
        """
        ログメッセージ受信時のコールバック

        Args:
            message: ログメッセージ
            level: ログレベル
        """
        self.log_panel.append_log(message, level)

    def _update_status(self) -> None:
        """ステータスバーを更新"""
        count = len(self._transfer_items)
        selected = len(self.preview_panel.get_selected_items())
        self._status_var.set(f"準備完了 - 登録: {count}件, 選択: {selected}件")

    def _on_closing(self) -> None:
        """ウィンドウを閉じる時の処理"""
        if self._is_executing:
            if not messagebox.askyesno("確認", "実行中です。終了しますか？"):
                return
            self.executor.cancel()

        # 設定を保存
        self.config_manager.save()

        self.logger.info("アプリケーション終了")
        self.root.destroy()

    def run(self) -> None:
        """アプリケーションのメインループを開始"""
        self.root.mainloop()

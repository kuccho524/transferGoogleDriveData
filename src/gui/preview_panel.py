# -*- coding: utf-8 -*-
"""
プレビューパネルモジュール

実行予定一覧を表示するパネルを提供
"""

import tkinter as tk
from tkinter import ttk
from typing import List, Dict, Callable, Optional

from ..core.transfer_item import TransferItem, TransferStatus


class PreviewPanel:
    """プレビューパネルクラス"""

    # ステータスごとの色設定
    STATUS_COLORS = {
        TransferStatus.PENDING: '#000000',       # 黒
        TransferStatus.RUNNING: '#0000FF',       # 青
        TransferStatus.SUCCESS: '#008000',       # 緑
        TransferStatus.FAILED: '#FF0000',        # 赤
        TransferStatus.SKIPPED: '#808080',       # グレー
        TransferStatus.LISTING: '#0066CC',       # 青（濃い）
        TransferStatus.TRANSFERRING: '#8B00FF',  # 紫
        TransferStatus.PARTIAL: '#FF8C00',       # オレンジ
    }

    def __init__(
        self,
        parent: ttk.Frame,
        on_delete_callback: Optional[Callable[[List[int]], None]] = None
    ) -> None:
        """
        プレビューパネルの初期化

        Args:
            parent: 親フレーム
            on_delete_callback: 削除時のコールバック
        """
        self.parent = parent
        self.on_delete_callback = on_delete_callback
        self._items: List[TransferItem] = []
        self._checkboxes: Dict[str, tk.BooleanVar] = {}
        self._non_organizer_mode = False

        self._create_widgets()

    def _create_widgets(self) -> None:
        """ウィジェットを作成"""
        # メインフレーム
        self.frame = ttk.LabelFrame(self.parent, text="実行予定一覧", padding=5)
        self.frame.pack(fill=tk.X, padx=5, pady=(0, 2))

        # ツールバー
        toolbar = ttk.Frame(self.frame)
        toolbar.pack(fill=tk.X, pady=(0, 5))

        # 全選択チェックボックス
        self._select_all_var = tk.BooleanVar(value=True)
        self._select_all_check = ttk.Checkbutton(
            toolbar,
            text="全選択",
            variable=self._select_all_var,
            command=self._on_select_all_changed
        )
        self._select_all_check.pack(side=tk.LEFT)

        # 件数表示ラベル
        self._count_label = ttk.Label(toolbar, text="0件")
        self._count_label.pack(side=tk.LEFT, padx=(20, 0))

        # 削除ボタン
        self._delete_btn = ttk.Button(
            toolbar,
            text="選択を削除",
            command=self._on_delete_selected,
            width=12
        )
        self._delete_btn.pack(side=tk.RIGHT)

        # Treeviewとスクロールバー
        self._tree_frame = ttk.Frame(self.frame)
        self._tree_frame.pack(fill=tk.BOTH, expand=True)

        # 縦スクロールバー
        self._v_scrollbar = ttk.Scrollbar(self._tree_frame, orient=tk.VERTICAL)
        self._v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 横スクロールバー
        self._h_scrollbar = ttk.Scrollbar(self._tree_frame, orient=tk.HORIZONTAL)
        self._h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)

        # Treeview作成
        self._setup_tree_columns()

        self._v_scrollbar.config(command=self.tree.yview)
        self._h_scrollbar.config(command=self.tree.xview)

        # クリックイベント
        self.tree.bind('<Button-1>', self._on_tree_click)

        # タグの設定（ステータスごとの色）
        for status, color in self.STATUS_COLORS.items():
            self.tree.tag_configure(status.name, foreground=color)

    def _setup_tree_columns(self) -> None:
        """モードに応じたTreeviewカラム設定"""
        if self._non_organizer_mode:
            columns = ('selected', 'user', 'admin', 'source', 'dest', 'status')
        else:
            columns = ('selected', 'user', 'source', 'dest', 'status')

        self.tree = ttk.Treeview(
            self._tree_frame,
            columns=columns,
            show='headings',
            selectmode='extended',
            height=5,
            yscrollcommand=self._v_scrollbar.set,
            xscrollcommand=self._h_scrollbar.set
        )

        # カラム設定
        self.tree.heading('selected', text='選択')
        self.tree.heading('user', text='対象ユーザー')
        if self._non_organizer_mode:
            self.tree.heading('admin', text='管理者')
        self.tree.heading('source', text='移行元ID')
        self.tree.heading('dest', text='移行先ID')
        self.tree.heading('status', text='状態')

        self.tree.column('selected', width=50, anchor=tk.CENTER, stretch=False)
        self.tree.column('user', width=180, anchor=tk.W)
        if self._non_organizer_mode:
            self.tree.column('admin', width=180, anchor=tk.W)
        self.tree.column('source', width=150, anchor=tk.W)
        self.tree.column('dest', width=150, anchor=tk.W)
        self.tree.column('status', width=80, anchor=tk.CENTER, stretch=False)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # タグの設定（ステータスごとの色）
        for status, color in self.STATUS_COLORS.items():
            self.tree.tag_configure(status.name, foreground=color)

    def _make_values(self, item: TransferItem, selected: str = '☑') -> tuple:
        """
        モードに応じた値タプルを生成

        Args:
            item: 移行アイテム
            selected: 選択マーク

        Returns:
            tuple: Treeview表示用の値タプル
        """
        if self._non_organizer_mode:
            return (
                selected,
                item.target_user,
                item.admin_user or '',
                self._truncate_id(item.source_folder_id),
                self._truncate_id(item.destination_folder_id),
                item.status.value
            )
        else:
            return (
                selected,
                item.target_user,
                self._truncate_id(item.source_folder_id),
                self._truncate_id(item.destination_folder_id),
                item.status.value
            )

    def set_non_organizer_mode(self, enabled: bool) -> None:
        """
        非管理者モードの切替

        Args:
            enabled: 非管理者モードを有効にする場合True
        """
        if self._non_organizer_mode == enabled:
            return

        self._non_organizer_mode = enabled

        # 既存のTreeviewを削除して再構築
        self.tree.destroy()
        self._setup_tree_columns()

        self._v_scrollbar.config(command=self.tree.yview)
        self._h_scrollbar.config(command=self.tree.xview)

        # クリックイベント再バインド
        self.tree.bind('<Button-1>', self._on_tree_click)

        # アイテムを再表示
        for item in self._items:
            values = self._make_values(item)
            self.tree.insert('', tk.END, values=values, tags=(item.status.name,))

    def _on_tree_click(self, event) -> None:
        """Treeviewクリック時の処理"""
        region = self.tree.identify_region(event.x, event.y)
        if region == 'cell':
            column = self.tree.identify_column(event.x)
            if column == '#1':  # 選択カラム
                item_id = self.tree.identify_row(event.y)
                if item_id:
                    self._toggle_item_selection(item_id)

    def _toggle_item_selection(self, item_id: str) -> None:
        """アイテムの選択状態を切り替え"""
        values = list(self.tree.item(item_id, 'values'))
        current = values[0]
        new_value = '□' if current == '☑' else '☑'
        values[0] = new_value
        self.tree.item(item_id, values=values)
        self._update_select_all_state()

    def _on_select_all_changed(self) -> None:
        """全選択チェックボックス変更時の処理"""
        selected = self._select_all_var.get()
        mark = '☑' if selected else '□'

        for item_id in self.tree.get_children():
            values = list(self.tree.item(item_id, 'values'))
            values[0] = mark
            self.tree.item(item_id, values=values)

    def _update_select_all_state(self) -> None:
        """全選択チェックボックスの状態を更新"""
        all_selected = True
        for item_id in self.tree.get_children():
            values = self.tree.item(item_id, 'values')
            if values[0] != '☑':
                all_selected = False
                break

        self._select_all_var.set(all_selected)

    def _on_delete_selected(self) -> None:
        """選択アイテムを削除"""
        indices_to_delete = self.get_selected_indices()
        if indices_to_delete and self.on_delete_callback:
            self.on_delete_callback(indices_to_delete)

    def update_items(self, items: List[TransferItem]) -> None:
        """
        表示アイテムを更新

        Args:
            items: 表示する移行アイテムリスト
        """
        self._items = items

        # 既存のアイテムをクリア
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)

        # アイテムを追加
        for item in items:
            values = self._make_values(item)
            self.tree.insert('', tk.END, values=values, tags=(item.status.name,))

        # 件数を更新
        self._count_label.config(text=f"{len(items)}件")
        self._select_all_var.set(True)

    def _truncate_id(self, folder_id: str, max_length: int = 20) -> str:
        """フォルダIDを省略表示"""
        if len(folder_id) > max_length:
            return folder_id[:max_length] + '...'
        return folder_id

    def get_selected_items(self) -> List[TransferItem]:
        """
        選択されたアイテムを取得

        Returns:
            List[TransferItem]: 選択されたアイテムのリスト
        """
        selected = []
        for idx, item_id in enumerate(self.tree.get_children()):
            values = self.tree.item(item_id, 'values')
            if values[0] == '☑' and idx < len(self._items):
                selected.append(self._items[idx])
        return selected

    def get_selected_indices(self) -> List[int]:
        """
        選択されたアイテムのインデックスを取得

        Returns:
            List[int]: 選択されたインデックスのリスト
        """
        indices = []
        for idx, item_id in enumerate(self.tree.get_children()):
            values = self.tree.item(item_id, 'values')
            if values[0] == '☑':
                indices.append(idx)
        return indices

    def select_all(self) -> None:
        """全アイテムを選択"""
        self._select_all_var.set(True)
        self._on_select_all_changed()

    def deselect_all(self) -> None:
        """全アイテムの選択を解除"""
        self._select_all_var.set(False)
        self._on_select_all_changed()

    def update_item_status(self, index: int, status: TransferStatus) -> None:
        """
        指定アイテムのステータスを更新

        Args:
            index: アイテムインデックス
            status: 新しいステータス
        """
        children = self.tree.get_children()
        if 0 <= index < len(children):
            item_id = children[index]
            values = list(self.tree.item(item_id, 'values'))
            # ステータスカラムのインデックスはモードに応じて異なる
            status_col_idx = 5 if self._non_organizer_mode else 4
            values[status_col_idx] = status.value
            self.tree.item(item_id, values=values, tags=(status.name,))

            # 内部データも更新
            if index < len(self._items):
                self._items[index].status = status

    def update_item_status_text(self, index: int, text: str) -> None:
        """
        指定アイテムのステータスをテキストで直接更新（フェーズ名表示用）

        Args:
            index: アイテムインデックス
            text: 表示テキスト
        """
        children = self.tree.get_children()
        if 0 <= index < len(children):
            item_id = children[index]
            values = list(self.tree.item(item_id, 'values'))
            status_col_idx = 5 if self._non_organizer_mode else 4
            values[status_col_idx] = text
            self.tree.item(item_id, values=values)

    def clear(self) -> None:
        """全アイテムをクリア"""
        self._items.clear()
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)
        self._count_label.config(text="0件")

    def add_item(self, item: TransferItem) -> None:
        """
        アイテムを追加

        Args:
            item: 追加するアイテム
        """
        self._items.append(item)
        values = self._make_values(item)
        self.tree.insert('', tk.END, values=values, tags=(item.status.name,))
        self._count_label.config(text=f"{len(self._items)}件")

    def remove_items(self, indices: List[int]) -> None:
        """
        指定インデックスのアイテムを削除

        Args:
            indices: 削除するインデックスのリスト
        """
        # 降順でソートして削除（インデックスがずれないように）
        for idx in sorted(indices, reverse=True):
            children = self.tree.get_children()
            if 0 <= idx < len(children):
                self.tree.delete(children[idx])
                if idx < len(self._items):
                    self._items.pop(idx)

        self._count_label.config(text=f"{len(self._items)}件")

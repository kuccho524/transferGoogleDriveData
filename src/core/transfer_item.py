# -*- coding: utf-8 -*-
"""
移行アイテムデータクラス

移行対象のデータ構造と状態を定義
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List


class TransferStatus(Enum):
    """移行ステータス列挙型"""
    PENDING = "待機"
    RUNNING = "実行中"
    SUCCESS = "成功"
    FAILED = "失敗"
    SKIPPED = "スキップ"
    LISTING = "一覧取得中"
    TRANSFERRING = "譲渡中"
    PARTIAL = "一部失敗"


@dataclass
class TransferItem:
    """
    移行アイテムデータクラス

    Attributes:
        target_user: オーナー権限譲渡先（メールアドレス）
        source_folder_id: 共有ドライブのフォルダID
        destination_folder_id: 移動先ドライブのフォルダID
        status: 移行ステータス
        error_message: エラーメッセージ（失敗時）
    """
    target_user: str
    source_folder_id: str
    destination_folder_id: str
    status: TransferStatus = TransferStatus.PENDING
    error_message: Optional[str] = None
    admin_user: Optional[str] = None

    @property
    def is_non_organizer_mode(self) -> bool:
        """非管理者モードかどうかを判定"""
        return self.admin_user is not None and self.admin_user != ""

    def to_gam_command(self) -> str:
        """
        GAMコマンド文字列を生成

        非管理者モードの場合、管理者ユーザーでコマンドを実行する

        Returns:
            str: 実行するGAMコマンド
        """
        user = self.admin_user if self.is_non_organizer_mode else self.target_user
        return (
            f"gam user {user} update drivefile "
            f"{self.source_folder_id} parentid {self.destination_folder_id}"
        )

    def to_gam_filelist_command(self) -> str:
        """
        ファイル一覧取得用GAMコマンド文字列を生成

        Returns:
            str: ファイル一覧取得コマンド
        """
        user = self.admin_user if self.is_non_organizer_mode else self.target_user
        return (
            f"gam user {user} print filelist "
            f"select {self.destination_folder_id} fields id,name"
        )

    def to_gam_ownership_command(self, file_id: str) -> str:
        """
        オーナー権限譲渡用GAMコマンド文字列を生成

        Args:
            file_id: 対象ファイルのID

        Returns:
            str: オーナー権限譲渡コマンド
        """
        user = self.admin_user if self.is_non_organizer_mode else self.target_user
        return (
            f"gam user {user} add drivefileacl {file_id} "
            f"user {self.target_user} role owner"
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        辞書形式に変換

        Returns:
            dict: アイテム情報の辞書
        """
        data = {
            'target_user': self.target_user,
            'source_folder_id': self.source_folder_id,
            'destination_folder_id': self.destination_folder_id,
            'status': self.status.value,
            'error_message': self.error_message,
        }
        if self.admin_user:
            data['admin_user'] = self.admin_user
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TransferItem':
        """
        辞書からインスタンスを生成

        Args:
            data: アイテム情報の辞書

        Returns:
            TransferItem: 生成されたインスタンス
        """
        # ステータスの変換
        status_value = data.get('status', '待機')
        status = TransferStatus.PENDING
        for s in TransferStatus:
            if s.value == status_value:
                status = s
                break

        return cls(
            target_user=data.get('target_user', ''),
            source_folder_id=data.get('source_folder_id', ''),
            destination_folder_id=data.get('destination_folder_id', ''),
            status=status,
            error_message=data.get('error_message'),
            admin_user=data.get('admin_user'),
        )

    def __str__(self) -> str:
        """文字列表現を返す"""
        return (
            f"TransferItem(user={self.target_user}, "
            f"source={self.source_folder_id[:10]}..., "
            f"dest={self.destination_folder_id[:10]}..., "
            f"status={self.status.value})"
        )


@dataclass
class OwnershipTransferResult:
    """
    オーナー権限譲渡結果データクラス

    Attributes:
        file_id: ファイルID
        file_name: ファイル名
        success: 成功したかどうか
        error: エラーメッセージ（失敗時）
    """
    file_id: str
    file_name: str
    success: bool
    error: str = ""


@dataclass
class ExecutionResult:
    """
    実行結果データクラス

    Attributes:
        item: 実行した移行アイテム
        success: 成功したかどうか
        output: 標準出力
        error: エラー出力
        execution_time: 実行時間（秒）
        phase: 現在のフェーズ名（非管理者モード用）
        ownership_results: オーナー権限譲渡の個別結果（非管理者モード用）
        total_files: 対象ファイル総数（非管理者モード用）
        transferred_files: 譲渡完了ファイル数（非管理者モード用）
    """
    item: TransferItem
    success: bool
    output: str = ""
    error: str = ""
    execution_time: float = 0.0
    phase: str = ""
    ownership_results: List['OwnershipTransferResult'] = field(default_factory=list)
    total_files: int = 0
    transferred_files: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """
        辞書形式に変換

        Returns:
            dict: 結果情報の辞書
        """
        data = {
            'item': self.item.to_dict(),
            'success': self.success,
            'output': self.output,
            'error': self.error,
            'execution_time': self.execution_time,
        }
        if self.phase:
            data['phase'] = self.phase
        if self.ownership_results:
            data['ownership_results'] = [
                {'file_id': r.file_id, 'file_name': r.file_name,
                 'success': r.success, 'error': r.error}
                for r in self.ownership_results
            ]
            data['total_files'] = self.total_files
            data['transferred_files'] = self.transferred_files
        return data

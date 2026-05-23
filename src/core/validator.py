# -*- coding: utf-8 -*-
"""
入力検証モジュール

メールアドレスやフォルダIDの形式検証を提供
"""

import re
from typing import Tuple, List, TYPE_CHECKING

if TYPE_CHECKING:
    from .transfer_item import TransferItem


class Validator:
    """入力検証クラス"""

    # メールアドレスの正規表現パターン
    EMAIL_PATTERN = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

    # フォルダIDの正規表現パターン（英数字とハイフン、アンダースコア）
    FOLDER_ID_PATTERN = r'^[a-zA-Z0-9_-]+$'

    @classmethod
    def validate_email(cls, email: str) -> Tuple[bool, str]:
        """
        メールアドレスの検証

        Args:
            email: 検証するメールアドレス

        Returns:
            Tuple[bool, str]: (検証結果, エラーメッセージ)
        """
        if not email:
            return False, "メールアドレスが入力されていません"

        # 前後の空白を除去して検証
        email = email.strip()

        if not re.match(cls.EMAIL_PATTERN, email):
            return False, "メールアドレスの形式が不正です"

        return True, ""

    @classmethod
    def validate_folder_id(cls, folder_id: str, field_name: str) -> Tuple[bool, str]:
        """
        フォルダIDの検証

        Args:
            folder_id: 検証するフォルダID
            field_name: フィールド名（エラーメッセージ用）

        Returns:
            Tuple[bool, str]: (検証結果, エラーメッセージ)
        """
        if not folder_id:
            return False, f"{field_name}が入力されていません"

        # 前後の空白を除去して検証
        folder_id = folder_id.strip()

        if not folder_id:
            return False, f"{field_name}が入力されていません"

        if not re.match(cls.FOLDER_ID_PATTERN, folder_id):
            return False, f"{field_name}の形式が不正です（英数字、ハイフン、アンダースコアのみ使用可能）"

        return True, ""

    @classmethod
    def validate_admin_email(cls, email: str) -> Tuple[bool, str]:
        """
        管理者メールアドレスの検証

        Args:
            email: 検証する管理者メールアドレス

        Returns:
            Tuple[bool, str]: (検証結果, エラーメッセージ)
        """
        if not email:
            return False, "管理者メールアドレスが入力されていません"

        email = email.strip()

        if not re.match(cls.EMAIL_PATTERN, email):
            return False, "管理者メールアドレスの形式が不正です"

        return True, ""

    @classmethod
    def validate_item(cls, item: 'TransferItem') -> Tuple[bool, List[str]]:
        """
        移行アイテムの全項目を検証

        Args:
            item: 検証する移行アイテム

        Returns:
            Tuple[bool, List[str]]: (検証結果, エラーメッセージリスト)
        """
        errors = []

        # メールアドレスの検証
        valid, msg = cls.validate_email(item.target_user)
        if not valid:
            errors.append(msg)

        # 移行元フォルダIDの検証
        valid, msg = cls.validate_folder_id(
            item.source_folder_id,
            "共有ドライブのフォルダID"
        )
        if not valid:
            errors.append(msg)

        # 移行先フォルダIDの検証
        valid, msg = cls.validate_folder_id(
            item.destination_folder_id,
            "移動先ドライブのフォルダID"
        )
        if not valid:
            errors.append(msg)

        # 非管理者モード時の管理者メール検証
        if item.admin_user is not None and item.admin_user != "":
            valid, msg = cls.validate_admin_email(item.admin_user)
            if not valid:
                errors.append(msg)

        return len(errors) == 0, errors

    @classmethod
    def validate_items(cls, items: List['TransferItem']) -> Tuple[bool, List[Tuple[int, List[str]]]]:
        """
        複数の移行アイテムを検証

        Args:
            items: 検証する移行アイテムのリスト

        Returns:
            Tuple[bool, List[Tuple[int, List[str]]]]:
                (全て有効か, [(インデックス, エラーリスト)])
        """
        all_errors = []
        all_valid = True

        for idx, item in enumerate(items):
            valid, errors = cls.validate_item(item)
            if not valid:
                all_valid = False
                all_errors.append((idx, errors))

        return all_valid, all_errors

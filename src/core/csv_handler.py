# -*- coding: utf-8 -*-
"""
CSV処理モジュール

CSVファイルの読み書きと検証を提供
"""

import csv
from typing import List, Tuple, Optional
from pathlib import Path

from .transfer_item import TransferItem
from .validator import Validator


class CsvHandler:
    """CSV処理クラス"""

    # 必須カラム
    REQUIRED_COLUMNS = ['target_user', 'source_folder_id', 'destination_folder_id']

    # 非管理者モード用の必須カラム
    REQUIRED_COLUMNS_NON_ORGANIZER = [
        'admin_user', 'target_user', 'source_folder_id', 'destination_folder_id'
    ]

    # サポートするエンコーディング
    SUPPORTED_ENCODINGS = ['utf-8-sig', 'utf-8', 'cp932', 'shift_jis']

    @classmethod
    def _detect_encoding(cls, file_path: str) -> Optional[str]:
        """
        ファイルのエンコーディングを検出

        Args:
            file_path: ファイルパス

        Returns:
            Optional[str]: 検出されたエンコーディング、検出できない場合はNone
        """
        for encoding in cls.SUPPORTED_ENCODINGS:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    f.read()
                return encoding
            except (UnicodeDecodeError, UnicodeError):
                continue
        return None

    @classmethod
    def validate_format(
        cls, file_path: str, non_organizer_mode: bool = False
    ) -> Tuple[bool, str]:
        """
        CSVファイルのフォーマット検証

        Args:
            file_path: CSVファイルのパス
            non_organizer_mode: 非管理者モードの場合True

        Returns:
            Tuple[bool, str]: (検証結果, エラーメッセージ)
        """
        path = Path(file_path)

        # ファイル存在確認
        if not path.exists():
            return False, "ファイルが見つかりません"

        # 拡張子確認
        if path.suffix.lower() != '.csv':
            return False, "CSVファイルを指定してください"

        # エンコーディング検出
        encoding = cls._detect_encoding(file_path)
        if encoding is None:
            return False, "ファイルのエンコーディングを検出できません"

        # モードに応じた必須カラムを選択
        required_columns = (
            cls.REQUIRED_COLUMNS_NON_ORGANIZER
            if non_organizer_mode
            else cls.REQUIRED_COLUMNS
        )

        try:
            with open(file_path, 'r', encoding=encoding, newline='') as f:
                reader = csv.reader(f)

                # ヘッダー行の読み込み
                try:
                    header = next(reader)
                except StopIteration:
                    return False, "ファイルが空です"

                # ヘッダーの正規化（小文字化、空白除去）
                header = [col.strip().lower() for col in header]

                # 必須カラムの確認
                missing_columns = []
                for required_col in required_columns:
                    if required_col not in header:
                        missing_columns.append(required_col)

                if missing_columns:
                    return False, f"必須列がありません: {', '.join(missing_columns)}"

                # データ行が存在するか確認
                try:
                    next(reader)
                except StopIteration:
                    return False, "データ行がありません"

        except csv.Error as e:
            return False, f"CSVファイルの形式が不正です: {str(e)}"
        except Exception as e:
            return False, f"ファイルの読み込みに失敗しました: {str(e)}"

        return True, ""

    @classmethod
    def read_csv(
        cls, file_path: str, non_organizer_mode: bool = False
    ) -> Tuple[List[TransferItem], List[str]]:
        """
        CSVファイルを読み込み

        Args:
            file_path: CSVファイルのパス
            non_organizer_mode: 非管理者モードの場合True

        Returns:
            Tuple[List[TransferItem], List[str]]: (読み込んだアイテム, エラーリスト)
        """
        items = []
        errors = []

        # フォーマット検証
        valid, error_msg = cls.validate_format(file_path, non_organizer_mode)
        if not valid:
            return [], [error_msg]

        # エンコーディング検出
        encoding = cls._detect_encoding(file_path)

        try:
            with open(file_path, 'r', encoding=encoding, newline='') as f:
                reader = csv.DictReader(f)

                # フィールド名を正規化
                if reader.fieldnames:
                    reader.fieldnames = [
                        field.strip().lower() for field in reader.fieldnames
                    ]

                for row_num, row in enumerate(reader, start=2):  # ヘッダーが1行目なので2から開始
                    try:
                        # 値の取得と空白除去
                        target_user = row.get('target_user', '').strip()
                        source_folder_id = row.get('source_folder_id', '').strip()
                        destination_folder_id = row.get('destination_folder_id', '').strip()
                        admin_user = row.get('admin_user', '').strip() if non_organizer_mode else None

                        # 空行をスキップ
                        if not target_user and not source_folder_id and not destination_folder_id:
                            continue

                        # TransferItemの作成
                        item = TransferItem(
                            target_user=target_user,
                            source_folder_id=source_folder_id,
                            destination_folder_id=destination_folder_id,
                            admin_user=admin_user if admin_user else None
                        )

                        # 検証
                        valid, item_errors = Validator.validate_item(item)
                        if not valid:
                            errors.append(f"{row_num}行目: {', '.join(item_errors)}")
                        else:
                            items.append(item)

                    except Exception as e:
                        errors.append(f"{row_num}行目: データの解析に失敗しました - {str(e)}")

        except Exception as e:
            errors.append(f"ファイルの読み込みに失敗しました: {str(e)}")

        return items, errors

    @classmethod
    def write_csv(cls, file_path: str, items: List[TransferItem]) -> Tuple[bool, str]:
        """
        CSVファイルに書き出し

        admin_userを持つアイテムがあれば自動的に非管理者モード形式で出力

        Args:
            file_path: 出力先パス
            items: 書き出すアイテムリスト

        Returns:
            Tuple[bool, str]: (成功したか, エラーメッセージ)
        """
        try:
            # admin_userを持つアイテムがあるか判定
            has_admin_user = any(
                item.admin_user for item in items
            )
            fieldnames = (
                cls.REQUIRED_COLUMNS_NON_ORGANIZER
                if has_admin_user
                else cls.REQUIRED_COLUMNS
            )

            with open(file_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()

                for item in items:
                    row = {
                        'target_user': item.target_user,
                        'source_folder_id': item.source_folder_id,
                        'destination_folder_id': item.destination_folder_id
                    }
                    if has_admin_user:
                        row['admin_user'] = item.admin_user or ''
                    writer.writerow(row)

            return True, ""

        except Exception as e:
            return False, f"ファイルの書き込みに失敗しました: {str(e)}"

    @classmethod
    def create_template(
        cls, file_path: str, non_organizer_mode: bool = False
    ) -> Tuple[bool, str]:
        """
        CSVテンプレートファイルを作成

        Args:
            file_path: 出力先パス
            non_organizer_mode: 非管理者モードの場合True

        Returns:
            Tuple[bool, str]: (成功したか, エラーメッセージ)
        """
        try:
            columns = (
                cls.REQUIRED_COLUMNS_NON_ORGANIZER
                if non_organizer_mode
                else cls.REQUIRED_COLUMNS
            )

            with open(file_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                # ヘッダー行
                writer.writerow(columns)
                # サンプルデータ行
                if non_organizer_mode:
                    writer.writerow([
                        'admin@example.com',
                        'user@example.com',
                        '1AbCdEfGhIjKlMnOpQrStUvWxYz',
                        '2BcDeFgHiJkLmNoPqRsTuVwXyZa'
                    ])
                else:
                    writer.writerow([
                        'user@example.com',
                        '1AbCdEfGhIjKlMnOpQrStUvWxYz',
                        '2BcDeFgHiJkLmNoPqRsTuVwXyZa'
                    ])

            return True, ""

        except Exception as e:
            return False, f"テンプレートの作成に失敗しました: {str(e)}"

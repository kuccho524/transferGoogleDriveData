# -*- coding: utf-8 -*-
"""
ログ管理モジュール

アプリケーションログの出力と管理を提供
"""

import logging
from datetime import datetime
from typing import Callable, Optional
from pathlib import Path


class AppLogger:
    """アプリケーションログ管理クラス"""

    LOG_FORMAT = "[{timestamp}] [{level}] {message}"
    FILE_NAME_FORMAT = "transfer_{timestamp}.log"

    # カスタムログレベル
    SUCCESS_LEVEL = 25  # INFOとWARNINGの間

    def __init__(self, log_dir: str) -> None:
        """
        ロガーの初期化

        Args:
            log_dir: ログ出力ディレクトリ
        """
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)

        self._gui_callback: Optional[Callable[[str, str], None]] = None
        self._current_log_file: Optional[Path] = None
        self._file_handler: Optional[logging.FileHandler] = None
        self._log_messages: list = []

        self._setup_logger()

    def _setup_logger(self) -> None:
        """ロガーの設定"""
        # カスタムログレベルの追加
        logging.addLevelName(self.SUCCESS_LEVEL, 'SUCCESS')

        # ロガーの作成
        self.logger = logging.getLogger('TransferDriveTool')
        self.logger.setLevel(logging.DEBUG)

        # 既存のハンドラをクリア
        self.logger.handlers.clear()

        # 新しいセッションを開始
        self.start_new_session()

    def set_gui_callback(self, callback: Callable[[str, str], None]) -> None:
        """
        GUI表示用のコールバックを設定

        Args:
            callback: コールバック関数(メッセージ, レベル)
        """
        self._gui_callback = callback

    def _log(self, level: int, level_name: str, message: str) -> None:
        """
        ログを出力

        Args:
            level: ログレベル
            level_name: ログレベル名
            message: メッセージ
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        formatted_message = self.LOG_FORMAT.format(
            timestamp=timestamp,
            level=level_name,
            message=message
        )

        # ログメッセージを保存
        self._log_messages.append(formatted_message)

        # ファイルに出力
        self.logger.log(level, message)

        # GUIコールバック呼び出し
        if self._gui_callback:
            self._gui_callback(formatted_message, level_name)

    def info(self, message: str) -> None:
        """
        INFOレベルのログを出力

        Args:
            message: ログメッセージ
        """
        self._log(logging.INFO, 'INFO', message)

    def error(self, message: str) -> None:
        """
        ERRORレベルのログを出力

        Args:
            message: ログメッセージ
        """
        self._log(logging.ERROR, 'ERROR', message)

    def success(self, message: str) -> None:
        """
        SUCCESSレベルのログを出力

        Args:
            message: ログメッセージ
        """
        self._log(self.SUCCESS_LEVEL, 'SUCCESS', message)

    def warning(self, message: str) -> None:
        """
        WARNINGレベルのログを出力

        Args:
            message: ログメッセージ
        """
        self._log(logging.WARNING, 'WARNING', message)

    def debug(self, message: str) -> None:
        """
        DEBUGレベルのログを出力

        Args:
            message: ログメッセージ
        """
        self._log(logging.DEBUG, 'DEBUG', message)

    def get_log_file_path(self) -> str:
        """
        現在のログファイルパスを取得

        Returns:
            str: ログファイルの絶対パス
        """
        if self._current_log_file:
            return str(self._current_log_file.absolute())
        return ""

    def start_new_session(self) -> None:
        """新しいログセッションを開始"""
        # 既存のファイルハンドラを削除
        if self._file_handler:
            self.logger.removeHandler(self._file_handler)
            self._file_handler.close()

        # 新しいログファイルを作成
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._current_log_file = self.log_dir / self.FILE_NAME_FORMAT.format(
            timestamp=timestamp
        )

        # ファイルハンドラの作成
        self._file_handler = logging.FileHandler(
            self._current_log_file,
            encoding='utf-8'
        )
        self._file_handler.setLevel(logging.DEBUG)

        # フォーマッタの設定
        formatter = logging.Formatter(
            '[%(asctime)s] [%(levelname)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        self._file_handler.setFormatter(formatter)

        self.logger.addHandler(self._file_handler)

        # ログメッセージをクリア
        self._log_messages.clear()

        # ヘッダーを出力
        self._write_header()

    def _write_header(self) -> None:
        """ログファイルにヘッダーを出力"""
        header = [
            "=" * 80,
            "Google ドライブデータ移行ツール 実行ログ",
            f"実行日時: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 80,
            ""
        ]

        for line in header:
            self.logger.info(line)

    def write_summary(
        self,
        total: int,
        success: int,
        failed: int,
        execution_time: float
    ) -> None:
        """
        実行サマリーを出力

        Args:
            total: 総件数
            success: 成功件数
            failed: 失敗件数
            execution_time: 実行時間（秒）
        """
        summary = [
            "",
            "=" * 80,
            "実行結果サマリー",
            "=" * 80,
            f"総件数:   {total}件",
            f"成功:     {success}件",
            f"失敗:     {failed}件",
            f"実行時間: {execution_time:.1f}秒",
            "=" * 80,
        ]

        for line in summary:
            self.logger.info(line)

        # GUIにも通知
        if self._gui_callback:
            summary_text = f"実行完了 - 成功: {success}件, 失敗: {failed}件, 実行時間: {execution_time:.1f}秒"
            self._gui_callback(summary_text, 'INFO')

    def get_all_messages(self) -> list:
        """
        全ログメッセージを取得

        Returns:
            list: ログメッセージのリスト
        """
        return self._log_messages.copy()

    def save_log_to_file(self, file_path: str) -> bool:
        """
        ログを指定ファイルに保存

        Args:
            file_path: 保存先パス

        Returns:
            bool: 保存成功時True
        """
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                for message in self._log_messages:
                    f.write(message + '\n')
            return True
        except IOError:
            return False

# -*- coding: utf-8 -*-
"""
GAMコマンド実行モジュール

GAMコマンドの実行と結果取得を提供
"""

import subprocess
import time
from typing import List, Callable, Optional, Tuple, TYPE_CHECKING

from .transfer_item import (
    TransferItem, TransferStatus, ExecutionResult, OwnershipTransferResult
)
import csv
import io

if TYPE_CHECKING:
    from ..utils.logger import AppLogger


class GamExecutor:
    """GAMコマンド実行クラス"""

    DEFAULT_TIMEOUT = 60  # 秒

    def __init__(self, logger: 'AppLogger', timeout: int = DEFAULT_TIMEOUT) -> None:
        """
        GAM実行クラスの初期化

        Args:
            logger: ロガーインスタンス
            timeout: コマンドタイムアウト（秒）
        """
        self.logger = logger
        self.timeout = timeout
        self._is_cancelled = False
        self._current_process: Optional[subprocess.Popen] = None

    def _execute_command(
        self, command: str, timeout: Optional[int] = None
    ) -> Tuple[bool, str, str]:
        """
        コマンドを実行する共通ヘルパー

        Args:
            command: 実行するコマンド文字列
            timeout: タイムアウト（秒）。Noneの場合はデフォルト値を使用

        Returns:
            Tuple[bool, str, str]: (成功したか, 標準出力, エラー出力)
        """
        actual_timeout = timeout if timeout is not None else self.timeout

        self._current_process = subprocess.Popen(
            command,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding='utf-8',
            errors='replace'
        )

        try:
            stdout, stderr = self._current_process.communicate(timeout=actual_timeout)
            return_code = self._current_process.returncode
        except subprocess.TimeoutExpired:
            self._current_process.kill()
            self._current_process.communicate()
            return False, "", "コマンドがタイムアウトしました"
        finally:
            self._current_process = None

        if return_code == 0:
            return True, stdout, stderr
        else:
            return False, stdout, stderr or "不明なエラー"

    def _parse_filelist_csv(self, csv_output: str) -> List[Tuple[str, str]]:
        """
        GAM出力のCSVからファイルIDとファイル名を抽出

        Args:
            csv_output: GAMコマンドのCSV出力

        Returns:
            List[Tuple[str, str]]: (ファイルID, ファイル名)のリスト
        """
        files = []
        reader = csv.DictReader(io.StringIO(csv_output))
        # フィールド名を正規化
        if reader.fieldnames:
            self.logger.debug(f"CSVヘッダー: {reader.fieldnames}")
            reader.fieldnames = [
                f.strip().lower() for f in reader.fieldnames
            ]
        else:
            self.logger.warning("CSVヘッダーが検出されませんでした")

        for row in reader:
            file_id = row.get('id', '').strip()
            file_name = row.get('name', row.get('title', '')).strip()
            if file_id:
                files.append((file_id, file_name))
        return files

    def execute(self, item: TransferItem) -> ExecutionResult:
        """
        単一アイテムのGAMコマンドを実行

        Args:
            item: 実行する移行アイテム

        Returns:
            ExecutionResult: 実行結果
        """
        start_time = time.time()
        command = item.to_gam_command()

        self.logger.info(f"コマンド実行: {command}")

        try:
            # ステータスを実行中に更新
            item.status = TransferStatus.RUNNING

            # コマンドを実行
            success, stdout, stderr = self._execute_command(command)
            execution_time = time.time() - start_time

            # キャンセルされた場合
            if self._is_cancelled:
                item.status = TransferStatus.SKIPPED
                return ExecutionResult(
                    item=item,
                    success=False,
                    output=stdout,
                    error="キャンセルされました",
                    execution_time=execution_time
                )

            # 結果の判定
            if success:
                item.status = TransferStatus.SUCCESS
                self.logger.success(f"完了: {item.target_user}")
                return ExecutionResult(
                    item=item,
                    success=True,
                    output=stdout,
                    error=stderr,
                    execution_time=execution_time
                )
            else:
                item.status = TransferStatus.FAILED
                item.error_message = stderr or "不明なエラー"
                self.logger.error(f"失敗: {item.target_user} - {stderr}")
                return ExecutionResult(
                    item=item,
                    success=False,
                    output=stdout,
                    error=stderr,
                    execution_time=execution_time
                )

        except Exception as e:
            execution_time = time.time() - start_time
            item.status = TransferStatus.FAILED
            item.error_message = str(e)
            self.logger.error(f"エラー: {item.target_user} - {str(e)}")

            return ExecutionResult(
                item=item,
                success=False,
                output="",
                error=str(e),
                execution_time=execution_time
            )

    def execute_non_organizer(
        self,
        item: TransferItem,
        phase_callback: Optional[Callable[[str, int, int], None]] = None
    ) -> ExecutionResult:
        """
        非管理者モードで移行を実行（4フェーズ）

        Phase 1: データ移行
        Phase 2: ファイル一覧取得
        Phase 3: CSV解析
        Phase 4: 各ファイルのオーナー権限譲渡

        Args:
            item: 実行する移行アイテム
            phase_callback: フェーズ進捗コールバック(フェーズ名, 現在, 合計)

        Returns:
            ExecutionResult: 実行結果
        """
        start_time = time.time()
        ownership_results = []

        # === Phase 1: データ移行 ===
        item.status = TransferStatus.RUNNING
        if phase_callback:
            phase_callback("データ移行", 0, 1)

        command = item.to_gam_command()
        self.logger.info(f"Phase 1 - データ移行: {command}")

        success, stdout, stderr = self._execute_command(command)

        if not success:
            item.status = TransferStatus.FAILED
            item.error_message = stderr
            self.logger.error(f"Phase 1 失敗: {item.target_user} - {stderr}")
            return ExecutionResult(
                item=item,
                success=False,
                output=stdout,
                error=stderr,
                execution_time=time.time() - start_time,
                phase="データ移行"
            )

        if self._is_cancelled:
            item.status = TransferStatus.SKIPPED
            return ExecutionResult(
                item=item, success=False, error="キャンセルされました",
                execution_time=time.time() - start_time
            )

        if phase_callback:
            phase_callback("データ移行", 1, 1)
        self.logger.success(f"Phase 1 完了: データ移行成功")

        # === Phase 2: ファイル一覧取得 ===
        item.status = TransferStatus.LISTING
        if phase_callback:
            phase_callback("ファイル一覧取得", 0, 1)

        filelist_command = item.to_gam_filelist_command()
        self.logger.info(f"Phase 2 - ファイル一覧取得: {filelist_command}")

        # タイムアウトを3倍に設定
        success, filelist_stdout, filelist_stderr = self._execute_command(
            filelist_command, timeout=self.timeout * 3
        )

        if not success:
            item.status = TransferStatus.FAILED
            item.error_message = f"ファイル一覧取得失敗（データは移行済み。手動でオーナー譲渡が必要です）: {filelist_stderr}"
            self.logger.error(f"Phase 2 失敗: {filelist_stderr}")
            self.logger.warning("データは移行済みです。手動でオーナー権限の譲渡が必要です。")
            return ExecutionResult(
                item=item,
                success=False,
                output=filelist_stdout,
                error=item.error_message,
                execution_time=time.time() - start_time,
                phase="ファイル一覧取得"
            )

        if self._is_cancelled:
            item.status = TransferStatus.SKIPPED
            return ExecutionResult(
                item=item, success=False, error="キャンセルされました",
                execution_time=time.time() - start_time
            )

        if phase_callback:
            phase_callback("ファイル一覧取得", 1, 1)

        # Phase 2 出力のデバッグログ
        output_lines = filelist_stdout.strip().split('\n') if filelist_stdout.strip() else []
        self.logger.debug(f"Phase 2 出力行数: {len(output_lines)}")
        if output_lines:
            self.logger.debug(f"Phase 2 ヘッダー: {output_lines[0]}")
            for line in output_lines[1:6]:
                self.logger.debug(f"Phase 2 データ: {line}")
            if len(output_lines) > 6:
                self.logger.debug(f"  ...他 {len(output_lines) - 6}行")
        else:
            self.logger.warning("Phase 2 出力が空です")

        self.logger.success(f"Phase 2 完了: ファイル一覧取得成功")

        # === Phase 3: CSV解析 ===
        if phase_callback:
            phase_callback("CSV解析", 0, 1)

        try:
            files = self._parse_filelist_csv(filelist_stdout)
        except Exception as e:
            item.status = TransferStatus.FAILED
            item.error_message = f"ファイル一覧の解析に失敗しました: {str(e)}"
            self.logger.error(f"Phase 3 失敗: {str(e)}")
            return ExecutionResult(
                item=item,
                success=False,
                error=item.error_message,
                execution_time=time.time() - start_time,
                phase="CSV解析"
            )

        if phase_callback:
            phase_callback("CSV解析", 1, 1)

        self.logger.info(
            f"Phase 3 完了: {len(files)}件のファイル/フォルダを検出"
        )

        # === Phase 4: オーナー権限譲渡 ===
        item.status = TransferStatus.TRANSFERRING
        total_files = len(files)
        success_count = 0
        fail_count = 0

        for file_idx, (file_id, file_name) in enumerate(files):
            if self._is_cancelled:
                # 残りのファイルは未処理
                for remaining_id, remaining_name in files[file_idx:]:
                    ownership_results.append(OwnershipTransferResult(
                        file_id=remaining_id,
                        file_name=remaining_name,
                        success=False,
                        error="キャンセルされました"
                    ))
                break

            if phase_callback:
                phase_callback("オーナー譲渡", file_idx, total_files)

            ownership_command = item.to_gam_ownership_command(file_id)
            self.logger.info(
                f"Phase 4 ({file_idx + 1}/{total_files}): "
                f"オーナー譲渡 - {file_name or file_id}"
            )

            cmd_success, cmd_stdout, cmd_stderr = self._execute_command(ownership_command)

            if cmd_success:
                success_count += 1
                ownership_results.append(OwnershipTransferResult(
                    file_id=file_id,
                    file_name=file_name,
                    success=True
                ))
            else:
                fail_count += 1
                ownership_results.append(OwnershipTransferResult(
                    file_id=file_id,
                    file_name=file_name,
                    success=False,
                    error=cmd_stderr
                ))
                self.logger.warning(
                    f"オーナー譲渡失敗: {file_name or file_id} - {cmd_stderr}"
                )

        if phase_callback:
            phase_callback("オーナー譲渡", total_files, total_files)

        # 最終ステータス判定
        execution_time = time.time() - start_time

        if self._is_cancelled and success_count > 0:
            item.status = TransferStatus.PARTIAL
            item.error_message = f"キャンセル（{success_count}/{total_files}件譲渡済み）"
        elif fail_count == 0:
            item.status = TransferStatus.SUCCESS
            self.logger.success(
                f"完了: {item.target_user}（{success_count}/{total_files}件譲渡成功）"
            )
        elif success_count == 0:
            item.status = TransferStatus.FAILED
            item.error_message = f"全{total_files}件のオーナー譲渡に失敗しました"
            self.logger.error(f"Phase 4 全失敗: {item.target_user}")
        else:
            item.status = TransferStatus.PARTIAL
            item.error_message = f"{fail_count}/{total_files}件のオーナー譲渡に失敗しました"
            self.logger.warning(
                f"一部失敗: {item.target_user}（成功: {success_count}, 失敗: {fail_count}）"
            )

        return ExecutionResult(
            item=item,
            success=(fail_count == 0 and not self._is_cancelled),
            output=filelist_stdout,
            error=item.error_message or "",
            execution_time=execution_time,
            phase="完了",
            ownership_results=ownership_results,
            total_files=total_files,
            transferred_files=success_count
        )

    def execute_all(
        self,
        items: List[TransferItem],
        progress_callback: Callable[[int, int, ExecutionResult], None],
        phase_callback: Optional[Callable[[int, str, int, int], None]] = None
    ) -> List[ExecutionResult]:
        """
        複数アイテムを順次実行

        Args:
            items: 実行する移行アイテムリスト
            progress_callback: 進捗コールバック(現在番号, 総数, 結果)
            phase_callback: フェーズ進捗コールバック(アイテムインデックス, フェーズ名, 現在, 合計)

        Returns:
            List[ExecutionResult]: 全実行結果
        """
        results = []
        total = len(items)

        self._is_cancelled = False
        self.logger.info(f"実行開始 - 対象件数: {total}件")

        for idx, item in enumerate(items, start=1):
            # キャンセル確認
            if self._is_cancelled:
                # 残りのアイテムをスキップ
                for remaining_item in items[idx-1:]:
                    remaining_item.status = TransferStatus.SKIPPED
                    results.append(ExecutionResult(
                        item=remaining_item,
                        success=False,
                        error="キャンセルされました",
                        execution_time=0.0
                    ))
                break

            self.logger.info(f"処理中 ({idx}/{total}): {item.target_user}")

            # 非管理者モードかどうかで分岐
            if item.is_non_organizer_mode:
                # フェーズコールバックのラッパー
                def item_phase_callback(
                    phase_name: str, current: int, phase_total: int,
                    _idx=idx
                ) -> None:
                    if phase_callback:
                        phase_callback(_idx - 1, phase_name, current, phase_total)

                result = self.execute_non_organizer(item, item_phase_callback)
            else:
                result = self.execute(item)

            results.append(result)

            # コールバック呼び出し
            progress_callback(idx, total, result)

        return results

    def cancel(self) -> None:
        """
        実行をキャンセル
        """
        self._is_cancelled = True

        # 実行中のプロセスを終了
        if self._current_process is not None:
            try:
                self._current_process.terminate()
            except Exception:
                pass

        self.logger.warning("実行がキャンセルされました")

    def check_gam_installed(self) -> Tuple[bool, str]:
        """
        GAMがインストールされているか確認

        Returns:
            Tuple[bool, str]: (インストール済みか, バージョンまたはエラーメッセージ)
        """
        try:
            result = subprocess.run(
                ['gam', 'version'],
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode == 0:
                version = result.stdout.strip().split('\n')[0] if result.stdout else "不明"
                return True, version
            else:
                return False, "GAMコマンドの実行に失敗しました"

        except FileNotFoundError:
            return False, "GAMが見つかりません。インストールしてください。"
        except subprocess.TimeoutExpired:
            return False, "GAMの応答がタイムアウトしました"
        except Exception as e:
            return False, f"GAMの確認中にエラーが発生しました: {str(e)}"

    @property
    def is_cancelled(self) -> bool:
        """キャンセルされたかどうかを返す"""
        return self._is_cancelled

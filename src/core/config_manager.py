# -*- coding: utf-8 -*-
"""
設定管理モジュール

アプリケーション設定の読み書きを提供
"""

import json
from typing import Any, List, Optional
from pathlib import Path
from datetime import datetime


class ConfigManager:
    """設定管理クラス"""

    DEFAULT_CONFIG = {
        "version": "1.0",
        "last_updated": None,
        "settings": {
            "default_target_user": "",
            "log_directory": "./logs",
            "csv_encoding": "utf-8",
            "gam_timeout": 60
        },
        "recent_users": []
    }

    MAX_RECENT_USERS = 10

    def __init__(self, config_path: str) -> None:
        """
        設定管理クラスの初期化

        Args:
            config_path: 設定ファイルのパス
        """
        self.config_path = Path(config_path)
        self.config = self.load()

    def load(self) -> dict:
        """
        設定ファイルを読み込み

        Returns:
            dict: 設定内容
        """
        if not self.config_path.exists():
            # デフォルト設定を返す
            return self._deep_copy(self.DEFAULT_CONFIG)

        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)

            # デフォルト値とマージ
            return self._merge_config(self.DEFAULT_CONFIG, config)

        except (json.JSONDecodeError, IOError):
            return self._deep_copy(self.DEFAULT_CONFIG)

    def save(self) -> bool:
        """
        設定ファイルに保存

        Returns:
            bool: 保存成功時True
        """
        try:
            # 親ディレクトリがなければ作成
            self.config_path.parent.mkdir(parents=True, exist_ok=True)

            # 更新日時を記録
            self.config['last_updated'] = datetime.now().isoformat()

            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)

            return True

        except IOError:
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """
        設定値を取得

        Args:
            key: 設定キー（ドット区切りで階層指定可能）
            default: デフォルト値

        Returns:
            Any: 設定値
        """
        keys = key.split('.')
        value = self.config

        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default

    def set(self, key: str, value: Any) -> None:
        """
        設定値を設定

        Args:
            key: 設定キー（ドット区切りで階層指定可能）
            value: 設定値
        """
        keys = key.split('.')
        config = self.config

        # 階層をたどる（最後のキー以外）
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]

        # 値を設定
        config[keys[-1]] = value

    def add_recent_user(self, email: str) -> None:
        """
        最近使用したユーザーを追加

        Args:
            email: メールアドレス
        """
        if not email:
            return

        recent_users = self.config.get('recent_users', [])

        # 既に存在する場合は削除
        if email in recent_users:
            recent_users.remove(email)

        # 先頭に追加
        recent_users.insert(0, email)

        # 最大数を超えた場合は古いものを削除
        if len(recent_users) > self.MAX_RECENT_USERS:
            recent_users = recent_users[:self.MAX_RECENT_USERS]

        self.config['recent_users'] = recent_users

    def get_recent_users(self) -> List[str]:
        """
        最近使用したユーザーリストを取得

        Returns:
            List[str]: メールアドレスのリスト
        """
        return self.config.get('recent_users', [])

    def _deep_copy(self, obj: Any) -> Any:
        """
        オブジェクトのディープコピーを作成

        Args:
            obj: コピー元オブジェクト

        Returns:
            Any: コピーされたオブジェクト
        """
        if isinstance(obj, dict):
            return {k: self._deep_copy(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._deep_copy(item) for item in obj]
        else:
            return obj

    def _merge_config(self, default: dict, loaded: dict) -> dict:
        """
        デフォルト設定と読み込んだ設定をマージ

        Args:
            default: デフォルト設定
            loaded: 読み込んだ設定

        Returns:
            dict: マージされた設定
        """
        result = self._deep_copy(default)

        for key, value in loaded.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._merge_config(result[key], value)
            else:
                result[key] = value

        return result

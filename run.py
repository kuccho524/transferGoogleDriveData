#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Google ドライブデータ移行ツール 起動スクリプト

このスクリプトを実行してアプリケーションを起動します。
"""

import sys
from pathlib import Path

# srcディレクトリをパスに追加
src_dir = Path(__file__).parent / "src"
sys.path.insert(0, str(src_dir.parent))

from src.main import main

if __name__ == "__main__":
    main()

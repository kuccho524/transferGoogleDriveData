# -*- coding: utf-8 -*-
"""
オーナー譲渡用CSVファイル変換スクリプト

all_files.csv の webViewLink からファイルIDを抽出し、
GAMのオーナー譲渡コマンドで使用できるCSVを生成する
"""

import csv
import re
import sys

# 入力ファイル・出力ファイル
INPUT_FILE = "all_files.csv"
OUTPUT_FILE = "owner_transfer.csv"

# 譲渡先ユーザー
NEW_OWNER = "new_owner@example.com"

# webViewLinkからファイルIDを抽出する正規表現
# /d/{id}/ または /folders/{id} のパターンに対応
ID_PATTERN = re.compile(r'/d/([a-zA-Z0-9_-]+)|/folders/([a-zA-Z0-9_-]+)')


def extract_file_id(url: str) -> str:
    """URLからファイル/フォルダIDを抽出"""
    match = ID_PATTERN.search(url)
    if match:
        return match.group(1) or match.group(2)
    return ""


def main():
    success_count = 0
    error_count = 0
    errors = []

    with open(INPUT_FILE, 'r', encoding='utf-8-sig') as infile, \
         open(OUTPUT_FILE, 'w', encoding='utf-8', newline='') as outfile:

        reader = csv.DictReader(infile)
        writer = csv.writer(outfile)

        # ヘッダー出力
        writer.writerow(['Owner', 'id', 'name', 'newOwner'])

        for row_num, row in enumerate(reader, start=2):
            owner = row.get('Owner', '').strip()
            name = row.get('name', '').strip()
            url = row.get('webViewLink', '').strip()

            file_id = extract_file_id(url)

            if file_id:
                writer.writerow([owner, file_id, name, NEW_OWNER])
                success_count += 1
            else:
                error_count += 1
                errors.append(f"  {row_num}行目: ID抽出失敗 - {name} ({url})")

    # 結果表示
    print(f"変換完了:")
    print(f"  成功: {success_count}件")
    print(f"  失敗: {error_count}件")
    print(f"  出力: {OUTPUT_FILE}")

    if errors:
        print(f"\nID抽出に失敗した行:")
        for e in errors:
            print(e)

    print(f"\n実行コマンド:")
    print(f'  gam csv {OUTPUT_FILE} gam user "~Owner" add drivefileacl "~id" user {NEW_OWNER} role owner')


if __name__ == "__main__":
    main()

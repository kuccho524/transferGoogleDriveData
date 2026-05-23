# Google ドライブデータ移行ツール

Google Workspace 環境における共有ドライブ間のデータ移行を、GUI 操作で効率的に行うための Windows デスクトップアプリケーションです。  
[GAM（Google Apps Manager）](https://github.com/GAM-team/GAM) を内部で呼び出すことで、情シス担当者がコマンドラインを直接操作することなくドライブデータの移行・オーナー権限譲渡を実行できます。

また、フォルダ構造ごとファイルをコピーするための **Google Apps Script（GAS）** も同梱しています。

---

## 機能概要

| 機能 | 説明 |
|------|------|
| 単体入力 | メールアドレス・フォルダIDを手動入力して1件追加 |
| 一括入力 | CSV ファイルから複数件を読み込み |
| 入力検証 | メールアドレス形式・フォルダID形式・重複のチェック |
| プレビュー | 実行前に対象一覧をチェックボックス付きで確認・選択 |
| 実行 | GAM コマンドを別スレッドで非同期実行、進捗をリアルタイム表示 |
| キャンセル | 実行中にいつでも中断可能 |
| ログ | GUI 表示 + ファイル自動保存（`logs/transfer_YYYYMMDD_HHMMSS.log`） |
| 設定保存 | 最近使用したメールアドレス・前回のログ保存先を記憶 |

> **注意**: 実行ログ（`logs/` 以下）にはメールアドレス・フォルダID・ファイル名など個人情報が含まれる場合があります。ログファイルは `.gitignore` で除外済みですが、手動でリポジトリに追加・公開しないよう注意してください。

---

## 移行ワークフロー全体像

本ツール群は **2つのコンポーネント** を順番に使用して移行を完結させます。

```
Step 1  GAS（Google スプレッドシート上で実行）
        └─ フォルダ構造の複製 + ファイルの物理コピー
           無料の Google ドライブ環境でも動作

         ↓ コピー完了後

Step 2  Python ツール（Windows デスクトップ）
        └─ オーナー権限・アクセス権限の移行
           GAM（Google Apps Manager）経由で実行
```

| ステップ | ツール | 役割 | 実行環境 |
|----------|--------|------|---------|
| Step 1 | `GAS/driveTransfer.gs` | フォルダ構造とファイルの物理コピー | Google スプレッドシート |
| Step 2 | 本 Python ツール | オーナー権限・共有権限の移行 | Windows デスクトップ |

> 詳細な設計・仕様は [`docs/design.md`](docs/design.md) を参照してください。

---

## 動作モード

### 管理者権限あり（organizer モード）

共有ドライブの organizer 権限を持つアカウントで実行する場合のモードです。  
1つの GAM コマンドでフォルダ移動が完結します。

```
gam user <email> update drivefile <source_folder_id> parentid <destination_folder_id>
```

### 管理者権限なし（non-organizer モード）

fileOrganizer 権限しか持たないアカウントへの移行など、オーナー権限の明示的な譲渡が必要な場合のモードです。  
以下の 4 フェーズで自動実行されます。

| フェーズ | 処理 |
|---------|------|
| Phase 1 | 管理者アカウント経由でフォルダを移動 |
| Phase 2 | 移動先フォルダ内のファイル一覧を取得 |
| Phase 3 | CSV 出力を解析してファイルID一覧を抽出 |
| Phase 4 | ファイルごとに対象ユーザーへオーナー権限を譲渡 |

---

## スクリーンショット

> ※ スクリーンショットは `docs/images/` フォルダに追加予定

---

## 前提条件

- **OS**: Windows 10 / 11
- **Python**: 3.9 以上（ソースから実行する場合）
- **GAM**: インストール済みかつ認証設定済みであること

> GAM のセットアップ方法は [GAMADV-XTD3 公式ドキュメント](https://github.com/taers232c/GAMADV-XTD3) を参照してください。

---

## インストール・起動方法

### exe 版（配布物）を使う場合

1. `dist/GoogleDriveTransferTool/` フォルダを任意の場所に配置
2. `GoogleDriveTransferTool.exe` を実行

### ソースから実行する場合

```bash
# リポジトリをクローン
git clone https://github.com/<your-username>/transferDriveData.git
cd transferDriveData

# 依存パッケージのインストール（標準ライブラリのみのため通常不要）
pip install -r requirements.txt

# 起動
python run.py
```

### exe をビルドする場合

```bat
build.bat
```

`dist/GoogleDriveTransferTool/` に実行ファイルが生成されます。

---

## 使い方

### 単体入力

1. **権限モード**を選択（organizer / non-organizer）
2. **単体入力**タブでメールアドレス・フォルダIDを入力
3. **リストに追加** ボタンで実行予定一覧に追加
4. プレビュー一覧で実行対象を確認・選択
5. **実行する** ボタンで実行

### 一括入力（CSV）

1. **一括入力(CSV)** タブを開く
2. **テンプレート作成** で CSV テンプレートを取得
3. テンプレートに従って移行情報を記入
4. **参照** で CSV ファイルを選択 → **読み込み**
5. プレビュー一覧を確認して **実行する**

#### CSV フォーマット（通常モード）

```csv
target_user,source_folder_id,destination_folder_id
user1@example.com,1AbCdEfGhIjKlMnOpQrStUvWxYz,2BcDeFgHiJkLmNoPqRsTuVwXyZa
user2@example.com,3CdEfGhIjKlMnOpQrStUvWxYzAb,4DeFgHiJkLmNoPqRsTuVwXyZaBc
```

#### CSV フォーマット（non-organizer モード）

```csv
admin_user,target_user,source_folder_id,destination_folder_id
admin@example.com,user1@example.com,1AbCdEfGhIjKlMnOpQrStUvWxYz,2BcDeFgHiJkLmNoPqRsTuVwXyZa
```

> フォルダIDは Google ドライブの URL から取得できます。  
> 例: `https://drive.google.com/drive/folders/<フォルダID>`

---

## GAS ツール（`GAS/driveTransfer.gs`）

フォルダ構造ごとファイルをコピーするための Google Apps Script です。  
GAM が使えない環境や、ファイルの物理コピーが必要なケースで使用します。

### 特徴

- GAS の実行時間制限（6分）を自動回避
- 中断した場合でもスクリプトプロパティに状態を保存し、1分後のトリガーで自動再開
- ショートカットファイルを実体ファイルとしてコピー

### 使い方

1. Google スプレッドシートを作成し、スクリプトエディタを開く
2. `GAS/driveTransfer.gs` の内容をコピー&ペースト
3. スプレッドシートに `Setting` シートを作成し、以下を設定:

   | セル | 内容 |
   |------|------|
   | B1 | 移行元フォルダID |
   | B2 | 移行先の親フォルダID |

4. `runPhase1_Structure()` を実行 → 完了後 `runPhase2_CopyFiles()` を実行

---

## ユーティリティスクリプト（`scripts/`）

### `convert_for_owner_transfer.py`

GAM の `print filelist` で出力した CSV から webViewLink を解析し、オーナー一括譲渡用の CSV を生成するスクリプトです。

```bash
python scripts/convert_for_owner_transfer.py
```

- 入力: `all_files.csv`（`webViewLink`, `Owner`, `name` 列を含む CSV）
- 出力: `owner_transfer.csv`（GAM の一括実行に対応した形式）

---

## アーキテクチャ

```
┌──────────────────────────────────────────────────────────────┐
│                   Python アプリケーション                      │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │               プレゼンテーション層（gui/）               │  │
│  │  MainWindow / SingleInputTab / BulkInputTab            │  │
│  │  PreviewPanel / LogPanel / Dialogs                     │  │
│  └────────────────────────────────────────────────────────┘  │
│                            │                                 │
│  ┌────────────────────────────────────────────────────────┐  │
│  │               ビジネスロジック層（core/）                │  │
│  │  GamExecutor / CsvHandler / Validator / ConfigManager  │  │
│  │  TransferItem / ExecutionResult                        │  │
│  └────────────────────────────────────────────────────────┘  │
│                            │                                 │
│  ┌────────────────────────────────────────────────────────┐  │
│  │                  ユーティリティ（utils/）                │  │
│  │  AppLogger（ファイル出力 + GUI コールバック）            │  │
│  └────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
                             │ subprocess
                             ▼
                    ┌─────────────────┐
                    │       GAM        │
                    └─────────────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │ Google Workspace │
                    └─────────────────┘
```

---

## ディレクトリ構成

```
transferDriveData/
├── .gitignore
├── LICENSE
├── README.md
├── requirements.txt          # 依存パッケージ（標準ライブラリのみ）
├── run.py                    # 起動スクリプト
├── build.bat                 # exe ビルドスクリプト（Windows）
├── TransferDriveTool.spec    # PyInstaller 設定
├── src/                      # Python アプリ本体
│   ├── main.py
│   ├── gui/                  # GUI モジュール
│   └── core/                 # コアロジック
│       ├── transfer_item.py  # データクラス
│       ├── gam_executor.py   # GAM コマンド実行
│       ├── csv_handler.py    # CSV 読み書き
│       ├── validator.py      # 入力検証
│       └── config_manager.py # 設定管理
├── GAS/
│   └── driveTransfer.gs      # Google Apps Script
├── scripts/
│   └── convert_for_owner_transfer.py
├── docs/
│   ├── basic_design.md       # 基本設計書
│   └── detailed_design.md    # 詳細設計書
├── config_dist/
│   └── settings.json         # 配布用設定テンプレート
├── templates/
│   └── sample_input.csv      # CSV サンプル
└── logs/                     # ログ出力先（自動作成）
```

---

## 技術スタック

| 分類 | 技術 |
|------|------|
| 言語 | Python 3.9+ |
| GUI | tkinter / ttk（標準ライブラリ） |
| exe 化 | PyInstaller 6.0+ |
| スクリプト | Google Apps Script（V8 ランタイム） |
| 外部ツール | GAM（Google Apps Manager） |

> 外部ライブラリへの依存なし。Python 標準ライブラリのみで動作します。

---

## ライセンス

[MIT License](LICENSE)

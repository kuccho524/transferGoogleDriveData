# システム設計書

## Google ドライブデータ移行ツール群

---

## 1. 文書情報

| 項目 | 内容 |
|------|------|
| 文書名 | システム設計書 |
| プロジェクト名 | Google ドライブデータ移行ツール群 |
| バージョン | 1.0 |
| 作成日 | 2026-01-20 |
| 最終更新日 | 2026-05-23 |

---

## 2. システム概要

### 2.1 目的

Google Workspace 環境において、共有ドライブ間のデータ移行を効率的に行うためのツール群。  
GAM（Google Apps Manager）と Google Apps Script（GAS）を組み合わせることで、情シス担当者がコマンドラインを直接操作することなく移行を完結させる。

### 2.2 移行ワークフロー全体像

```
┌─────────────────────────────────────────────────────────────────┐
│                   Google Workspace / Google Drive                │
│                                                                 │
│   共有ドライブA（移行元）  ──────────────▶  共有ドライブB（移行先）  │
└─────────────────────────────────────────────────────────────────┘
         ▲                                        ▲
         │ Step 1: 物理コピー                      │ Step 2: 権限移行
         │                                        │
┌────────────────────┐                  ┌─────────────────────────┐
│  GAS               │                  │  Python デスクトップツール  │
│  (Googleスプシ上)   │                  │  (Windows)              │
│                    │                  │                         │
│  Phase 1           │                  │  organizer モード        │
│  フォルダ構造を複製  │                  │  → 1コマンドで移動       │
│                    │                  │                         │
│  Phase 2           │                  │  non-organizer モード    │
│  ファイルを物理コピー │                  │  → 4フェーズで権限譲渡   │
└────────────────────┘                  └─────────────────────────┘
         │                                        │
         └──────────── GAM ───────────────────────┘
                  (Google Workspace API)
```

| ステップ | コンポーネント | 役割 | 実行環境 |
|----------|---------------|------|---------|
| Step 1 | `GAS/driveTransfer.gs` | フォルダ構造の複製・ファイルの物理コピー | Google スプレッドシート |
| Step 2 | Python デスクトップツール | オーナー権限・共有権限の移行 | Windows 10/11 |

### 2.3 用語定義

| 用語 | 説明 |
|------|------|
| GAM | Google Apps Manager。Google Workspace を管理するためのコマンドラインツール |
| GAS | Google Apps Script。Google Workspace 上で動作するサーバーサイドスクリプト |
| 共有ドライブ | Google Workspace の組織で共有されるドライブ領域 |
| フォルダID | Google ドライブ内の各フォルダに付与される一意の識別子 |
| organizer | 共有ドライブの最上位権限。フォルダの移動が1コマンドで可能 |
| fileOrganizer | 共有ドライブの編集権限。フォルダ移動には管理者代理実行が必要 |

---

## 3. コンポーネント1: GAS（driveTransfer.gs）

### 3.1 概要

Google スプレッドシートに紐付けた Apps Script として動作する。  
移行元フォルダのフォルダ構造を移行先に複製し（Phase 1）、ファイルを物理コピーする（Phase 2）。  
GAS の実行時間制限（6分）を自動回避し、大規模フォルダでも完走できる設計になっている。

### 3.2 スプレッドシート構成

スクリプトを紐付けたスプレッドシートに以下の3シートを使用する。

| シート名 | 用途 | 自動作成 |
|----------|------|---------|
| `Setting` | 移行元・移行先フォルダIDの設定入力 | × 手動で作成 |
| `Mapping` | フォルダ構造・ファイルマッピングの記録 | ○ |
| `Log` | 実行ログ（タイムスタンプ + メッセージ） | ○ |

#### Setting シートの設定値

| セル | 内容 | 例 |
|------|------|----|
| B1 | 移行元フォルダID | Google Drive URL の末尾 ID |
| B2 | 移行先の親フォルダID | コピー先となる親フォルダの ID |

#### Mapping シートの列構成

| 列 | カラム名 | 内容 |
|----|----------|------|
| A | Folder | フォルダパス（例: `root / sub1 / sub2`） |
| B | File | ファイル名（フォルダ行は空） |
| C | SourceID | 移行元のフォルダ/ファイル ID |
| D | DestID | 移行先のフォルダ/ファイル ID |
| E | SortKey | ソート用キー |

### 3.3 実行フロー

```
runPhase1_Structure() を手動実行
  │
  └─ executePhase1()
        フォルダ構造を幅優先で再帰探索
        移行先に同名フォルダを作成（重複チェックあり）
        Mapping シートに記録
        4.5分経過 → 状態保存 → 1分後トリガーで自動再開
        完了 → Phase 1 完了ログ出力

runPhase2_CopyFiles() を手動実行（Phase 1 完了後）
  │
  └─ executePhase2()
        Mapping シートを上から走査
        各フォルダ内のファイルを Drive.Files.copy() でコピー
        ショートカットは実体ファイルとして解決してコピー
        4.5分経過 → 状態保存 → 1分後トリガーで自動再開
        完了 → finalizeSheet()（Mapping シートをソート・整形）
```

### 3.4 時間制限回避の仕組み

GAS の1回あたりの実行時間上限（約6分）を超えないよう、**4.5分経過時点で自動中断・再開**する。

```
実行中
  │
  ├─ 経過時間 < 4.5分 → 処理継続
  │
  └─ 経過時間 ≥ 4.5分
        │
        ├─ ScriptProperties に現在のキュー/進行位置を保存
        ├─ 1分後に自動実行するタイムトリガーを登録
        └─ 関数を終了（GAS ランタイムに制御を返す）

1分後: トリガーにより同関数が再起動
  │
  └─ ScriptProperties から状態を復元して処理再開
```

| プロパティキー | 内容 |
|---------------|------|
| `P1_STATE` | Phase 1 実行中フラグ |
| `P1_QUEUE` | Phase 1 残りフォルダキュー（JSON） |
| `P2_ROW_INDEX` | Phase 2 処理中の Mapping シート行番号 |
| `P2_PAGE_TOKEN` | Phase 2 ファイル一覧取得のページトークン |

### 3.5 関数一覧

| 関数名 | 役割 |
|--------|------|
| `runPhase1_Structure()` | Phase 1 の手動実行エントリーポイント |
| `runPhase2_CopyFiles()` | Phase 2 の手動実行エントリーポイント |
| `executePhase1()` | フォルダ構造複製の本体処理 |
| `executePhase2()` | ファイルコピーの本体処理 |
| `savePhase1State()` | Phase 1 の中断状態を保存しトリガー設定 |
| `savePhase2State()` | Phase 2 の中断状態を保存しトリガー設定 |
| `finalizeSheet()` | Mapping シートをソート・重複フォルダパスを整形 |
| `setTrigger()` | 1分後の時間トリガーを登録 |
| `deleteTriggers()` | 指定関数のトリガーをすべて削除 |
| `resetAll()` | ScriptProperties とトリガーを完全リセット |
| `writeLog()` | Log シートにタイムスタンプ付きで書き込み |

### 3.6 使用 API・サービス

| API/サービス | 用途 |
|-------------|------|
| `Drive.Files.list()` | フォルダ内のファイル・フォルダ一覧取得 |
| `Drive.Files.insert()` | フォルダ作成 |
| `Drive.Files.copy()` | ファイルコピー |
| `Drive.Files.get()` | フォルダ情報取得 |
| `PropertiesService` | 中断状態の保存・復元 |
| `ScriptApp.newTrigger()` | 時間ベーストリガーの登録 |
| `SpreadsheetApp` | Mapping/Log/Setting シートの読み書き |

> Drive Advanced Service（`Drive` API v2）の有効化が必要。

---

## 4. コンポーネント2: Python デスクトップツール

### 4.1 機能要件

| 機能ID | 機能名 | 概要 |
|--------|--------|------|
| F001 | 単体入力機能 | 1件ずつ手動で移行情報を入力する |
| F002 | 一括入力機能 | CSV ファイルから複数の移行情報を読み込む |
| F003 | 入力検証機能 | 入力値の形式チェックを行う |
| F004 | プレビュー機能 | 実行前に移行内容を視覚的に確認する |
| F005 | 実行機能 | GAM コマンドを実行してデータ移行を行う |
| F006 | ログ表示機能 | 実行結果をリアルタイムで画面に表示する |
| F007 | ログ保存機能 | 実行ログをファイルに出力する |
| F008 | 設定保存機能 | よく使う設定を保存・読み込みする |

#### 主要機能詳細

**F002: 一括入力機能**
- CSV エンコーディング自動検出: `utf-8-sig` → `utf-8` → `cp932` → `shift_jis`
- CSV テンプレート作成機能を提供

**F003: 入力検証機能**
- メールアドレス形式の検証
- フォルダID形式検証（英数字・ハイフン・アンダースコアのみ）
- 重複エントリのチェック

**F005: 実行機能**
- GAM コマンドを別スレッドで非同期実行
- 実行中のキャンセル機能
- 実行前の確認ダイアログ表示

### 4.2 非機能要件

| 項目 | 要件 |
|------|------|
| 応答時間 | GUI 操作は1秒以内に応答 |
| 同時処理 | GAM コマンドは1件ずつ順次実行（Google API 制限考慮） |
| CSV 読み込み | 1000件まで5秒以内 |
| エラー処理 | GAM コマンド失敗時も処理を継続し、エラーログを記録 |
| 動作環境 | Windows 10/11、Python 3.9以上 |
| 認証 | GAM の認証設定に依存（本ツール内に認証情報を持たない） |

### 4.3 使用技術

| 分類 | 技術 | 用途 |
|------|------|------|
| 言語 | Python 3.9+ | メイン開発言語 |
| GUI | tkinter / ttk | デスクトップ GUI 構築（標準ライブラリ） |
| exe 化 | PyInstaller 6.0+ | Windows 実行ファイル生成 |
| プロセス | subprocess | GAM コマンド実行 |
| スレッド | threading | 非同期実行 |
| データ | dataclasses / enum | データクラス定義 |
| その他 | csv / json / logging / re / pathlib | 標準ライブラリのみ、外部依存なし |

### 4.4 モジュール構成

#### 依存関係図

```
run.py
  └── src/main.py
        └── gui/main_window.py
              ├── gui/single_input_tab.py
              ├── gui/bulk_input_tab.py
              ├── gui/preview_panel.py
              ├── gui/log_panel.py
              ├── gui/dialogs.py
              ├── core/gam_executor.py
              │     └── core/transfer_item.py
              ├── core/csv_handler.py
              │     ├── core/transfer_item.py
              │     └── core/validator.py
              ├── core/config_manager.py
              └── utils/logger.py
```

#### モジュール一覧

| モジュール | 責務 |
|-----------|------|
| `run.py` | 起動スクリプト |
| `src/main.py` | エントリーポイント、パス設定 |
| `gui/main_window.py` | メインウィンドウ構築・全体制御 |
| `gui/single_input_tab.py` | 単体入力 UI |
| `gui/bulk_input_tab.py` | 一括入力 UI・CSV 読み込み |
| `gui/preview_panel.py` | 実行予定一覧の表示と選択管理 |
| `gui/log_panel.py` | ログ表示エリア管理・保存機能 |
| `gui/dialogs.py` | 確認・進捗・結果ダイアログ |
| `core/transfer_item.py` | 移行データの構造定義 |
| `core/validator.py` | 入力値の検証処理 |
| `core/csv_handler.py` | CSV ファイルの読み書き |
| `core/gam_executor.py` | GAM コマンドの実行と結果取得 |
| `core/config_manager.py` | 設定ファイルの読み書き |
| `utils/logger.py` | ログ出力管理（ファイル・GUI 両対応） |

### 4.5 クラス設計

#### TransferStatus（Enum）— `core/transfer_item.py`

| 値 | 意味 |
|----|------|
| `PENDING` | 待機中 |
| `RUNNING` | 実行中 |
| `SUCCESS` | 成功 |
| `FAILED` | 失敗 |
| `SKIPPED` | スキップ |
| `LISTING` | ファイル一覧取得中（non-organizer モード） |
| `TRANSFERRING` | オーナー譲渡中（non-organizer モード） |
| `PARTIAL` | 一部失敗（non-organizer モード） |

#### TransferItem（dataclass）— `core/transfer_item.py`

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `target_user` | str | オーナー権限譲渡先メールアドレス |
| `source_folder_id` | str | 移行元フォルダID |
| `destination_folder_id` | str | 移行先フォルダID |
| `status` | TransferStatus | 現在のステータス |
| `error_message` | Optional[str] | エラーメッセージ |
| `admin_user` | Optional[str] | 管理者アカウント（non-organizer モード用） |

| メソッド | 戻り値 | 説明 |
|---------|--------|------|
| `to_gam_command()` | str | データ移行用 GAM コマンドを生成 |
| `to_gam_filelist_command()` | str | ファイル一覧取得用 GAM コマンドを生成 |
| `to_gam_ownership_command(file_id)` | str | オーナー譲渡用 GAM コマンドを生成 |
| `is_non_organizer_mode` | bool | non-organizer モードか判定（property） |

#### GamExecutor — `core/gam_executor.py`

実行モードの分岐:

```
execute_all(items)
  │
  ├─ item.is_non_organizer_mode == False
  │    └── execute(item)               ← 1コマンド実行
  │
  └─ item.is_non_organizer_mode == True
       └── execute_non_organizer(item) ← 4フェーズ実行
             Phase 1: フォルダ移動
             Phase 2: ファイル一覧取得（CSV出力）
             Phase 3: CSV 解析
             Phase 4: ファイルごとオーナー権限譲渡
```

#### AppLogger — `utils/logger.py`

| ログレベル | 数値 | GUI 表示色 |
|-----------|------|-----------|
| DEBUG | 10 | グレー |
| INFO | 20 | 黒 |
| SUCCESS | 25 | 緑（カスタム） |
| WARNING | 30 | オレンジ |
| ERROR | 40 | 赤 |

### 4.6 シーケンス図

#### 単体入力から実行まで

```
User → MainWindow → SingleInputTab → Validator
  入力値を入力
  [リストに追加] 押下
                → validate()
                              → (OK) TransferItem 生成
  → PreviewPanel.add_item()

  [実行する] 押下
                → get_selected_items()
                → ConfirmDialog.show()
                    ← True（実行確認）
                → ProgressDialog 表示
                → 別スレッドで execute_all()
                → progress_callback で UI 更新
                → ResultDialog.show()
```

#### non-organizer モード実行フロー（4フェーズ）

```
GamExecutor.execute_non_organizer(item)
  │
  ├─ Phase 1: gam user <admin> update drivefile <src> parentid <dest>
  │            ↓ 失敗時 → FAILED（終了）
  │
  ├─ Phase 2: gam user <admin> print filelist select <dest> fields id,name
  │            ↓ 失敗時 → FAILED（フォルダは移行済み、手動対応が必要）
  │
  ├─ Phase 3: CSV 解析 → List[(file_id, file_name)]
  │
  └─ Phase 4: ファイルごとに繰り返し
               gam user <admin> add drivefileacl <file_id> user <target> role owner
               → SUCCESS / FAILED / PARTIAL
```

### 4.7 GAM コマンドインターフェース

| 用途 | コマンド形式 |
|------|-------------|
| フォルダ移動（organizer） | `gam user <email> update drivefile <src_id> parentid <dest_id>` |
| ファイル一覧取得 | `gam user <email> print filelist select <dest_id> fields id,name` |
| オーナー権限譲渡 | `gam user <admin> add drivefileacl <file_id> user <email> role owner` |
| 実行方式 | `subprocess.Popen` 経由 |
| タイムアウト | 60秒（設定で変更可能） |

### 4.8 画面設計

#### 画面一覧

| 画面ID | 画面名 | 概要 |
|--------|--------|------|
| SCR001 | メイン画面 | アプリケーションのメイン画面 |
| SCR002 | 単体入力タブ | 1件ずつ入力するためのタブ |
| SCR003 | 一括入力タブ | CSV 読み込み用のタブ |
| SCR004 | 実行確認ダイアログ | 実行前の確認（取り消し不可の警告付き） |
| SCR005 | 進捗ダイアログ | 実行中の進捗表示 |
| SCR006 | 実行結果ダイアログ | 実行結果のサマリー |

#### メイン画面レイアウト

```
┌────────────────────────────────────────────────────────────────────────┐
│ Google ドライブデータ移行ツール                              [_][□][×] │
├────────────────────────────────────────────────────────────────────────┤
│ 権限モード: ○ 管理者権限あり（organizer）  ○ 管理者権限なし             │
├────────────────────────────────────────────────────────────────────────┤
│ ┌─────────────────────────────────────────────────────────────────┐   │
│ │  [単体入力]  │  [一括入力(CSV)]                                  │   │
│ ├─────────────────────────────────────────────────────────────────┤   │
│ │  オーナー権限譲渡先: [user@example.com                        ]  │   │
│ │  共有ドライブのフォルダID: [                                  ]  │   │
│ │  移動先ドライブのフォルダID: [                                ]  │   │
│ │  ログ保存先: [./logs                               ] [参照...] │   │
│ │  [リストに追加]  [入力クリア]                                    │   │
│ └─────────────────────────────────────────────────────────────────┘   │
│ ┌─────────────────────────────────────────────────────────────────┐   │
│ │ 実行予定一覧  ☑全選択  [選択を削除]                              │   │
│ │ 選択│対象ユーザー          │移行元ID        │移行先ID       │状態│   │
│ └─────────────────────────────────────────────────────────────────┘   │
│ ┌─────────────────────────────────────────────────────────────────┐   │
│ │ 実行ログ                                                        │   │
│ └─────────────────────────────────────────────────────────────────┘   │
│  [実行する]  [選択をクリア]  [ログを保存]                              │
└────────────────────────────────────────────────────────────────────────┘
```

#### 進捗ダイアログ（SCR005）

- organizer モード: プログレスバー + 処理中ユーザー名
- non-organizer モード: メインバー（アイテム進捗）＋ サブバー（フェーズ進捗）

---

## 5. データ設計

### 5.1 CSV フォーマット

#### organizer モード

| 列 | 列名 | 型 | 必須 | 説明 |
|----|------|----|------|------|
| 1 | `target_user` | str | ○ | オーナー権限譲渡先（メールアドレス） |
| 2 | `source_folder_id` | str | ○ | 共有ドライブの移行元フォルダID |
| 3 | `destination_folder_id` | str | ○ | 移動先ドライブのフォルダID |

#### non-organizer モード（列1を追加）

| 列 | 列名 | 型 | 必須 | 説明 |
|----|------|----|------|------|
| 1 | `admin_user` | str | ○ | 代理実行する管理者アカウント |
| 2〜4 | （上記と同じ） | | | |

### 5.2 設定ファイル（config/settings.json）

```json
{
  "version": "1.0",
  "last_updated": "",
  "settings": {
    "default_target_user": "",
    "log_directory": "./logs",
    "csv_encoding": "utf-8",
    "gam_timeout": 60,
    "last_log_dir": ""
  },
  "recent_users": []
}
```

> `config/settings.json` はアプリ実行時にユーザー固有情報が書き込まれるため `.gitignore` で除外している。  
> 配布用の初期値テンプレートは `config_dist/settings.json` を参照。

---

## 6. エラー処理

### 6.1 エラーコード一覧（Python ツール）

| コード | 分類 | メッセージ | 対処 |
|--------|------|-----------|------|
| E001 | 入力 | メールアドレスが入力されていません | メールアドレスを入力 |
| E002 | 入力 | メールアドレスの形式が不正です | 正しい形式で入力 |
| E003 | 入力 | フォルダIDが入力されていません | ID を入力 |
| E004 | 入力 | フォルダIDの形式が不正です | 英数字・ハイフン・アンダースコアのみ |
| E005 | CSV | ファイルが見つかりません | パスを確認 |
| E006 | CSV | CSVファイルを指定してください | CSV 形式を確認 |
| E007 | CSV | エンコーディングを検出できません | UTF-8 で保存 |
| E008 | CSV | ファイルが空です | データを追加 |
| E009 | CSV | 必須列がありません | テンプレートを参照 |
| E010 | CSV | データ行がありません | データを追加 |
| E012 | 実行 | GAMが見つかりません | GAM をインストール |
| E013 | 実行 | GAMの応答がタイムアウトしました | GAM 設定を確認 |
| E014 | 実行 | コマンドがタイムアウトしました | ネットワーク確認・再実行 |
| E016 | 重複 | 同じ移行元・移行先の組み合わせが既に存在します | 重複を削除 |

### 6.2 エラー処理方針

| エラー種別 | 対応方針 |
|-----------|---------|
| 入力エラー | ユーザーにエラー箇所を明示し、修正を促す |
| CSV フォーマットエラー | 読み込みを中止し、エラー内容を表示 |
| GAM コマンドエラー | エラーをログに記録し、次の処理を継続 |
| システムエラー | エラーダイアログを表示し、ログに記録 |

---

## 7. テスト設計

### 7.1 単体テスト項目

#### Validator クラス

| テストID | 入力 | 期待結果 |
|----------|------|---------|
| UT-V001 | `user@example.com` | True |
| UT-V002 | `userexample.com` | False |
| UT-V003 | `user@` | False |
| UT-V004 | `""` | False |
| UT-V005 | `1AbCdEfGhIjK` | True |
| UT-V006 | `1Ab-CdE_fGhIjK` | True |
| UT-V007 | `""` | False |
| UT-V008 | `abc/def` | False |

#### CsvHandler クラス

| テストID | 内容 | 期待結果 |
|----------|------|---------|
| UT-C001 | 正常 CSV 読み込み | アイテムリスト返却 |
| UT-C002 | ヘッダーなし CSV | エラー |
| UT-C003 | 列不足 CSV | エラー |
| UT-C004 | 空ファイル | エラー |
| UT-C005 | BOM 付き UTF-8 | 正常読み込み |
| UT-C006 | Shift-JIS | 正常読み込み |
| UT-C007 | 空行含む CSV | 空行をスキップ |

#### GamExecutor クラス

| テストID | 条件 | 期待結果 |
|----------|------|---------|
| UT-G001 | GAM インストール済み | True |
| UT-G002 | GAM 未インストール | False |
| UT-G003 | 正常アイテム | 正しいコマンド文字列 |
| UT-G004 | 実行中にキャンセル | 処理停止・SKIPPED ステータス |
| UT-G005 | タイムアウト | タイムアウトエラー |

### 7.2 結合テスト項目

| テストID | 内容 | 期待結果 |
|----------|------|---------|
| IT-001 | 単体入力 → 実行 | 正常完了 |
| IT-002 | CSV 読み込み → 全実行 | 全件処理 |
| IT-003 | 一部選択実行 | 選択のみ処理 |
| IT-004 | 失敗含むデータ → 実行 | 失敗をスキップして継続 |
| IT-005 | 実行中 → キャンセル | 処理停止、ログ保存 |
| IT-006 | 実行後 → ログ保存 | 正常保存 |
| IT-007 | 設定変更 → 再起動 | 設定が保持される |

---

## 8. ディレクトリ構成

```
transferDriveData/
├── .gitignore
├── .claude/                          # Claude Code 設定（gitignore 対象）
├── LICENSE
├── README.md
├── requirements.txt
├── run.py                            # 起動スクリプト
├── build.bat                         # exe ビルドスクリプト
├── TransferDriveTool.spec            # PyInstaller 設定
├── src/                              # Python アプリ本体
│   ├── main.py
│   ├── gui/
│   │   ├── main_window.py
│   │   ├── single_input_tab.py
│   │   ├── bulk_input_tab.py
│   │   ├── preview_panel.py
│   │   ├── log_panel.py
│   │   └── dialogs.py
│   ├── core/
│   │   ├── transfer_item.py
│   │   ├── validator.py
│   │   ├── csv_handler.py
│   │   ├── gam_executor.py
│   │   └── config_manager.py
│   └── utils/
│       └── logger.py
├── GAS/
│   └── driveTransfer.gs              # Google Apps Script（Step 1）
├── scripts/
│   └── convert_for_owner_transfer.py # オーナー一括譲渡用 CSV 生成ツール
├── docs/
│   └── design.md                     # 本設計書
├── config/                           # 実行時設定（gitignore 対象）
│   └── settings.json
├── config_dist/
│   └── settings.json                 # 配布用設定テンプレート
├── templates/
│   └── sample_input.csv
└── logs/                             # ログ出力先（.log は gitignore 対象）
    └── .gitkeep
```

---

## 9. 制約事項・前提条件

1. GAM（Google Apps Manager）がインストールされ、認証設定が完了していること
2. GAS の Drive Advanced Service（Drive API v2）が有効化されていること
3. Step 1（GAS）完了後に Step 2（Python ツール）を実行すること
4. Python ツールの実行ユーザーが GAM コマンドを実行する権限を持っていること
5. Windows 10/11 環境であること（Python ツール）
6. Python 3.9 以上がインストールされていること（ソースから実行する場合）
7. GAM コマンドは順次実行（並列実行はしない）

---

## 10. 改訂履歴

| バージョン | 日付 | 変更内容 |
|-----------|------|---------|
| 1.0 | 2026-05-23 | basic_design.md・detailed_design.md を統合。GAS コンポーネントの詳細設計を追加。移行ワークフロー全体像を追記 |

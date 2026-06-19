# プロジェクター管理アプリ

施設にあるプロジェクター（1号機〜3号機）を誰がいつどこで使っているかを記録・確認するスマホ対応アプリです。

---

## 目次

1. [ローカルで動かす手順](#1-ローカルで動かす手順)
2. [Supabase の準備](#2-supabase-の準備)
3. [GitHub にアップロードする](#3-github-にアップロードする)
4. [Render で公開する](#4-render-で公開する)
5. [環境変数の一覧](#5-環境変数の一覧)

---

## 1. ローカルで動かす手順

### ① Python がインストールされているか確認する

コマンドプロンプトまたはターミナルを開いて、以下を入力します。

```
python --version
```

`Python 3.10.x` のように表示されれば OK です。  
表示されない場合は [python.org](https://www.python.org/downloads/) からインストールしてください。

---

### ② このフォルダに移動する

```
cd projector
```

---

### ③ 必要なライブラリをインストールする

```
pip install -r requirements.txt
```

---

### ④ 環境変数ファイルを作る

`.env.example` をコピーして `.env` という名前で保存し、中身を編集します。

**Windowsの場合（コマンドプロンプト）:**
```
copy .env.example .env
```

**Mac/Linuxの場合:**
```
cp .env.example .env
```

`.env` をメモ帳などで開き、以下のように書き換えます：

```
SUPABASE_URL=https://（あなたのSupabaseURL）.supabase.co
SUPABASE_KEY=（あなたのSupabase anon key）
APP_PASSWORD=（好きな合言葉）
```

※ Supabase の URL とキーの取得方法は次の章で説明します。

---

### ⑤ アプリを起動する

```
uvicorn main:app --reload
```

起動したら、ブラウザで以下を開きます：

```
http://localhost:8000
```

ログイン画面が表示されれば成功です！

---

## 2. Supabase の準備

### ① アカウントを作る

1. [https://supabase.com](https://supabase.com) にアクセスする
2. 「Start your project」をクリック
3. GitHub アカウントでサインアップ（推奨）

---

### ② プロジェクトを作る

1. ダッシュボードで「New project」をクリック
2. 以下を入力する：
   - **Name**: `projector-manager`（なんでも可）
   - **Database Password**: 安全なパスワードを設定（メモしておく）
   - **Region**: `Northeast Asia (Tokyo)` を選択
3. 「Create new project」をクリック（1〜2分かかります）

---

### ③ テーブルを作る

プロジェクトが作成されたら、左メニューの **「SQL Editor」** をクリックします。

「New query」をクリックして、以下の SQL を貼り付け、「Run」ボタンを押します。

```sql
-- プロジェクターマスターテーブル
CREATE TABLE projectors (
  id   SERIAL PRIMARY KEY,
  name TEXT NOT NULL
);

-- 初期データ（1号機〜3号機）を登録
INSERT INTO projectors (name) VALUES
  ('1号機'),
  ('2号機'),
  ('3号機');

-- 利用記録テーブル
CREATE TABLE usage_logs (
  id           SERIAL PRIMARY KEY,
  projector_id INTEGER NOT NULL REFERENCES projectors(id),
  user_name    TEXT NOT NULL,
  status       TEXT NOT NULL,
  location     TEXT NOT NULL,
  used_at      TIMESTAMP NOT NULL,
  created_at   TIMESTAMP DEFAULT NOW()
);
```

「Success. No rows returned」と表示されれば OK です。

---

### ④ API キーを取得する

1. 左メニューの **「Settings」**（歯車アイコン）をクリック
2. **「API」** をクリック
3. 以下をメモする：

| 項目 | 場所 | .env の変数名 |
|------|------|--------------|
| Project URL | 「Project URL」欄 | `SUPABASE_URL` |
| anon / public | 「Project API Keys」の1行目 | `SUPABASE_KEY` |

> ⚠️ **service_role キーは絶対に使わないでください。** anon キーのみ使用します。

---

## 3. GitHub にアップロードする

### ① .gitignore を作る

`.env` ファイルが GitHub にアップロードされないよう、`projector` フォルダ内に `.gitignore` ファイルを作成します。

```
.env
__pycache__/
*.pyc
```

### ② GitHub にリポジトリを作る

1. [github.com](https://github.com) でサインインする
2. 右上の「+」→「New repository」をクリック
3. Repository name: `projector-manager`
4. Private（非公開）を選択（推奨）
5. 「Create repository」をクリック

### ③ コードをプッシュする

表示されたコマンドに従ってコードをアップロードします。  
（詳しくは GitHub の画面指示に従ってください）

---

## 4. Render で公開する

### ① Render にサインアップする

1. [https://render.com](https://render.com) にアクセスする
2. 「Get Started for Free」→ GitHub アカウントでサインアップ

---

### ② Web サービスを作る

1. ダッシュボードで **「+ New」→「Web Service」** をクリック
2. 「Connect a repository」で GitHub と連携し、`projector-manager` リポジトリを選択
3. 以下のように設定する：

| 項目 | 設定値 |
|------|--------|
| Name | projector-manager |
| Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn main:app --host 0.0.0.0 --port $PORT` |
| Root Directory | `projector`（projectorフォルダを指定） |

> ⚠️ `render.yaml` ファイルがあるため、Build/Start コマンドは自動認識される場合があります。

---

### ③ 環境変数を設定する（重要）

設定画面の **「Environment Variables」** セクションで、以下の3つを追加します：

| Key（変数名） | Value（値） |
|--------------|------------|
| `SUPABASE_URL` | SupabaseのProject URL |
| `SUPABASE_KEY` | Supabaseのanon key |
| `APP_PASSWORD` | 決めた合言葉 |

各行に「Add」ボタンで1つずつ追加してください。

---

### ④ デプロイする

「Create Web Service」をクリックするとデプロイが始まります。  
2〜5分後に `https://projector-manager-xxxx.onrender.com` のような URL が表示されます。  
その URL にアクセスして動作確認してください。

> 💡 無料プランの場合、15分間アクセスがないとサーバーがスリープします。  
> 次にアクセスしたとき最初の起動に30秒ほどかかることがあります。

---

## 5. 環境変数の一覧

| 変数名 | 説明 | 設定場所 |
|--------|------|----------|
| `SUPABASE_URL` | SupabaseのProject URL | `.env`（ローカル）/ Renderの環境変数 |
| `SUPABASE_KEY` | Supabase anon key | `.env`（ローカル）/ Renderの環境変数 |
| `APP_PASSWORD` | アプリのログイン合言葉 | `.env`（ローカル）/ Renderの環境変数 |

---

## よくある質問

**Q. `.env` ファイルって何？**  
A. パスワードやAPIキーなどの「秘密情報」を保存するファイルです。コードに直接書かず、このファイルで管理することでセキュリティを保ちます。

**Q. GitHub にアップロードしたら .env の中身がバレる？**  
A. `.gitignore` に `.env` を書いておけば、GitHub にはアップロードされません。必ず設定してください。

**Q. Supabase の「service_role キー」ではいけないの？**  
A. service_role キーはすべての権限を持つ最強キーです。フロントエンドから見える場所に使うと危険なため、`anon` キーを使います。

# main.py - プロジェクター管理アプリ バックエンド
# FastAPI を使ったシンプルなAPIサーバー

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from supabase import create_client, Client
import os
from dotenv import load_dotenv
from datetime import datetime, timezone, timedelta

# .env ファイルから環境変数を読み込む（ローカル開発用）
load_dotenv()

app = FastAPI(title="プロジェクター管理アプリ")

# ===== 環境変数の読み込み（コードに直書きしない） =====
SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")

# 環境変数が設定されていない場合は起動時に警告を出す
if not SUPABASE_URL or not SUPABASE_KEY:
    print("⚠️  警告: SUPABASE_URL または SUPABASE_KEY が設定されていません。.env ファイルを確認してください。")
if not APP_PASSWORD:
    print("⚠️  警告: APP_PASSWORD が設定されていません。.env ファイルを確認してください。")

# Supabase クライアントを初期化（接続先の設定）
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# このファイルがある場所を基準に static フォルダを探す（Render デプロイでも動く）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def read_root():
    """ルート（トップページ）にアクセスされたらindex.htmlを返す"""
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


# ===== 認証（合言葉の確認）=====

class AuthRequest(BaseModel):
    password: str  # フロントエンドから送られてくるパスワード

@app.post("/api/auth")
def authenticate(req: AuthRequest):
    """合言葉を検証するAPI。正しければ success: true を返す"""
    if req.password == APP_PASSWORD:
        return {"success": True}
    # 間違っていたら401エラーを返す
    raise HTTPException(status_code=401, detail="合言葉が違います")


# ===== プロジェクター一覧の取得 =====

@app.get("/api/projectors")
def get_projectors():
    """全プロジェクター（1号機〜3号機）の一覧を取得する"""
    result = supabase.table("projectors").select("*").order("id").execute()
    return result.data


# ===== 日本時間（JST）の現在日時を文字列で返すヘルパー =====

def jst_now_str() -> str:
    """日本時間の現在日時を ISO 形式文字列で返す（例: "2024-06-19T14:30:00"）"""
    JST = timezone(timedelta(hours=9))
    return datetime.now(JST).strftime("%Y-%m-%dT%H:%M:%S")


# ===== 現在の状況（各号機の「今日に最も近い」ログ）=====

@app.get("/api/status")
def get_status():
    """各プロジェクターの『今日に最も近い used_at』のレコードを返す。
    - 過去・今日のレコードが最優先（最も新しいもの）
    - 過去レコードがない場合のみ、最も近い未来のレコードを表示
    """
    now_str = jst_now_str()

    projectors = supabase.table("projectors").select("*").order("id").execute().data

    # used_at の降順（新しい順）で全ログを取得
    logs = (
        supabase.table("usage_logs")
        .select("*")
        .order("used_at", desc=True)
        .execute()
        .data
    )

    # 過去・今日のログ: DESC順なので最初に見つかったものが「最も新しい過去」
    past_by_proj: dict = {}
    for log in logs:
        pid = log["projector_id"]
        if pid not in past_by_proj and (log.get("used_at") or "") <= now_str:
            past_by_proj[pid] = log

    # 未来のログ: reversed で ASC 順にして、最初に見つかったものが「最も近い未来」
    future_by_proj: dict = {}
    for log in reversed(logs):
        pid = log["projector_id"]
        if pid not in future_by_proj and (log.get("used_at") or "") > now_str:
            future_by_proj[pid] = log

    result = []
    for p in projectors:
        pid = p["id"]
        past   = past_by_proj.get(pid)
        future = future_by_proj.get(pid)
        best   = past if past else future  # 過去優先、なければ未来
        result.append({
            "projector": p,
            "latest":    best,
            "is_future": best is not None and past is None  # 表示中のレコードが未来予定かどうか
        })
    return result


# ===== 未来の予定一覧 =====

@app.get("/api/schedule")
def get_schedule():
    """used_at が現在より未来のレコードを昇順（近い順）で返す"""
    now_str = jst_now_str()
    result = (
        supabase.table("usage_logs")
        .select("*, projectors(name)")
        .gt("used_at", now_str)   # used_at > 現在
        .order("used_at")          # 近い順
        .execute()
    )
    return result.data


# ===== 既存レコードの更新（未来の予定修正用）=====

class LogUpdate(BaseModel):
    user_name:   str
    holder_name: str
    status:      str
    location:    str
    used_at:     str

@app.patch("/api/logs/{log_id}")
def update_log(log_id: int, log: LogUpdate):
    """指定IDの利用記録を上書き更新する（未来の予定を修正するときに使用）"""
    if not log.user_name.strip():
        raise HTTPException(status_code=400, detail="使用者名を入力してください")
    if not log.holder_name.strip():
        raise HTTPException(status_code=400, detail="持ち帰り者名を入力してください")
    if not log.location.strip():
        raise HTTPException(status_code=400, detail="場所を入力してください")
    if log.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="状態を正しく選択してください")
    if not log.used_at:
        raise HTTPException(status_code=400, detail="日時を選択してください")

    result = (
        supabase.table("usage_logs")
        .update({
            "user_name":   log.user_name.strip(),
            "holder_name": log.holder_name.strip(),
            "status":      log.status,
            "location":    log.location.strip(),
            "used_at":     log.used_at,
        })
        .eq("id", log_id)
        .execute()
    )
    return result.data[0] if result.data else {}


# ===== 利用記録の削除 =====

@app.delete("/api/logs/{log_id}")
def delete_log(log_id: int):
    """指定IDの利用記録を削除する"""
    supabase.table("usage_logs").delete().eq("id", log_id).execute()
    return {"success": True}


# ===== 新しい利用記録の保存 =====

class LogCreate(BaseModel):
    projector_id: int   # 対象プロジェクターのID
    user_name: str      # 使用者名（自由入力）
    holder_name: str    # 持ち帰り者名（自由入力）
    status: str         # 状態（貸出中 / 予約中 / 返却済み）
    location: str       # 場所（自由入力）
    used_at: str        # 使用日時（ISO 8601形式: "2024-01-15T09:00"）

# 許可された状態の値リスト
VALID_STATUSES = ["貸出中", "予約中", "返却済み"]

@app.post("/api/logs")
def create_log(log: LogCreate):
    """新しい利用記録を Supabase に保存する"""
    # ===== 入力バリデーション（空欄・不正値チェック）=====
    if not log.user_name.strip():
        raise HTTPException(status_code=400, detail="使用者名を入力してください")
    if not log.location.strip():
        raise HTTPException(status_code=400, detail="場所を入力してください")
    if log.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="状態を正しく選択してください")
    if not log.used_at:
        raise HTTPException(status_code=400, detail="日時を選択してください")

    # Supabase クライアントがパラメタ化クエリを自動で行うため SQLインジェクション対策済み
    result = supabase.table("usage_logs").insert({
        "projector_id": log.projector_id,
        "user_name": log.user_name.strip(),
        "holder_name": log.holder_name.strip(),
        "status": log.status,
        "location": log.location.strip(),
        "used_at": log.used_at,
        # created_at は Supabase 側で DEFAULT NOW() により自動設定
    }).execute()

    return result.data[0] if result.data else {}


# ===== 利用履歴の取得 =====

@app.get("/api/logs")
def get_logs():
    """全ての利用記録を新しい順で取得する。プロジェクター名も一緒に返す"""
    # usage_logs と projectors テーブルを結合して取得
    result = (
        supabase.table("usage_logs")
        .select("*, projectors(name)")
        .order("created_at", desc=True)
        .execute()
    )
    return result.data

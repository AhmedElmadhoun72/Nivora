"""Single-process Telegram personal-account scheduler."""
import asyncio
import hmac
import logging
import os
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field
from telethon import TelegramClient, errors, utils

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("sendauto")
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
DB_PATH = DATA_DIR / "sendauto.sqlite3"
API_ID = os.getenv("TELEGRAM_API_ID", "").strip()
API_HASH = os.getenv("TELEGRAM_API_HASH", "").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
if len(ADMIN_PASSWORD) < 12:
    raise RuntimeError("Set ADMIN_PASSWORD to a unique password of at least 12 characters")
if API_ID and not API_ID.isdigit():
    raise RuntimeError("TELEGRAM_API_ID must be a number")

security = HTTPBasic()
client: Optional[TelegramClient] = None
pending_login = {}
flood_until = 0.0


def database():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS schedules (
            group_id INTEGER PRIMARY KEY, group_title TEXT NOT NULL,
            message TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1,
            next_run REAL NOT NULL, last_sent REAL, last_error TEXT
        )""")
    try:
        os.chmod(DB_PATH, 0o600)
    except OSError:
        pass


def authorize(credentials: HTTPBasicCredentials = Depends(security)):
    # compare_digest accepts ASCII bytes; avoid exceptions on Unicode inputs.
    correct_user = hmac.compare_digest(credentials.username.encode(), b"admin")
    correct_pass = hmac.compare_digest(credentials.password.encode(), ADMIN_PASSWORD.encode())
    if not (correct_user and correct_pass):
        raise HTTPException(401, "بيانات الدخول غير صحيحة", headers={"WWW-Authenticate": "Basic"})


def require_json(request: Request, x_requested_with: str = Header(default="")):
    # Custom header is not permitted by cross-origin browser requests without CORS.
    if x_requested_with != "SendAuto" or not request.headers.get("content-type", "").lower().startswith("application/json"):
        raise HTTPException(403, "طلب غير صالح")


def telegram():
    if client is None:
        raise HTTPException(503, "أضف بيانات Telegram API إلى ملف .env وأعد تشغيل النظام")
    return client


async def connected_client():
    c = telegram()
    if not c.is_connected():
        try:
            await c.connect()
        except (OSError, asyncio.TimeoutError):
            raise HTTPException(503, "تعذر الاتصال بتليجرام، حاول لاحقًا")
    return c


async def authorized_client():
    c = await connected_client()
    if not await c.is_user_authorized():
        raise HTTPException(401, "سجّل الدخول إلى تليجرام أولًا")
    return c


class PhoneInput(BaseModel):
    phone: str = Field(min_length=5, max_length=32)


class CodeInput(BaseModel):
    code: str = Field(min_length=1, max_length=32)


class PasswordInput(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class ScheduleInput(BaseModel):
    group_id: int
    message: str = Field(min_length=1, max_length=4096)
    enabled: bool = True


class EnabledInput(BaseModel):
    enabled: bool


async def list_groups(c):
    groups = []
    async for dialog in c.iter_dialogs():
        # Exclude private chats and broadcast-only channels.
        if dialog.is_group:
            groups.append({"id": utils.get_peer_id(dialog.entity), "title": dialog.name or "مجموعة بلا اسم"})
    return groups


async def scheduler_loop():
    global flood_until
    while True:
        try:
            now = time.time()
            if client and now >= flood_until:
                c = await connected_client()
                if await c.is_user_authorized():
                    with database() as db:
                        row = db.execute("SELECT * FROM schedules WHERE enabled = 1 AND next_run <= ? ORDER BY next_run LIMIT 1", (now,)).fetchone()
                        if row:
                            # Reserve before sending: a crash cannot cause a duplicate on restart.
                            db.execute("UPDATE schedules SET next_run = ? WHERE group_id = ?", (now + 3600, row["group_id"]))
                    if row:
                        try:
                            await c.send_message(row["group_id"], row["message"])
                            with database() as db:
                                db.execute("UPDATE schedules SET last_sent = ?, last_error = NULL WHERE group_id = ?", (time.time(), row["group_id"]))
                        except errors.FloodWaitError as exc:
                            flood_until = time.time() + exc.seconds
                            with database() as db:
                                db.execute("UPDATE schedules SET next_run = ?, last_error = ? WHERE group_id = ?", (flood_until, "تليجرام طلب الانتظار قبل إعادة المحاولة", row["group_id"]))
                        except Exception:
                            log.exception("Scheduled send failed for group %s", row["group_id"])
                            with database() as db:
                                db.execute("UPDATE schedules SET last_error = ? WHERE group_id = ?", ("تعذر الإرسال؛ تحقق من عضويتك وصلاحية الكتابة في المجموعة", row["group_id"]))
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Scheduler iteration failed")
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app):
    global client
    init_db()
    if API_ID and API_HASH:
        client = TelegramClient(str(DATA_DIR / "telegram"), int(API_ID), API_HASH, flood_sleep_threshold=0)
    task = asyncio.create_task(scheduler_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    if client:
        await client.disconnect()


app = FastAPI(title="SendAuto", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None, dependencies=[Depends(authorize)])


@app.get("/")
async def index():
    return FileResponse("static/index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/status")
async def status():
    if client is None:
        return {"configured": False, "authorized": False}
    try:
        c = await connected_client()
        authorized = await c.is_user_authorized()
        me = await c.get_me() if authorized else None
        return {"configured": True, "authorized": authorized, "name": (me.first_name or "حساب تليجرام") if me else None}
    except Exception:
        return {"configured": True, "authorized": False, "error": "تعذر الاتصال بتليجرام"}


@app.post("/api/login/code", dependencies=[Depends(require_json)])
async def send_code(body: PhoneInput):
    c = await connected_client()
    if await c.is_user_authorized():
        raise HTTPException(400, "الحساب متصل بالفعل")
    try:
        result = await c.send_code_request(body.phone.strip())
        pending_login.clear()
        pending_login.update(phone=body.phone.strip(), phone_code_hash=result.phone_code_hash)
        return {"ok": True}
    except errors.FloodWaitError as exc:
        raise HTTPException(429, f"يرجى الانتظار {exc.seconds} ثانية")
    except (errors.PhoneNumberInvalidError, ValueError):
        raise HTTPException(400, "رقم الهاتف غير صالح؛ أدخله مع رمز الدولة")
    except Exception:
        log.exception("Code request failed")
        raise HTTPException(400, "تعذر إرسال الرمز، تحقق من رقم الهاتف وبيانات التطبيق")


@app.post("/api/login/sign-in", dependencies=[Depends(require_json)])
async def sign_in(body: CodeInput):
    c = await connected_client()
    if not pending_login.get("phone_code_hash"):
        raise HTTPException(400, "اطلب رمزًا جديدًا أولًا")
    try:
        await c.sign_in(phone=pending_login["phone"], code=body.code.strip(), phone_code_hash=pending_login["phone_code_hash"])
        pending_login.clear()
        return {"authorized": True}
    except errors.SessionPasswordNeededError:
        return {"password_required": True}
    except (errors.PhoneCodeInvalidError, errors.PhoneCodeExpiredError):
        raise HTTPException(400, "الرمز غير صحيح أو منتهي الصلاحية")
    except Exception:
        log.exception("Sign-in failed")
        raise HTTPException(400, "تعذر تسجيل الدخول، اطلب رمزًا جديدًا وحاول مجددًا")


@app.post("/api/login/password", dependencies=[Depends(require_json)])
async def sign_in_password(body: PasswordInput):
    if not pending_login.get("phone_code_hash"):
        raise HTTPException(400, "ابدأ تسجيل الدخول أولًا")
    c = await connected_client()
    try:
        await c.sign_in(password=body.password)
        pending_login.clear()
        return {"authorized": True}
    except errors.PasswordHashInvalidError:
        raise HTTPException(400, "كلمة مرور التحقق بخطوتين غير صحيحة")
    except Exception:
        log.exception("Password sign-in failed")
        raise HTTPException(400, "تعذر تسجيل الدخول، حاول مجددًا")


@app.get("/api/groups")
async def groups():
    c = await authorized_client()
    return await list_groups(c)


@app.get("/api/schedules")
async def schedules():
    with database() as db:
        return [dict(row) for row in db.execute("SELECT * FROM schedules ORDER BY group_title")]


@app.post("/api/schedules", dependencies=[Depends(require_json)])
async def save_schedule(body: ScheduleInput):
    message = body.message.strip()
    if not message:
        raise HTTPException(400, "اكتب رسالة غير فارغة")
    c = await authorized_client()
    groups = await list_groups(c)
    group = next ( (g for g in groups if g["id"] == body.group_id), None)
    if group is None:
        raise HTTPException(400, "المجموعة غير موجودة في حسابك")
    with database() as db:
        db.execute("""INSERT INTO schedules (group_id, group_title, message, enabled, next_run)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(group_id) DO UPDATE SET group_title=excluded.group_title,
            message=excluded.message, enabled=excluded.enabled, next_run=excluded.next_run, last_error=NULL""",
            (group["id"], group["title"], message, int(body.enabled), time.time() + 3600))
    return {"ok": True}


@app.patch("/api/schedules/{group_id}", dependencies=[Depends(require_json)])
async def toggle_schedule(group_id: int, body: EnabledInput):
    with database() as db:
        cur = db.execute("UPDATE schedules SET enabled = ?, next_run = ?, last_error = NULL WHERE group_id = ?", (int(body.enabled), time.time() + 3600, group_id))
        if not cur.rowcount:
            raise HTTPException(404, "الجدولة غير موجودة")
    return {"ok": True}


@app.delete("/api/schedules/{group_id}", dependencies=[Depends(require_json)])
async def delete_schedule(group_id: int):
    with database() as db:
        cur = db.execute("DELETE FROM schedules WHERE group_id = ?", (group_id,))
        if not cur.rowcount:
            raise HTTPException(404, "الجدولة غير موجودة")
    return {"ok": True}

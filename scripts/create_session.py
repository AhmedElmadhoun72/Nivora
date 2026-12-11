"""Create an Actions session locally without printing the secret."""
import os
from pathlib import Path
from getpass import getpass

from dotenv import load_dotenv
from telethon import TelegramClient, errors
from telethon.sessions import StringSession

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
api_id = os.getenv("TELEGRAM_API_ID", "")
api_hash = os.getenv("TELEGRAM_API_HASH", "")
if not api_id.isdigit() or not api_hash:
    raise SystemExit("Set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env first.")

root = Path(__file__).resolve().parent.parent / "data"
root.mkdir(mode=0o700, exist_ok=True)
target = root / "telegram-string-session"
if target.exists():
    raise SystemExit("Session file already exists. Remove it first only if you intend to replace it.")

client = TelegramClient(StringSession(), int(api_id), api_hash)
try:
    client.connect()
    if not client.is_user_authorized():
        phone = input("Phone number with country code: ").strip()
        client.send_code_request(phone)
        code = getpass("Telegram code (hidden): ").strip()
        try:
            client.sign_in(phone=phone, code=code)
        except errors.SessionPasswordNeededError:
            client.sign_in(password=getpass("Telegram 2-step password (hidden): "))
    session = client.session.save()
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as file:
        file.write(session)
finally:
    client.disconnect()
print("Session saved locally to data/telegram-string-session. Treat it like a password.")

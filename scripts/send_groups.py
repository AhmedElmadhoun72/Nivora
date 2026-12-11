"""Send the configured message once per GitHub Actions run."""
import asyncio
import os
import sys
from pathlib import Path

from telethon import TelegramClient, errors
from telethon.sessions import StringSession
from telethon.tl.types import Channel, Chat

GROUPS = ("sok_gaza", "GAZA2024SHOP1", "nseratt", "soog25")
MESSAGE_PATH = Path(__file__).resolve().parent.parent / "message.txt"
# A distinct exit code lets the workflow disable itself on Telegram restrictions.
RESTRICTED = 75


async def send_all(client, message):
    if not await client.is_user_authorized():
        print("Telegram session is not authorized. Create a new session secret.")
        return 1
    failed = False
    for username in GROUPS:
        try:
            entity = await client.get_entity(username)
            is_group = isinstance(entity, Chat) or (isinstance(entity, Channel) and entity.megagroup)
            if not is_group or getattr(entity, "left", False):
                print(f"Skipped @{username}: not a joined group.")
                failed = True
                continue
            # No Markdown parsing: the exact message text should be sent as written.
            await client.send_message(entity, message, parse_mode=None, link_preview=False)
            print(f"Sent to @{username}.")
        except (errors.FloodError, errors.PeerFloodError) as exc:
            wait = getattr(exc, "seconds", None)
            print(f"Telegram restricted sending{' for ' + str(wait) + ' seconds' if wait else ''}. Stopping all sends.")
            return RESTRICTED
        except Exception as exc:
            # Do not print exception contents: they may contain sensitive data.
            print(f"Could not send to @{username} ({type(exc).__name__}).")
            failed = True
    return 1 if failed else 0


async def main():
    api_id = os.environ.get("TELEGRAM_API_ID", "")
    api_hash = os.environ.get("TELEGRAM_API_HASH", "")
    session = os.environ.get("TELEGRAM_SESSION", "")
    if not api_id.isdigit() or not api_hash or not session:
        print("Missing Telegram API credentials or session in GitHub Actions secrets.")
        return 1
    message = MESSAGE_PATH.read_text(encoding="utf-8").rstrip("\n")
    if not message.strip() or len(message) > 4096:
        print("message.txt must contain 1–4096 characters.")
        return 1
    try:
        client = TelegramClient(StringSession(session), int(api_id), api_hash, flood_sleep_threshold=0)
        try:
            await client.connect()
            return await send_all(client, message)
        finally:
            await client.disconnect()
    except (errors.FloodError, errors.PeerFloodError):
        print("Telegram restricted the connection. Stopping all sends.")
        return RESTRICTED
    except Exception as exc:
        print(f"Unable to connect to Telegram ({type(exc).__name__}).")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

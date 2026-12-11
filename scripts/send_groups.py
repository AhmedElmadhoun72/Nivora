"""Send the configured message once per GitHub Actions run."""
import argparse
import asyncio
import os
import sys
from pathlib import Path

from telethon import TelegramClient, errors
from telethon.sessions import StringSession
from telethon.tl.types import Channel, Chat

GROUPS = (
    "sok_gaza", "GAZA2024SHOP1", "nseratt", "soog25", "soggaza",
    "samsung_lphone", "GazaSouq", "Gazaweapon56", "wwwgazacom",
    "gazaopenstore",
)
# GazaShop2025 rejected delivery with UserBannedInChannelError. Add it back only
# after the account is allowed to post again; do not repeatedly send while banned.
# A one-off delivery for the newly added groups plus the group joined later.
ADDED_GROUPS = ("nseratt", "samsung_lphone", "GazaSouq", "Gazaweapon56",
                "wwwgazacom", "gazaopenstore")
MESSAGE_PATH = Path(__file__).resolve().parent.parent / "message.txt"
IMAGE_PATH = Path(__file__).resolve().parent.parent / "assets" / "promo.jpg"
# A distinct exit code lets the workflow disable itself on Telegram restrictions.
RESTRICTED = 75


async def send_all(client, message, groups=None):
    if not await client.is_user_authorized():
        print("Telegram session is not authorized. Create a new session secret.")
        return 1
    failed = False
    for username in GROUPS if groups is None else groups:
        try:
            entity = await client.get_entity(username)
            is_group = isinstance(entity, Chat) or (isinstance(entity, Channel) and entity.megagroup)
            if not is_group or getattr(entity, "left", False):
                print(f"Skipped @{username}: not a joined group.")
                print(f"::notice title=Telegram delivery::{username}:NOT_JOINED_OR_NOT_GROUP")
                failed = True
                continue
            # Send the image and the exact text together as a photo caption.
            await client.send_file(entity, str(IMAGE_PATH), caption=message, parse_mode=None, force_document=False)
            print(f"Sent to @{username}.")
            print(f"::notice title=Telegram delivery::{username}:SENT")
        except (errors.FloodError, errors.PeerFloodError) as exc:
            wait = getattr(exc, "seconds", None)
            print(f"Telegram restricted sending{' for ' + str(wait) + ' seconds' if wait else ''}. Stopping all sends.")
            print(f"::warning title=Telegram restriction::{username}:WAIT_{wait}" if wait else f"::warning title=Telegram restriction::{username}:RESTRICTED")
            return RESTRICTED
        except Exception as exc:
            # Do not print exception contents: they may contain sensitive data.
            print(f"Could not send to @{username} ({type(exc).__name__}).")
            print(f"::notice title=Telegram delivery::{username}:FAILED_{type(exc).__name__}")
            failed = True
    return 1 if failed else 0


async def main(groups=None):
    api_id = os.environ.get("TELEGRAM_API_ID", "")
    api_hash = os.environ.get("TELEGRAM_API_HASH", "")
    session = os.environ.get("TELEGRAM_SESSION", "")
    if not api_id.isdigit() or not api_hash or not session:
        print("Missing Telegram API credentials or session in GitHub Actions secrets.")
        return 1
    message = MESSAGE_PATH.read_text(encoding="utf-8").rstrip("\n")
    # Telegram normally limits photo captions to 1024 UTF-16 code units.
    if not message.strip() or len(message.encode("utf-16-le")) // 2 > 1024:
        print("message.txt must contain 1–1024 UTF-16 code units for the photo caption.")
        return 1
    if not IMAGE_PATH.is_file():
        print("The photo file is missing.")
        return 1
    try:
        client = TelegramClient(StringSession(session), int(api_id), api_hash, flood_sleep_threshold=0)
        try:
            await client.connect()
            return await send_all(client, message, groups)
        finally:
            await client.disconnect()
    except (errors.FloodError, errors.PeerFloodError):
        print("Telegram restricted the connection. Stopping all sends.")
        return RESTRICTED
    except Exception as exc:
        print(f"Unable to connect to Telegram ({type(exc).__name__}).")
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Send the configured Telegram photo and caption")
    parser.add_argument("--added-only", action="store_true", help="Send only to the newly added groups")
    args = parser.parse_args()
    sys.exit(asyncio.run(main(ADDED_GROUPS if args.added_only else None)))

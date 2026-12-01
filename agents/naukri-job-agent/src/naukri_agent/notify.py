"""Notifier. Telegram if configured, otherwise stdout (fine for cron + mail)."""
from __future__ import annotations

import os
import urllib.parse
import urllib.request


def notify(text: str) -> None:
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    print(text)
    if not (token and chat):
        return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text[:4000]}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=15)
    except Exception as e:  # notification failure must never break a cycle
        print(f"[notify] telegram failed: {e}")

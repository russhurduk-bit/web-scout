"""Alert — отправка ТГ-уведомлений Руслану (текст + опц. скриншот).

Шлёт через Telegram Bot API (sendPhoto/sendMessage). Токен берётся из:
  env SCOUT_BOT_TOKEN  →  claudeclaw/.env TELEGRAM_BOT_TOKEN.
Чат по умолчанию — из targets.yaml defaults.alert_chat (Руслан).
Тихий режим (SCOUT_SILENT=1) — не шлёт в ТГ, только лог/файл.
"""
from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path

log = logging.getLogger("scout.alert")
ROOT = Path(__file__).resolve().parent.parent
CLAW_ENV = Path("/root/claudeclaw/.env")


def _bot_token() -> str | None:
    tok = os.getenv("SCOUT_BOT_TOKEN")
    if tok:
        return tok
    if CLAW_ENV.exists():
        for line in CLAW_ENV.read_text().splitlines():
            if line.startswith("TELEGRAM_BOT_TOKEN="):
                return line.split("=", 1)[1].strip().strip('"\'')
    return None


def send(chat_id: str, text: str, photo: str | None = None) -> bool:
    """Шлёт алерт. Возвращает True при успехе. Тихий режим → пишет в лог и False."""
    if os.getenv("SCOUT_SILENT") == "1":
        log.info("[SILENT] alert→%s: %s", chat_id, text[:200])
        return False
    token = _bot_token()
    if not token or not chat_id:
        log.warning("alert: нет token/chat (token=%s chat=%s)", bool(token), chat_id)
        return False

    try:
        if photo and Path(photo).exists():
            url = f"https://api.telegram.org/bot{token}/sendPhoto"
            cmd = ["curl", "-s", "-X", "POST", url,
                   "-F", f"chat_id={chat_id}",
                   "-F", f"photo=@{photo}",
                   "-F", f"caption={text[:1024]}",
                   "-o", "/dev/null", "-w", "%{http_code}"]
        else:
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            cmd = ["curl", "-s", "-X", "POST", url,
                   "-F", f"chat_id={chat_id}",
                   "-F", f"text={text[:4000]}",
                   "-o", "/dev/null", "-w", "%{http_code}"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        code = (r.stdout or "").strip()
        ok = code == "200"
        (log.info if ok else log.warning)("alert→%s http=%s", chat_id, code)
        return ok
    except Exception as e:
        log.warning("alert send fail: %s", e)
        return False

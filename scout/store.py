"""Store — хранение baseline'ов (эталонных карт) и истории снимков."""
from __future__ import annotations

from pathlib import Path

from .snapshot import Snapshot

ROOT = Path(__file__).resolve().parent.parent
BASELINE_DIR = ROOT / "baselines"
SNAP_DIR = ROOT / "snapshots"


def baseline_path(target: str) -> Path:
    return BASELINE_DIR / f"{target}.json"


def has_baseline(target: str) -> bool:
    return baseline_path(target).exists()


def load_baseline(target: str) -> Snapshot | None:
    p = baseline_path(target)
    return Snapshot.load(p) if p.exists() else None


def save_baseline(snap: Snapshot) -> Path:
    p = baseline_path(snap.target)
    snap.save(p)
    return p


def save_history(snap: Snapshot) -> Path:
    stamp = (snap.captured_at or "").replace(":", "").replace("-", "")[:15] or "snap"
    p = SNAP_DIR / snap.target / f"{stamp}.json"
    snap.save(p)
    return p


# ─── Антиспам кулдаун алертов ───────────────────────────────────────────
import json as _json
import time as _time

_COOLDOWN = ROOT / "logs" / "alert_cooldown.json"


def should_alert(target: str, key: str, minutes: int = 20) -> bool:
    """True если по (target,key) не алертили последние `minutes`. Записывает факт."""
    try:
        data = _json.loads(_COOLDOWN.read_text()) if _COOLDOWN.exists() else {}
    except Exception:
        data = {}
    slot = f"{target}:{key}"
    now = _time.time()
    last = data.get(slot, 0)
    if now - last < minutes * 60:
        return False
    data[slot] = now
    try:
        _COOLDOWN.parent.mkdir(parents=True, exist_ok=True)
        _COOLDOWN.write_text(_json.dumps(data))
    except Exception:
        pass
    return True

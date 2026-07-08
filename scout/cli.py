"""Web Scout CLI.

  probe    <target>           полный дамп карты контролов + скрин + health (диагностика)
  baseline <target>           снять и сохранить эталон (известное рабочее состояние)
  check    <target>           снять → diff vs baseline + health → алерт при дрейфе/не-ok
  capture  <target> [reason]  снять ТЕКУЩУЮ страницу as-is (для хука на падении) + алерт
  list                        список целей

Коды выхода check/capture: 0=ok, 2=degraded, 3=broken/changed (для systemd/скриптов).
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from . import config, diff, health, store
from .engine import capture as engine_capture
from .alert import send as alert_send
from .snapshot import Snapshot

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("scout.cli")
SHOTS = Path(__file__).resolve().parent.parent / "snapshots" / "_shots"


def _capture(t: config.Target, navigate: bool) -> Snapshot:
    detector = health.make_mode_detector(t.health)
    snap = engine_capture(t.name, t.cdp, url=t.effective_url(), navigate=navigate,
                          screenshot_dir=SHOTS, detect_mode=detector)
    status, msg = health.evaluate(snap, t.health)
    snap.mode = status
    snap.notes.append(msg)
    return snap


def cmd_probe(name: str) -> int:
    t = config.get_target(name)
    snap = _capture(t, navigate=t.navigate)
    print(f"\n=== PROBE {name} ===")
    print(f"url:    {snap.url}")
    print(f"title:  {snap.title}")
    print(f"режим:  {snap.mode}  ({snap.notes[-1] if snap.notes else ''})")
    print(f"hash:   {snap.struct_hash()}   контролов: {len(snap.controls)}")
    print(f"скрин:  {snap.screenshot}")
    print("--- контролы (role [x,y] текст) ---")
    for c in sorted(snap.controls, key=lambda c: (c.y, c.x)):
        print(f"  {c.role:<9} [{c.x:>4},{c.y:>4}] {c.raw}")
    store.save_history(snap)
    return 0


def cmd_baseline(name: str) -> int:
    t = config.get_target(name)
    snap = _capture(t, navigate=t.navigate)
    p = store.save_baseline(snap)
    print(f"✅ baseline сохранён: {p}")
    print(f"   режим={snap.mode} hash={snap.struct_hash()} контролов={len(snap.controls)}")
    return 0


def _report_and_alert(t: config.Target, snap: Snapshot, d: diff.Diff | None,
                      reason: str = "") -> int:
    status = snap.mode
    store.save_history(snap)
    # Значимый структурный сдвиг — крупный (мелочь = контент-вариативность, не алертим)
    big_struct = bool(d and (len(d.added) + len(d.removed) >= 5))
    mode_worse = bool(d and d.mode_changed and status in ("broken", "degraded", "unknown"))
    # Что считаем поводом для ТГ-алерта
    significant = status in ("broken", "unknown") or mode_worse or big_struct

    head = f"🔍 Scout · {t.name}"
    if reason:
        head += f" · {reason}"
    body = [head, f"режим: {status} — {snap.notes[-1] if snap.notes else ''}"]
    if d:
        body.append(d.summary())
    else:
        body.append("(baseline нет — эталон не задан)")
    body.append(f"url: {snap.url}")
    text = "\n".join(body)
    print(text)

    if significant:
        # кулдаун: не дублируем алерт по тому же состоянию 20 мин
        if store.should_alert(t.name, f"{status}:{snap.struct_hash()}", minutes=20):
            alert_send(t.alert_chat, text, photo=snap.screenshot or None)
        else:
            log.info("значимо, но в кулдауне — алерт подавлен (status=%s)", status)
    else:
        log.info("дрейфа нет/незначимый — алерт не шлю (status=%s)", status)

    if status == "broken" or (d and d.changed) or mode_worse:
        return 3
    if status in ("degraded", "unknown"):
        return 2
    return 0


def cmd_check(name: str) -> int:
    t = config.get_target(name)
    snap = _capture(t, navigate=t.navigate)
    base = store.load_baseline(name)
    d = diff.compare(base, snap) if base else None
    return _report_and_alert(t, snap, d, reason="check")


def cmd_capture(name: str, reason: str = "on-fail") -> int:
    """Снять ТЕКУЩУЮ страницу (без навигации) — для хука в момент падения."""
    t = config.get_target(name)
    snap = _capture(t, navigate=False)
    base = store.load_baseline(name)
    d = diff.compare(base, snap) if base else None
    return _report_and_alert(t, snap, d, reason=reason)


def cmd_list() -> int:
    _, targets = config.load()
    print("Цели разведки:")
    for n, t in targets.items():
        bl = "baseline ✓" if store.has_baseline(n) else "нет baseline"
        print(f"  {n:<12} {t.cdp:<24} {bl}  — {t.description}")
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    cmd, rest = argv[0], argv[1:]
    try:
        if cmd == "probe":     return cmd_probe(rest[0])
        if cmd == "baseline":  return cmd_baseline(rest[0])
        if cmd == "check":     return cmd_check(rest[0])
        if cmd == "capture":   return cmd_capture(rest[0], rest[1] if len(rest) > 1 else "on-fail")
        if cmd == "list":      return cmd_list()
    except (KeyError, IndexError) as e:
        print(f"ошибка: {e}")
        return 1
    print(f"неизвестная команда: {cmd}\n{__doc__}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

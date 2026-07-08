"""Health — оценка состояния по health-сигналам из targets.yaml.

Сигнал: {status, when_any:[regex...]} — если любой контрол матчит любой regex,
присваивается status. Первый сработавший по порядку выигрывает. Есть else-сигнал.
Также строит detect_mode для engine.
"""
from __future__ import annotations

import re

from .snapshot import Snapshot


def _matches(snap: Snapshot, patterns: list[str]) -> bool:
    rxs = [re.compile(p) for p in patterns]
    for c in snap.controls:
        for rx in rxs:
            if rx.search(c.text) or rx.search(c.raw):
                return True
    return False


def evaluate(snap: Snapshot, signals: list[dict]) -> tuple[str, str]:
    """Возвращает (status, msg). status ∈ ok|degraded|broken|unknown."""
    for sig in signals or []:
        if sig.get("else"):
            return sig.get("status", "unknown"), sig.get("msg", "")
        if _matches(snap, sig.get("when_any", [])):
            return sig.get("status", "unknown"), sig.get("msg", "")
    return "unknown", "нет сработавших health-сигналов"


def make_mode_detector(signals: list[dict]):
    """Фабрика detect_mode(snap)->str для engine.capture (использует status как mode)."""
    def _detect(snap: Snapshot) -> str:
        status, _ = evaluate(snap, signals)
        return status
    return _detect

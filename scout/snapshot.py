"""Snapshot — структурированный слепок состояния веб-страницы.

Snapshot = список видимых интерактивных контролов (button/tab/input/role) с их
текстом и координатами + метаданные. Используется для diff'а против baseline,
чтобы поймать когда сайт поменял вёрстку.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# Волатильные паттерны (даты/время/длинные id) — выкидываем при нормализации,
# чтобы не считать дрейфом смену таймстампа в заголовке проекта и т.п.
_VOLATILE = [
    re.compile(r"\b\d{1,2}:\d{2}(:\d{2})?\s*(AM|PM|am|pm)?\b"),      # время
    re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2}\b"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),                            # ISO дата
    re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}\b"),         # uuid-кусок
    re.compile(r"\b\d{9,}\b"),                                       # длинные числа/id
]


def normalize_text(t: str) -> str:
    """Приводит текст контрола к стабильному виду для сравнения."""
    t = (t or "").strip()
    t = re.sub(r"\s+", " ", t)
    for pat in _VOLATILE:
        t = pat.sub("·", t)
    return t.strip()[:80]


@dataclass
class Control:
    role: str
    text: str            # нормализованный
    raw: str             # исходный (для показа человеку)
    x: int
    y: int
    w: int
    h: int

    @property
    def key(self) -> str:
        """Структурный ключ контрола — роль+текст (без координат)."""
        return f"{self.role}|{self.text}"


@dataclass
class Snapshot:
    target: str
    url: str
    title: str
    mode: str                      # детект режима (классика/agent/landing/unknown)
    controls: list[Control] = field(default_factory=list)
    captured_at: str = ""
    screenshot: str = ""           # путь к png
    notes: list[str] = field(default_factory=list)

    # ── хеши ──────────────────────────────────────────────────────────
    def struct_hash(self) -> str:
        """Хеш структуры (множество role|text, без координат). Быстрый «изменилось?»."""
        keys = sorted({c.key for c in self.controls})
        return hashlib.sha1("\n".join(keys).encode("utf-8")).hexdigest()[:16]

    def control_keys(self) -> set[str]:
        return {c.key for c in self.controls}

    # ── I/O ───────────────────────────────────────────────────────────
    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["struct_hash"] = self.struct_hash()
        return d

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2))

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Snapshot":
        ctrls = [Control(**c) for c in d.get("controls", [])]
        return cls(
            target=d["target"], url=d["url"], title=d.get("title", ""),
            mode=d.get("mode", "unknown"), controls=ctrls,
            captured_at=d.get("captured_at", ""), screenshot=d.get("screenshot", ""),
            notes=d.get("notes", []),
        )

    @classmethod
    def load(cls, path: Path) -> "Snapshot":
        return cls.from_dict(json.loads(Path(path).read_text()))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

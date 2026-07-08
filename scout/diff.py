"""Diff — сравнение двух Snapshot'ов. Что появилось, исчезло, сдвинулось."""
from __future__ import annotations

from dataclasses import dataclass, field

from .snapshot import Snapshot


@dataclass
class Diff:
    target: str
    changed: bool
    added: list[str] = field(default_factory=list)     # role|text новых контролов
    removed: list[str] = field(default_factory=list)    # исчезнувших
    moved: list[str] = field(default_factory=list)      # сдвинулись >MOVE_PX
    mode_from: str = ""
    mode_to: str = ""
    base_hash: str = ""
    cur_hash: str = ""

    @property
    def mode_changed(self) -> bool:
        return self.mode_from != self.mode_to

    def summary(self) -> str:
        if not self.changed and not self.mode_changed:
            return f"✅ {self.target}: без изменений (режим={self.mode_to or '?'})"
        lines = [f"⚠️ {self.target}: UI ИЗМЕНИЛСЯ"]
        if self.mode_changed:
            lines.append(f"  режим: {self.mode_from} → {self.mode_to}")
        if self.removed:
            lines.append(f"  ИСЧЕЗЛО ({len(self.removed)}): " + _fmt(self.removed))
        if self.added:
            lines.append(f"  ПОЯВИЛОСЬ ({len(self.added)}): " + _fmt(self.added))
        if self.moved:
            lines.append(f"  сдвинулось ({len(self.moved)}): " + _fmt(self.moved))
        return "\n".join(lines)


MOVE_PX = 60  # сдвиг больше этого считаем значимым


def _fmt(keys: list[str], n: int = 8) -> str:
    show = [k.split("|", 1)[-1] or k for k in keys[:n]]
    s = ", ".join(f"«{x}»" for x in show)
    if len(keys) > n:
        s += f" …+{len(keys) - n}"
    return s


def compare(base: Snapshot, cur: Snapshot) -> Diff:
    bkeys, ckeys = base.control_keys(), cur.control_keys()
    added = sorted(ckeys - bkeys)
    removed = sorted(bkeys - ckeys)

    # moved: общий ключ, но координаты заметно разные
    bpos = {c.key: (c.x, c.y) for c in base.controls}
    moved = []
    for c in cur.controls:
        if c.key in bpos:
            bx, by = bpos[c.key]
            if abs(c.x - bx) + abs(c.y - by) > MOVE_PX:
                moved.append(c.key)
    moved.sort()

    changed = bool(added or removed)  # сдвиги/режим — отдельно, не «структурная» поломка
    return Diff(
        target=cur.target, changed=changed,
        added=added, removed=removed, moved=moved,
        mode_from=base.mode, mode_to=cur.mode,
        base_hash=base.struct_hash(), cur_hash=cur.struct_hash(),
    )

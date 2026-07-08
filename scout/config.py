"""Config — загрузка targets.yaml."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "targets.yaml"


class Target:
    def __init__(self, name: str, d: dict, defaults: dict):
        self.name = name
        self.cdp = d["cdp"]
        self.url = d.get("url")
        self.navigate = d.get("navigate", True)
        self.description = d.get("description", "")
        self.health = d.get("health", [])
        self.alert_chat = str(d.get("alert_chat") or defaults.get("alert_chat") or "")
        # resolve_active: открывать АКТИВНЫЙ проект (для Flow — чтобы видеть pill/agent,
        # которых нет на лендинге). Читает active_by_acct[cdp] из flow_state.json.
        self.resolve_active = d.get("resolve_active", False)
        self.state_file = d.get("state_file", "/root/veo3-shah-agent/db/flow_state.json")
        self.project_url_tmpl = d.get(
            "project_url_tmpl",
            "https://labs.google/fx/ru/tools/flow/project/{pid}")

    def effective_url(self) -> str | None:
        """URL для навигации. При resolve_active подставляет активный проект."""
        if not self.resolve_active:
            return self.url
        try:
            import json
            st = json.loads(Path(self.state_file).read_text())
            pid = (st.get("active_by_acct") or {}).get(self.cdp)
            if pid:
                return self.project_url_tmpl.format(pid=pid)
        except Exception:
            pass
        return self.url  # fallback на лендинг

    def __repr__(self):
        return f"<Target {self.name} cdp={self.cdp}>"


def load() -> tuple[dict, dict[str, Target]]:
    raw = yaml.safe_load(CONFIG_PATH.read_text()) or {}
    defaults = raw.get("defaults", {}) or {}
    targets = {n: Target(n, d, defaults) for n, d in (raw.get("targets", {}) or {}).items()}
    return defaults, targets


def get_target(name: str) -> Target:
    _, targets = load()
    if name not in targets:
        raise KeyError(f"target '{name}' не найден. Есть: {', '.join(targets)}")
    return targets[name]

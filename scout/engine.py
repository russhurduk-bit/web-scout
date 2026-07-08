"""Engine — подключается к браузеру по CDP и снимает Snapshot страницы.

Не запускает браузер сам — цепляется к уже работающему Chrome (как flow-chrome-*)
через connect_over_cdp. Может либо навигировать на URL цели, либо снять то что
сейчас открыто (важно для реактивного хука: ловим страницу В МОМЕНТ падения).
"""
from __future__ import annotations

import logging
from pathlib import Path

from playwright.sync_api import sync_playwright

from .snapshot import Control, Snapshot, normalize_text, now_iso

log = logging.getLogger("scout.engine")

# JS: собрать все видимые интерактивные элементы с текстом + bbox.
_COLLECT_JS = r"""
() => {
  const out = [];
  const seen = new Set();
  const sel = 'button, a[role], [role="tab"], [role="menuitem"], [role="option"], '
            + '[role="radio"], [role="switch"], [role="checkbox"], input, textarea, '
            + 'select, [contenteditable="true"]';
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.bottom < 0 || r.top > (window.innerHeight + 200)) continue;
    let t = (el.innerText || el.value || el.getAttribute('aria-label')
             || el.getAttribute('placeholder') || '').trim();
    if (!t && el.tagName === 'INPUT') t = '[' + (el.type || 'input') + ']';
    if (!t) continue;
    const role = el.getAttribute('role') || el.tagName.toLowerCase();
    const key = role + '|' + t.slice(0, 50) + '|' + Math.round(r.x) + ',' + Math.round(r.y);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push({role, raw: t.replace(/\s+/g, ' ').slice(0, 120),
              x: Math.round(r.x), y: Math.round(r.y),
              w: Math.round(r.width), h: Math.round(r.height)});
  }
  return out;
}
"""


def _pick_page(ctx, url_hint: str | None):
    pages = ctx.pages
    if not pages:
        return ctx.new_page()
    if url_hint:
        host = url_hint.split("/")[2] if "://" in url_hint else url_hint
        m = next((p for p in pages if host in p.url), None)
        if m:
            return m
    # иначе — первая не-blank
    m = next((p for p in pages if p.url and not p.url.startswith("about:")), None)
    return m or pages[0]


def capture(target: str, cdp: str, url: str | None = None, navigate: bool = False,
            screenshot_dir: Path | None = None, detect_mode=None,
            timeout: int = 40000) -> Snapshot:
    """Снять Snapshot.

    target  — имя цели (для метаданных/имён файлов)
    cdp     — http://127.0.0.1:PORT
    url     — целевой URL (для navigate, либо как hint выбора вкладки)
    navigate— True: перейти на url; False: снять текущую страницу as-is
    detect_mode — callable(snapshot_like)->str для детекта режима (из health.py)
    """
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(cdp, timeout=30000)
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        own_tab = False
        if navigate and url:
            # ВАЖНО: навигируем в СВОЕЙ новой вкладке, чтобы не трогать активную
            # вкладку воркера (иначе порвём идущую генерацию).
            page = ctx.new_page()
            own_tab = True
            page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            page.wait_for_timeout(3500)
        else:
            # read-only снимок текущей страницы (для хука на падении) — не навигируем
            page = _pick_page(ctx, url)
            page.wait_for_timeout(500)

        raw_ctrls = page.evaluate(_COLLECT_JS)
        controls = [
            Control(role=c["role"], text=normalize_text(c["raw"]), raw=c["raw"],
                    x=c["x"], y=c["y"], w=c["w"], h=c["h"])
            for c in raw_ctrls if normalize_text(c["raw"])
        ]
        cur_url, title = page.url, (page.title() or "")

        shot = ""
        if screenshot_dir:
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            stamp = now_iso().replace(":", "").replace("-", "")[:15]
            shot = str(screenshot_dir / f"{target}_{stamp}.png")
            try:
                page.screenshot(path=shot, full_page=False)
            except Exception as e:
                log.warning("screenshot fail: %s", e)
                shot = ""

        snap = Snapshot(target=target, url=cur_url, title=title, mode="unknown",
                        controls=controls, captured_at=now_iso(), screenshot=shot)
        if detect_mode:
            snap.mode = detect_mode(snap)

        if own_tab:
            try:
                page.close()
            except Exception as e:
                log.warning("close own tab fail: %s", e)
        return snap

# Web Scout (Разведчик) — UI-watchdog

Сторож веб-интерфейсов. Ловит когда сайт (в первую очередь Google Flow) меняет
вёрстку и ломает автоматизацию: снимает карту контролов + скриншот, сравнивает с
эталоном, шлёт ТГ-алерт Руслану. **Код НЕ патчит** — только сигналит.

## Команды

```bash
cd /root/web-scout
./scoutctl list                      # список целей + есть ли baseline
./scoutctl probe   flow_acc1         # полный дамп карты контролов + скрин (диагностика)
./scoutctl baseline flow_acc1        # снять эталон «известно рабочее состояние»
./scoutctl check   flow_acc1         # diff vs baseline + health → алерт при дрейфе
./scoutctl capture flow_acc1 reason  # снять ТЕКУЩУЮ страницу (без навигации) + алерт
```

Флаги окружения:
- `SCOUT_SILENT=1` — не слать в ТГ (отладка)
- `SCOUT_BOT_TOKEN` / `SCOUT_ALERT_CHAT` — переопределить токен/чат

## Как устроено

| Файл | Роль |
|---|---|
| `scout/engine.py` | CDP-захват. Навигация — в СВОЕЙ вкладке (не рвёт генерацию воркера) |
| `scout/snapshot.py` | Модель Control/Snapshot + нормализация + struct_hash |
| `scout/diff.py` | added/removed/moved/смена режима |
| `scout/health.py` | health-сигналы (when_any regex → status) |
| `scout/store.py` | baselines/*.json, история, антиспам-кулдаун |
| `scout/alert.py` | ТГ через bot API sendPhoto |
| `scout/cli.py` | команды + порог значимости алерта |
| `targets.yaml` | цели + health-сигналы |

## Триггеры

- **Реактивный**: `flow.py._scout_alert()` вызывается при падении `wait_prompt_bar` /
  `ensure_mode` → снимок состояния в момент сбоя + алерт. Detached, не влияет на пайплайн.
- **Проактивный**: `web-scout-check.timer` (systemd) — `check_all.sh` раз в 3ч.

## Health Flow

- `ok` — есть inline crop pill → классика, генерация работает
- `degraded` — кнопка «Агент»/«Инструкции для агента» → agent-режим (авто-fix тумблером, но Flow поменял UI — следить)
- `landing` — кнопка «Создать проект» → проект не открыт
- `broken` — ничего из этого → UI неизвестен, разобрать вручную

## Добавить новый сайт

Дописать блок в `targets.yaml` (cdp, url, health-сигналы). Снять `baseline`. Всё.

#!/bin/bash
# Проактивная проверка всех живых Flow-целей. Алерт только при дрейфе (см. cli порог).
cd /root/web-scout
for t in flow_acc1 flow_acc2 flow_ugc; do
  port=$(python3 -c "from scout import config; print(config.get_target('$t').cdp.rsplit(':',1)[-1])" 2>/dev/null)
  curl -s --max-time 4 "http://127.0.0.1:${port}/json/version" >/dev/null 2>&1 || { echo "skip $t (chrome down)"; continue; }
  echo "=== check $t ==="
  python3 -m scout.cli check "$t" 2>&1 | grep -vE "Deprecation|trace-dep" | grep -E "режим|ИЗМЕНИЛСЯ|✅|ИСЧЕЗ|ПОЯВ" | head -4
done

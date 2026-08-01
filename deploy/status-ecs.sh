#!/usr/bin/env sh
set -eu

printf 'host=%s\n' "$(hostname)"
printf 'swap_mib=%s\n' "$(free -m | awk '/Swap:/ {print $2}')"
printf 'root_available=%s\n' "$(df -h / | awk 'NR == 2 {print $4}')"
printf 'python=%s\n' "$(/opt/cid-insights/python/bin/python3.12 --version 2>&1 || true)"
printf 'nginx=%s\n' "$(systemctl is-active nginx 2>/dev/null || true)"
printf 'api=%s\n' "$(systemctl is-active cid-insights-api 2>/dev/null || true)"
printf 'http_listener=%s\n' "$(ss -lntH | awk '{print $4}' | grep -q ':80$' && echo active || echo free)"
printf 'https_listener=%s\n' "$(ss -lntH | awk '{print $4}' | grep -q ':443$' && echo active || echo free)"

if [ -L /srv/cid-insights/current ]; then
  printf 'release=%s\n' "$(readlink -f /srv/cid-insights/current)"
else
  printf 'release=not_deployed\n'
fi

if curl -fsS --max-time 5 http://127.0.0.1:8080/health >/dev/null 2>&1; then
  printf 'api_health=healthy\n'
else
  printf 'api_health=unavailable\n'
fi
if curl -fsS --max-time 5 http://127.0.0.1/healthz >/dev/null 2>&1; then
  printf 'web_health=healthy\n'
else
  printf 'web_health=unavailable\n'
fi

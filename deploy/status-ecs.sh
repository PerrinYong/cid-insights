#!/usr/bin/env sh
set -eu

printf 'host=%s\n' "$(hostname)"
printf 'swap_mib=%s\n' "$(free -m | awk '/Swap:/ {print $2}')"
printf 'root_available=%s\n' "$(df -h / | awk 'NR == 2 {print $4}')"
printf 'docker=%s\n' "$(docker --version 2>&1 || true)"
printf 'compose=%s\n' "$(docker compose version --short 2>&1 || true)"
printf 'http_listener=%s\n' "$(ss -lntH | awk '{print $4}' | grep -q ':80$' && echo active || echo free)"
printf 'https_listener=%s\n' "$(ss -lntH | awk '{print $4}' | grep -q ':443$' && echo active || echo free)"

if [ -L /srv/cid-insights/current ]; then
  printf 'release=%s\n' "$(readlink -f /srv/cid-insights/current)"
else
  printf 'release=not_deployed\n'
fi

if docker ps --filter label=com.docker.compose.project=cid-insights \
  --filter label=com.docker.compose.service=api --format '{{.Names}}' | grep -q .; then
  printf 'runtime=docker_compose\n'
  api_container=$(docker ps --filter label=com.docker.compose.project=cid-insights \
    --filter label=com.docker.compose.service=api --format '{{.Names}}' | head -n 1)
  web_container=$(docker ps --filter label=com.docker.compose.project=cid-insights \
    --filter label=com.docker.compose.service=web --format '{{.Names}}' | head -n 1)
  printf 'api_container=%s\n' "${api_container:-unavailable}"
  printf 'web_container=%s\n' "${web_container:-unavailable}"
  printf 'api_health=%s\n' "$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$api_container" 2>/dev/null || echo unavailable)"
  printf 'web_container_health=%s\n' "$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$web_container" 2>/dev/null || echo unavailable)"
else
  printf 'runtime=native_legacy\n'
  printf 'legacy_nginx=%s\n' "$(systemctl is-active nginx 2>/dev/null || true)"
  printf 'legacy_api=%s\n' "$(systemctl is-active cid-insights-api 2>/dev/null || true)"
  if curl -fsS --max-time 5 http://127.0.0.1:8080/health >/dev/null 2>&1; then
    printf 'api_health=healthy\n'
  else
    printf 'api_health=unavailable\n'
  fi
fi
if curl -fsS --max-time 5 http://127.0.0.1/healthz >/dev/null 2>&1; then
  printf 'web_health=healthy\n'
else
  printf 'web_health=unavailable\n'
fi

#!/usr/bin/env sh
set -eu

printf 'host=%s\n' "$(hostname)"
printf 'swap_mib=%s\n' "$(free -m | awk '/Swap:/ {print $2}')"
printf 'root_available=%s\n' "$(df -h / | awk 'NR == 2 {print $4}')"
printf 'docker=%s\n' "$(docker --version 2>&1 || true)"
printf 'compose=%s\n' "$(docker compose version --short 2>&1 || true)"
printf 'http_listener=%s\n' "$(ss -lntH | awk '{print $4}' | grep -q ':80$' && echo active || echo free)"
printf 'https_listener=%s\n' "$(ss -lntH | awk '{print $4}' | grep -q ':443$' && echo active || echo free)"
printf 'edge_nginx=%s\n' "$(systemctl is-active nginx 2>/dev/null || true)"
if [ -f /etc/cid-insights/deployment-region ]; then
  printf 'deployment_region=%s\n' "$(cat /etc/cid-insights/deployment-region)"
else
  printf 'deployment_region=legacy_unlabeled\n'
fi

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
if curl -fsS --max-time 5 http://127.0.0.1:18080/healthz >/dev/null 2>&1; then
  printf 'web_upstream_health=healthy\n'
elif curl -fsS --max-time 5 http://127.0.0.1/healthz >/dev/null 2>&1; then
  printf 'web_upstream_health=legacy_direct\n'
else
  printf 'web_upstream_health=unavailable\n'
fi

if [ -f /etc/cid-insights/public-domain ]; then
  public_domain=$(cat /etc/cid-insights/public-domain)
else
  public_domain=cidi.pystone.net
fi
printf 'public_domain=%s\n' "$public_domain"
if systemctl is-active --quiet nginx \
  && curl -fsS --max-time 5 --resolve "$public_domain:443:127.0.0.1" \
    "https://$public_domain/healthz" >/dev/null 2>&1; then
  printf 'web_health=healthy\n'
elif curl -fsS --max-time 5 http://127.0.0.1/healthz >/dev/null 2>&1; then
  printf 'web_health=legacy_direct\n'
else
  printf 'web_health=unavailable\n'
fi

host_isolation=not_enforced
default_route_isolation=not_enforced
if systemctl is-active --quiet nginx \
  && curl -fsS --max-time 5 http://127.0.0.1:18080/healthz >/dev/null 2>&1; then
  host_isolation=healthy
  if [ -f /etc/cid-insights/regression-hosts ]; then
    regression_hosts=$(cat /etc/cid-insights/regression-hosts)
  else
    regression_hosts='pystone.net www.pystone.net'
  fi
  for non_cid_host in $regression_hosts; do
    response_headers=$(curl -ksS -D - -o /dev/null --max-time 5 \
      --resolve "$non_cid_host:443:127.0.0.1" "https://$non_cid_host/" || true)
    if [ -z "$response_headers" ] \
      || printf '%s' "$response_headers" | grep -qi '^X-CID-Insights:'; then
      host_isolation=failed
    fi
  done
  default_route_isolation=healthy
  unknown_host=cid-unmatched.invalid
  unknown_http_status=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 5 \
    -H "Host: $unknown_host" http://127.0.0.1/ 2>/dev/null || true)
  if [ "$unknown_http_status" != 000 ] && [ "$unknown_http_status" != 444 ]; then
    default_route_isolation=failed
  fi
  if curl -ksS -o /dev/null --max-time 5 \
    --resolve "$unknown_host:443:127.0.0.1" "https://$unknown_host/" 2>/dev/null; then
    default_route_isolation=failed
  fi
fi
printf 'non_cid_host_isolation=%s\n' "$host_isolation"
printf 'default_route_isolation=%s\n' "$default_route_isolation"

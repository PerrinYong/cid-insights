#!/usr/bin/env sh
set -eu

SERVICE_USER=${CID_SERVICE_USER:-cid-insights}
SERVICE_ROOT=${CID_SERVICE_ROOT:-/srv/cid-insights}

if command -v dnf >/dev/null 2>&1; then
  dnf install -y curl tar gzip openssl nginx >/dev/null
  if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
    dnf install -y docker docker-compose-plugin >/dev/null
  fi
elif command -v apt-get >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq curl tar gzip openssl nginx ca-certificates >/dev/null
  if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
    apt-get install -y -qq docker.io docker-compose-v2 >/dev/null
  fi
else
  echo 'Unsupported Linux distribution: dnf or apt-get is required.' >&2
  exit 1
fi
systemctl enable --now docker >/dev/null

if ! id "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --home-dir "$SERVICE_ROOT" --shell /usr/sbin/nologin "$SERVICE_USER"
fi

install -d -m 0750 -o "$SERVICE_USER" -g "$SERVICE_USER" \
  "$SERVICE_ROOT" "$SERVICE_ROOT/releases" /var/log/cid-insights
install -d -m 0750 -o root -g "$SERVICE_USER" /etc/cid-insights

if ! swapon --show=NAME --noheadings | grep -qx '/swapfile'; then
  if [ ! -f /swapfile ]; then
    fallocate -l 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
  fi
  swapon /swapfile
fi
if ! grep -q '^/swapfile ' /etc/fstab; then
  printf '/swapfile none swap sw 0 0\n' >> /etc/fstab
fi
printf 'vm.swappiness=10\n' > /etc/sysctl.d/99-cid-insights.conf
sysctl -q -p /etc/sysctl.d/99-cid-insights.conf

printf 'docker=%s\n' "$(docker --version)"
printf 'compose=%s\n' "$(docker compose version --short)"
printf 'CID Insights ECS bootstrap complete.\n'

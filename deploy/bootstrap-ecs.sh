#!/usr/bin/env sh
set -eu

SERVICE_USER=${CID_SERVICE_USER:-cid-insights}
SERVICE_ROOT=${CID_SERVICE_ROOT:-/srv/cid-insights}
PYTHON_VERSION=${CID_PYTHON_VERSION:-3.12.11}
PYTHON_SHA256=${CID_PYTHON_SHA256:-c30bb24b7f1e9a19b11b55a546434f74e739bb4c271a3e3a80ff4380d49f7adb}
PYTHON_PREFIX=/opt/cid-insights/python-${PYTHON_VERSION}
PYTHON_SOURCE_URL=${CID_PYTHON_SOURCE_URL:-https://mirrors.aliyun.com/python-release/source/Python-${PYTHON_VERSION}.tar.xz}
PYTHON_OFFICIAL_URL=https://www.python.org/ftp/python/${PYTHON_VERSION}/Python-${PYTHON_VERSION}.tar.xz

dnf install -y \
  nginx gcc make curl tar xz \
  openssl-devel bzip2-devel libffi-devel zlib-devel xz-devel \
  readline-devel sqlite-devel gdbm-devel libuuid-devel >/dev/null

if ! id "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --home-dir "$SERVICE_ROOT" --shell /usr/sbin/nologin "$SERVICE_USER"
fi

install -d -m 0750 -o "$SERVICE_USER" -g "$SERVICE_USER" \
  "$SERVICE_ROOT" "$SERVICE_ROOT/releases" /var/log/cid-insights
install -d -m 0750 -o root -g "$SERVICE_USER" /etc/cid-insights
install -d -m 0750 -o root -g root /var/cache/cid-insights/pip

if id nginx >/dev/null 2>&1; then
  usermod -a -G "$SERVICE_USER" nginx
fi

if [ ! -x "$PYTHON_PREFIX/bin/python3.12" ]; then
  build_root=$(mktemp -d /tmp/cid-python-build.XXXXXX)
  trap 'rm -rf "$build_root"' EXIT INT TERM
  archive="$build_root/Python-${PYTHON_VERSION}.tar.xz"
  downloaded=false
  for source_url in "$PYTHON_SOURCE_URL" "$PYTHON_OFFICIAL_URL"; do
    download_attempt=1
    while [ "$download_attempt" -le 3 ]; do
      if curl --fail --location --output "$archive" "$source_url"; then
        downloaded=true
        break
      fi
      download_attempt=$((download_attempt + 1))
      sleep 3
    done
    [ "$downloaded" = true ] && break
  done
  if [ "$downloaded" != true ]; then
    printf 'Python source download failed from mirror and official origin.\n' >&2
    exit 1
  fi
  printf '%s  %s\n' "$PYTHON_SHA256" "$archive" | sha256sum --check --status
  tar -xJf "$archive" -C "$build_root"
  cd "$build_root/Python-${PYTHON_VERSION}"
  ./configure --prefix="$PYTHON_PREFIX" --with-ensurepip=install >/dev/null
  make -j2 >/dev/null
  make install >/dev/null
  cd /
  rm -rf "$build_root"
  trap - EXIT INT TERM
fi

ln -sfnT "$PYTHON_PREFIX" /opt/cid-insights/python
/opt/cid-insights/python/bin/python3.12 -m pip install \
  --disable-pip-version-check --no-cache-dir --upgrade pip >/dev/null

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

printf 'python=%s\n' "$(/opt/cid-insights/python/bin/python3.12 --version 2>&1)"
printf 'nginx=%s\n' "$(nginx -v 2>&1)"
printf 'CID Insights ECS bootstrap complete.\n'

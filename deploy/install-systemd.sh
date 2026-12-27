#!/usr/bin/env bash
# Install gws-directory-watch under systemd (Linux). Run as root.
set -euo pipefail

APP_NAME="gws-directory-watch"
APP_USER="${APP_USER:-gwsdirwatch}"
APP_GROUP="${APP_GROUP:-$APP_USER}"
INSTALL_ROOT="${INSTALL_ROOT:-/opt/gws-directory-watch}"
SRC_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UNIT_DIR="${UNIT_DIR:-/etc/systemd/system}"
PYTHON="${PYTHON:-python3}"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "error: run as root (sudo $0)" >&2
  exit 1
fi

if ! command -v "${PYTHON}" >/dev/null 2>&1; then
  echo "error: ${PYTHON} not found" >&2
  exit 1
fi

# Fail early if ensurepip/venv support is missing (common on minimal Debian/Ubuntu).
_venv_probe="$(mktemp -d /tmp/gws-venv-probe.XXXXXX)"
cleanup_probe() { rm -rf "${_venv_probe}"; }
trap cleanup_probe EXIT
if ! "${PYTHON}" -m venv "${_venv_probe}/v" >/dev/null 2>&1; then
  pyver="$("${PYTHON}" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
  echo "error: ${PYTHON} cannot create a virtualenv (ensurepip/venv missing)." >&2
  echo "On Debian/Ubuntu install:" >&2
  echo "  sudo apt update && sudo apt install -y python3-venv python${pyver}-venv" >&2
  echo "Then re-run: sudo $0" >&2
  exit 1
fi
cleanup_probe
trap - EXIT

echo "Installing from ${SRC_ROOT} -> ${INSTALL_ROOT}"
echo "Service user: ${APP_USER}"
echo "Python: $(${PYTHON} --version 2>&1)"

if ! id -u "${APP_USER}" >/dev/null 2>&1; then
  useradd --system --home "${INSTALL_ROOT}" --shell /usr/sbin/nologin "${APP_USER}"
fi

mkdir -p "${INSTALL_ROOT}"
rsync -a --delete \
  --exclude '.venv' \
  --exclude '.git' \
  --exclude '.pytest_cache' \
  --exclude 'data/*.db' \
  --exclude '__pycache__' \
  --exclude '*.egg-info' \
  "${SRC_ROOT}/" "${INSTALL_ROOT}/"

mkdir -p "${INSTALL_ROOT}/data" "${INSTALL_ROOT}/secrets"
if [[ ! -f "${INSTALL_ROOT}/config.yaml" && -f "${INSTALL_ROOT}/config.example.yaml" ]]; then
  cp "${INSTALL_ROOT}/config.example.yaml" "${INSTALL_ROOT}/config.yaml"
  echo "Created ${INSTALL_ROOT}/config.yaml from example — edit before enabling the timer."
fi

# Replace any broken partial venv from a previous failed install.
rm -rf "${INSTALL_ROOT}/.venv"
"${PYTHON}" -m venv "${INSTALL_ROOT}/.venv"
"${INSTALL_ROOT}/.venv/bin/pip" install --upgrade pip
"${INSTALL_ROOT}/.venv/bin/pip" install "${INSTALL_ROOT}"

# Substitute install root into unit files (templates use /opt/gws-directory-watch).
sed "s|/opt/gws-directory-watch|${INSTALL_ROOT}|g" \
  "${SRC_ROOT}/deploy/${APP_NAME}.service" > "${UNIT_DIR}/${APP_NAME}.service"
sed "s|/opt/gws-directory-watch|${INSTALL_ROOT}|g" \
  "${SRC_ROOT}/deploy/${APP_NAME}.timer" > "${UNIT_DIR}/${APP_NAME}.timer"

chown -R "${APP_USER}:${APP_GROUP}" "${INSTALL_ROOT}"
chmod 750 "${INSTALL_ROOT}/secrets"
chmod 640 "${INSTALL_ROOT}/config.yaml" 2>/dev/null || true

systemctl daemon-reload
systemctl enable "${APP_NAME}.timer"
systemctl start "${APP_NAME}.timer"

echo
echo "Installed."
echo "  1. Put OAuth client JSON at ${INSTALL_ROOT}/secrets/client_secret.json"
echo "  2. As needed, run once interactively to create the token:"
echo "       sudo -u ${APP_USER} ${INSTALL_ROOT}/.venv/bin/gws-directory-watch login --config ${INSTALL_ROOT}/config.yaml"
echo "     (or copy an existing secrets/token.json into place)"
echo "  3. Edit ${INSTALL_ROOT}/config.yaml"
echo "  4. Test: systemctl start ${APP_NAME}.service && journalctl -u ${APP_NAME}.service -n 50"
echo "  5. Timer status: systemctl status ${APP_NAME}.timer"
echo
systemctl list-timers "${APP_NAME}.timer" --no-pager || true

#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
echo "Fish Bot installed. Start it with ./run.sh"

if ! command -v ydotool >/dev/null 2>&1 || ! command -v ydotoold >/dev/null 2>&1; then
    echo "Warning: ydotool and ydotoold are required; install them with your package manager." >&2
fi

runtime_dir="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
socket_path="${YDOTOOL_SOCKET:-$runtime_dir/.ydotool_socket}"
if ! .venv/bin/python - "$socket_path" <<'PY'
import socket
import sys

try:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(1)
        client.connect(sys.argv[1])
except OSError:
    raise SystemExit(1)
PY
then
    echo "Warning: ydotoold is not reachable at $socket_path. Start it with: ydotoold" >&2
fi

if [ ! -c /dev/uinput ]; then
    echo "Warning: /dev/uinput is missing; load the uinput kernel module (sudo modprobe uinput)." >&2
elif [ ! -r /dev/uinput ] || [ ! -w /dev/uinput ]; then
    echo "Warning: /dev/uinput is not readable and writable by this user; see README.md for permissions." >&2
fi

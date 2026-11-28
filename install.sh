#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "$0")" && pwd)
data_dir=${XDG_DATA_HOME:-$HOME/.local/share}
runner_dir="$data_dir/krunner/quick-calendar"
metadata="$data_dir/krunner/dbusplugins/quick-calendar.desktop"
service="$data_dir/dbus-1/services/io.github.local.KRunnerQuickCalendar.service"

/usr/bin/python3 -c 'import dbus; from gi.repository import GLib'
/usr/bin/python3 -m pip install --no-compile --no-deps --only-binary=:all: --require-hashes \
    --target "$runner_dir" --upgrade -r "$repo/requirements.txt"
install -Dm755 "$repo/quick-calendar.py" "$runner_dir/quick-calendar.py"
install -Dm644 "$repo/quick-calendar.desktop" "$metadata"
install -d "$(dirname -- "$service")"
printf '[D-BUS Service]\nName=io.github.local.KRunnerQuickCalendar\nExec=/usr/bin/python3 "%s/quick-calendar.py"\n' \
    "$runner_dir" > "$service"

if [[ "${1:-}" != --no-reload ]]; then
    busctl --user call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig
    systemctl --user restart plasma-krunner.service
fi

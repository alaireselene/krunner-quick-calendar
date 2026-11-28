#!/usr/bin/env bash
set -euo pipefail

data_dir=${XDG_DATA_HOME:-$HOME/.local/share}
runner_dir="$data_dir/krunner/quick-calendar"
for file in "$data_dir/krunner/dbusplugins/quick-calendar.desktop" \
    "$data_dir/dbus-1/services/io.github.local.KRunnerQuickCalendar.service"; do
    if [[ -f "$file" ]]; then rm -- "$file"; fi
done
if [[ -f "$runner_dir/quick-calendar.py" ]]; then
    /usr/bin/python3 -c 'import shutil, sys; shutil.rmtree(sys.argv[1])' "$runner_dir"
fi

if [[ "${1:-}" != --no-reload ]]; then
    busctl --user call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig
    systemctl --user restart plasma-krunner.service
fi

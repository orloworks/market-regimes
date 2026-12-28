#!/usr/bin/env bash
# Install once in the persistent checkout alongside the existing return study.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
runtime="$root/research/output/monitor/runtime/research/monitor.py"
python="$root/.venv/bin/python3"
node_dir=$(dirname "$(node -p 'process.execPath')")
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
name=market-regimes-monitor
mkdir -p "$units"
if [[ -e "$units/$name.service" || -e "$units/$name.timer" ]]; then
    echo "Monitor unit already exists. Inspect it with systemctl --user cat $name.service $name.timer" >&2
    exit 1
fi
"$python" "$runtime" report
cat > "$units/$name.service" <<EOF
[Unit]
Description=Record market descriptions and strategy risk forecasts

[Service]
Type=oneshot
UMask=0077
Environment="PATH=$node_dir:/usr/bin:/bin"
Environment=OPENBLAS_NUM_THREADS=1
ExecStart="$python" "$runtime" record
TimeoutStartSec=20min
EOF
cat > "$units/$name.timer" <<EOF
[Unit]
Description=Check after each scheduled return study recording

[Timer]
OnCalendar=Mon..Fri *-*-* 18,20,23:15:00 America/New_York
OnCalendar=Mon..Fri *-*-* 08:55:00 America/New_York
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now "$name.timer"
systemctl --user list-timers "$name.timer"

#!/usr/bin/env bash
# Run in a persistent checkout. No unit executes scripts from a mutable branch.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
runtime="$root/research/output/forward/runtime/research/forward.py"
python="$root/.venv/bin/python3"
node_dir=$(dirname "$(node -p 'process.execPath')")
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
name=market-regimes-forward
condition=
mkdir -p "$units"
if [[ -f "$units/$name.service" ]] && ! grep -Fq -- "$runtime" "$units/$name.service"; then
    echo "Existing timer points to a different study. Leaving it untouched." >&2
    exit 1
fi
if [[ ${1:-} == --await-pilot && ! -e "$runtime" ]]; then
    setup="$root/research/output/forward-setup"
    if [[ ! -d "$setup" ]]; then
        "$python" "$root/research/forward_setup.py" arm
    fi
    condition="ExecCondition=\"$python\" \"$setup/research/forward_setup.py\" \"$root/research/.cache/november-pilot\""
else
    "$python" "$runtime" report
fi
cat > "$units/$name.service" <<EOF
[Unit]
Description=Record the latest eligible market-regimes research observation

[Service]
Type=oneshot
UMask=0077
Environment="PATH=$node_dir:/usr/bin:/bin"
Environment=OPENBLAS_NUM_THREADS=1
$condition
ExecStart="$python" "$runtime" record
TimeoutStartSec=45min
EOF
cat > "$units/$name.timer" <<EOF
[Unit]
Description=Check for completed market closes and retry before the next open

[Timer]
OnCalendar=Mon..Fri *-*-* 17,19,22:30:00 America/New_York
OnCalendar=Mon..Fri *-*-* 08:15:00 America/New_York
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now "$name.timer"
systemctl --user list-timers "$name.timer"

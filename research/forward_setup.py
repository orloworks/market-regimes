"""Stage an optional one-time startup check while the original pilot is in transit."""

import json
import sys
import tempfile
from pathlib import Path

from forward import copy_runtime, encode, freeze
from inputs import ROOT


def arm(setup):
    """Pin the runtime and historical cohort now, without creating a forecast store."""
    output = setup.parent
    weekly = json.loads((output / "weekly/results.json").read_bytes())
    hashes = weekly["settings"]["navHashes"]
    reaction = json.loads((output / "reaction/results.json").read_bytes())
    if len(hashes) != 10 or hashes != reaction["settings"]["navHashes"]:
        raise ValueError("Expected the same ten pilot files in both historical studies")
    with tempfile.TemporaryDirectory(dir=output) as temp:
        staged = Path(temp) / "setup"
        staged.mkdir(mode=0o700)
        copy_runtime(staged)
        (staged / "weekly.json").write_bytes(
            encode({"settings": {"navHashes": hashes}})
        )
        staged.rename(setup)


def ready(setup, pilot):
    """Called as a systemd ExecCondition. A missing input skips this attempt."""
    store = setup.parent / "forward"
    marker = setup / "initialized"
    if marker.exists():
        if not (store / "manifest.json").exists():
            raise FileNotFoundError("Restore the initialized store before resuming")
        return True
    weekly = setup / "weekly.json"
    expected = json.loads(weekly.read_bytes())["settings"]["navHashes"]
    if not store.exists():
        for name in expected:
            if not all((pilot / d / name).is_file() for d in ("bt", "sources")):
                print("Waiting for archived backtests and definitions in", pilot)
                return False
        freeze(store, pilot / "bt", weekly)
    cohort = json.loads((store / "manifest.json").read_bytes())["cohort"]
    if {f"{k}.json": v["pilot"] for k, v in cohort.items()} != expected:
        raise ValueError("Unexpected study already present")
    marker.touch()
    return True


if __name__ == "__main__":
    if sys.argv[1:] == ["arm"]:
        arm(ROOT / "research/output/forward-setup")
    else:
        # The timer invokes only the staged copy. Exit 255 signals a failed condition.
        try:
            if not ready(ROOT, Path(sys.argv[1])):
                sys.exit(1)
        except (OSError, KeyError, ValueError, TypeError) as error:
            print(f"Cannot initialize the study. {error}", file=sys.stderr)
            sys.exit(255)

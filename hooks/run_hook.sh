#!/bin/sh
# Cross-platform hook launcher.
#
# hooks.json cannot assume `python3` exists: many Windows setups only
# provide `python` or the `py` launcher. Pick the first interpreter
# that is actually on PATH and exec the hook with it, preserving the
# hook's exit code exactly (the gate's exit 2 is a deny decision, so
# a fallback chain with || would re-run the hook and corrupt it).
#
# Usage: run_hook.sh <hook-script-name.py> [hook args...]
# The hook script is resolved relative to this file:
#   <plugin root>/skills/search-unsearchable/scripts/hooks/<name>
# SEARCH_UNSEARCHABLE_HOOK_DIR overrides that directory (tests).
#
# If no interpreter is found, exit 1 with a plain message: the round
# then has no hook evidence and stays provisional, never silently
# clean.

set -u

hook_name=${1:-}
if [ -z "$hook_name" ]; then
    echo "run_hook.sh: no hook script named" >&2
    exit 1
fi
shift

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
hook_dir=${SEARCH_UNSEARCHABLE_HOOK_DIR:-"$script_dir/../skills/search-unsearchable/scripts/hooks"}
hook_path="$hook_dir/$hook_name"

if [ ! -f "$hook_path" ]; then
    echo "run_hook.sh: hook not found: $hook_path" >&2
    exit 1
fi

for candidate in python3 python py; do
    if command -v "$candidate" >/dev/null 2>&1; then
        if [ "$candidate" = "py" ]; then
            exec py -3 "$hook_path" "$@"
        fi
        exec "$candidate" "$hook_path" "$@"
    fi
done

echo "run_hook.sh: no Python interpreter found (tried python3, python, py -3); hook evidence not recorded, round stays provisional" >&2
exit 1

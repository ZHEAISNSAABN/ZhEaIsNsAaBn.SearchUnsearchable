#!/bin/sh
# Cross-platform hook launcher.
#
# hooks.json cannot assume `python3` exists: many Windows setups only
# provide `python` or the `py` launcher, and the Microsoft Store
# `python3` alias is on PATH but does not run Python. Probe each
# interpreter before choosing it, then exec the hook with it,
# preserving the hook's exit code exactly (the gate's exit 2 is a
# deny decision, so a fallback chain with || would re-run the hook
# and corrupt it).
#
# Usage: run_hook.sh <hook-script-name.py> [hook args...]
# The hook script sits beside this file. On Windows the hooks need
# Git Bash: Claude Code falls back to PowerShell without it, where
# `sh` is usually unavailable.
#
# If no interpreter works, exit 1 with a plain message: the round
# then has no hook evidence and stays provisional, never silently
# clean.

set -u

hook_name=${1:-}
if [ -z "$hook_name" ]; then
    echo "run_hook.sh: no hook script named" >&2
    exit 1
fi
shift

hook_dir="${0%/*}"
hook_path="$hook_dir/$hook_name"

if [ ! -f "$hook_path" ]; then
    echo "run_hook.sh: hook not found: $hook_path" >&2
    exit 1
fi

# Probe, not just look up: the Microsoft Store python3 alias is on
# PATH but only prints an advert. </dev/null keeps the hook payload
# unread. The 3.10 minimum: round_log.py uses zip(..., strict=True).
probe='import sys; sys.exit(sys.version_info < (3, 10))'
if python3 -c "$probe" </dev/null >/dev/null 2>&1; then
    exec python3 "$hook_path" "$@"
elif python -c "$probe" </dev/null >/dev/null 2>&1; then
    exec python "$hook_path" "$@"
elif py -3 -c "$probe" </dev/null >/dev/null 2>&1; then
    exec py -3 "$hook_path" "$@"
fi

echo "run_hook.sh: no Python interpreter found (tried python3, python, py -3); hook evidence not recorded, round stays provisional" >&2
exit 1

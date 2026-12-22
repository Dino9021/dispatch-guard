#!/bin/sh
# ShowClaudeCodePricing.sh - list the dispatch-guard model pricing table (macOS / Linux).
# The PowerShell version is ShowClaudeCodePricing.ps1; both only find model_pricing.py and run it.
# Run: sh Tools/ShowClaudeCodePricing.sh
# Plain POSIX sh on purpose: /bin/sh is dash on Debian and Ubuntu.
# No "press any key" pause: a terminal window stays open here by itself.

config_root=${CLAUDE_CONFIG_DIR:-$HOME/.claude}
plugins=$config_root/plugins
echo "config root : $config_root"

# ---- where the plugin lives: marketplace copy, else the newest version found under plugins/ ----
script=$plugins/marketplaces/dispatch-guard/hooks/model_pricing.py
if [ ! -f "$script" ]; then
    script=
    if [ -d "$plugins" ]; then
        script=$(find "$plugins" -type f -name model_pricing.py | sort -V | tail -n 1)
    fi
fi
if [ -z "$script" ]; then
    echo "model_pricing.py not found under $config_root" >&2
    echo "Is the dispatch-guard plugin installed? If Claude Code uses another folder, set CLAUDE_CONFIG_DIR." >&2
    exit 1
fi

# Same rule as hooks/run.sh: RUN each candidate before trusting it. `python` can still be Python 2.
py=
for c in python3 python; do
    if "$c" -c 'import sys; sys.exit(sys.version_info[0] < 3)' >/dev/null 2>&1; then
        py=$c
        break
    fi
done
if [ -z "$py" ]; then
    echo "no working Python 3 (python3 or python) on PATH." >&2
    exit 1
fi

echo "script      : $script"
echo
PYTHONIOENCODING=utf-8 "$py" "$script" --show
code=$?
if [ "$code" -ne 0 ]; then
    echo "model_pricing.py exited $code" >&2
fi
exit "$code"

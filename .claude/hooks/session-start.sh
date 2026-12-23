#!/usr/bin/env bash
# Installs the tools of 24_DEV_TOOLS at the start of a Claude Code cloud session, whose workspace is new each time.
# Does nothing on a local computer (run 24_DEV_TOOLS/setup.sh there by hand) and nothing when the installed versions are current.
set -uo pipefail
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || exit 0
cd "$(dirname "$0")/../.." || exit 0
log=24_DEV_TOOLS/setup.log
if sha256sum --check --status 24_DEV_TOOLS/.venv/ready 2>/dev/null; then echo "24_DEV_TOOLS is installed. Checks: python3 24_DEV_TOOLS/run.py"; exit 0; fi
if 24_DEV_TOOLS/setup.sh >"$log" 2>&1; then
  echo "24_DEV_TOOLS was installed. Checks: python3 24_DEV_TOOLS/run.py"
else
  echo "24_DEV_TOOLS could not be installed, see $log. Run 24_DEV_TOOLS/setup.sh again before relying on the checks."
fi
exit 0          # a failed installation must not block the session

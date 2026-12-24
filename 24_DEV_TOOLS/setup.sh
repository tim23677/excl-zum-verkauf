#!/usr/bin/env bash
# Installs all development tools into 24_DEV_TOOLS (not in git). Needs python 3.13, node 22 and curl. Safe to run again.
#   setup.sh             everything
#   setup.sh --no-browsers   without the Playwright browsers
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -q --disable-pip-version-check --require-hashes -r ../13_BUILD_SYSTEM/requirements.lock
.venv/bin/pip install -q --disable-pip-version-check --require-hashes -r requirements.txt
npm ci --ignore-scripts --no-audit --no-fund
if ! dotnet --list-sdks 2>/dev/null | grep -q '^10\.'; then
  curl -fsSL https://dot.net/v1/dotnet-install.sh -o .venv/dotnet-install.sh
  echo "082f7685e156738a1b2e2ed8381a621870d4ce8e8c59278034556f05c186eb2e  .venv/dotnet-install.sh" | sha256sum -c --quiet      # changed by Microsoft: read the new version, then enter its sum
  bash .venv/dotnet-install.sh --channel 10.0 --install-dir "$PWD/.venv/dotnet"
  export PATH="$PWD/.venv/dotnet:$PATH"
fi
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
dotnet restore excel_format --locked-mode
dotnet build excel_format -c Release --no-restore
if [ "${1:-}" != "--no-browsers" ]; then .venv/bin/playwright install --with-deps chromium firefox webkit; fi
# The hashes tell .claude/hooks/session-start.sh whether the installation is complete and current
if [ "${1:-}" != "--no-browsers" ]; then
  (cd .. && sha256sum 13_BUILD_SYSTEM/requirements.lock 24_DEV_TOOLS/{requirements.txt,package-lock.json,setup.sh} 24_DEV_TOOLS/excel_format/{packages.lock.json,Program.cs} > 24_DEV_TOOLS/.venv/ready)
fi
echo "Ready. Next: python3 24_DEV_TOOLS/run.py"

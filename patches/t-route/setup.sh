#!/usr/bin/env bash
# Make the bare repo that the fixed variants build from (default ~/troute-fix.git, or
# TROUTE_SRC_FIX): greenspacedev/t-route at 8c55a5d plus the commits in t-route-fixes.bundle.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
dst="${TROUTE_SRC_FIX:-${HOME}/troute-fix.git}"
[[ -d "${dst}" ]] || git clone -q --bare https://github.com/greenspacedev/t-route.git "${dst}"
git -C "${dst}" fetch -q "${here}/t-route-fixes.bundle" +all-fixes:all-fixes +ref-fixes:ref-fixes
git -C "${dst}" log -1 --format='all-fixes %H' all-fixes
git -C "${dst}" log -1 --format='ref-fixes %H' ref-fixes

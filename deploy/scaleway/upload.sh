#!/usr/bin/env bash
# One command from the repo folder: pack the code, copy it to the server and run the setup there.
#     bash deploy/scaleway/upload.sh SERVER_IP
# With the public website on james.report (DNS must point to the server first):
#     WEBSITE=1 bash deploy/scaleway/upload.sh SERVER_IP
# Run it again for every update. Data and /etc/james.env on the server are kept.
set -euo pipefail
IP="${1:?Usage: bash deploy/scaleway/upload.sh SERVER_IP}"
cd "$(dirname "$0")/../.."
# Never to the server: Rolf's test data (not approved for use outside this computer), local uploads
# (./photos, ./data), databases and RVL's report templates (./templates: sent on their own, below).
# tar also packs files git ignores, so they are excluded here by name.
COPYFILE_DISABLE=1 tar czf /tmp/james.tar.gz --exclude=.git --exclude=context --exclude=.venv \
  --exclude=data --exclude='*data_from_rolf*' --exclude=./photos --exclude=./templates --exclude=__pycache__ --exclude='*.db' .
# Safety check: stop before anything is copied if the package still holds Rolf's data or local uploads.
if tar tzf /tmp/james.tar.gz | grep -E 'data_from_rolf|^\./photos/|^\./data/|^\./templates/|\.db$'; then
  echo "STOPPED: the files above must not go to the server. Nothing was copied." >&2
  rm -f /tmp/james.tar.gz
  exit 1
fi
# RVL's report templates (git-ignored, never in the package): copied on their own when they are here.
TEMPLATES=()
for t in templates/ihm-en.odt templates/ihm-nl.odt; do [ -f "$t" ] && TEMPLATES+=("$t"); done
[ ${#TEMPLATES[@]} -gt 0 ] || echo "Note: no templates/ihm-en.odt or ihm-nl.odt here; the server keeps the ones it has."
scp /tmp/james.tar.gz ${TEMPLATES[@]+"${TEMPLATES[@]}"} deploy/scaleway/Caddyfile deploy/scaleway/james.service deploy/scaleway/setup.sh deploy/scaleway/website.caddy "root@$IP:/root/"
ssh "root@$IP" "cd /root && WEBSITE=${WEBSITE:-0} bash setup.sh"

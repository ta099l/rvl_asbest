#!/usr/bin/env bash
# Copy all James data (database, photos, settings) from the server to this computer.
#     bash deploy/scaleway/backup.sh SERVER_IP
# The file holds real project data and secrets: keep it private, never put it in git.
set -euo pipefail
IP="${1:?Usage: bash deploy/scaleway/backup.sh SERVER_IP}"
OUT="james-backup-$(date +%Y%m%d-%H%M).tar.gz"
ssh "root@$IP" "tar czf - /var/lib/james /etc/james.env" > "$OUT"
echo "Saved $OUT"

#!/usr/bin/env bash
# One command from the repo folder: pack the code, copy it to the server and run the setup there.
#     bash deploy/scaleway/upload.sh SERVER_IP
# Run it again for every update. Data and /etc/james.env on the server are kept.
set -euo pipefail
IP="${1:?Usage: bash deploy/scaleway/upload.sh SERVER_IP}"
cd "$(dirname "$0")/../.."
COPYFILE_DISABLE=1 tar czf /tmp/james.tar.gz --exclude=.git --exclude=context --exclude=.venv \
  --exclude=data --exclude=__pycache__ --exclude='*.db' .
scp /tmp/james.tar.gz deploy/scaleway/Caddyfile deploy/scaleway/james.service deploy/scaleway/setup.sh "root@$IP:/root/"
ssh "root@$IP" "cd /root && bash setup.sh"

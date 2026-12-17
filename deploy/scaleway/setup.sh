#!/usr/bin/env bash
# Set up James on a fresh Ubuntu server (Scaleway Instance, Amsterdam). Run as root, from the folder
# that holds james.tar.gz, Caddyfile, james.service and this script:
#     bash setup.sh
# Add WEBSITE=1 to also serve the public site on james.report (only after DNS points here).
# Safe to run again: it updates the code and keeps the data and /etc/james.env.
set -euo pipefail

[ "$(id -u)" = 0 ] || { echo "Run as root (sudo bash setup.sh)"; exit 1; }
[ -f james.tar.gz ] || { echo "james.tar.gz not found in this folder"; exit 1; }

apt-get update
apt-get install -y python3 python3-venv python3-pip debian-keyring debian-archive-keyring apt-transport-https curl gpg ffmpeg
if ! command -v caddy >/dev/null; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update
  apt-get install -y caddy
fi

id james >/dev/null 2>&1 || useradd --system --home /opt/james --shell /usr/sbin/nologin james
mkdir -p /opt/james /var/lib/james
tar -xzf james.tar.gz -C /opt/james
python3 -m venv /opt/james/.venv
/opt/james/.venv/bin/pip install -r /opt/james/requirements.txt
# RVL's report templates (sent by upload.sh next to james.tar.gz, never inside it): kept with the data.
mkdir -p /var/lib/james/templates
for t in ihm-en.odt ihm-nl.odt; do
  if [ -f "$t" ]; then install -m 640 "$t" /var/lib/james/templates/ && rm -f "$t"; fi
done
chown -R james:james /opt/james /var/lib/james

if [ ! -f /etc/james.env ]; then
  umask 077
  cat > /etc/james.env <<EOF
JAMES_DB=/var/lib/james/james.db
JAMES_DATA_DIR=/var/lib/james
JAMES_SECRET=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
JAMES_AI_PROVIDER=replay
JAMES_AI_USAGE_FILE=/var/lib/james/ai_usage.json
JAMES_AI_DAILY_CALLS=300
JAMES_AI_DAILY_TOKENS=400000
# Add these two lines with: nano /etc/james.env   (keep the quotes)
# JAMES_USERS="Ivan Hoornweg:password1;Tasnim:password2"
# SCW_SECRET_KEY=...   and then set JAMES_AI_PROVIDER=scaleway
EOF
  echo ">>> /etc/james.env created. Add JAMES_USERS, then run: systemctl restart james"
fi

# Which template each report language uses (added once; an existing line is kept as it is).
grep -q '^JAMES_IHM_TEMPLATE_EN=' /etc/james.env || echo 'JAMES_IHM_TEMPLATE_EN=/var/lib/james/templates/ihm-en.odt' >> /etc/james.env
grep -q '^JAMES_IHM_TEMPLATE_NL=' /etc/james.env || echo 'JAMES_IHM_TEMPLATE_NL=/var/lib/james/templates/ihm-nl.odt' >> /etc/james.env
for t in ihm-en.odt ihm-nl.odt; do
  [ -f "/var/lib/james/templates/$t" ] || echo ">>> WARNING: /var/lib/james/templates/$t is missing: that report language cannot be downloaded."
done

cp james.service /etc/systemd/system/james.service
cp Caddyfile /etc/caddy/Caddyfile
mkdir -p /etc/caddy/sites /var/www/james
if [ -d /opt/james/website ]; then
  rm -rf /var/www/james/*
  cp -r /opt/james/website/. /var/www/james/
fi
if [ "${WEBSITE:-0}" = "1" ]; then
  cp website.caddy /etc/caddy/sites/website.caddy
  echo "Website enabled: james.report and www.james.report must point to this server in DNS."
else
  rm -f /etc/caddy/sites/website.caddy
fi
systemctl daemon-reload
systemctl enable james
systemctl restart caddy
if grep -q '^JAMES_USERS=' /etc/james.env; then
  systemctl restart james
  echo "James started. Check: systemctl status james"
else
  echo "James NOT started yet: JAMES_USERS is missing in /etc/james.env (the app refuses to run without a login)."
fi

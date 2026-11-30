# Hosting James on Scaleway (EU, Amsterdam)

**Why:** the whole stack stays in the EU (French provider): the server, the data and the AI (Scaleway Generative APIs).
**Only fictitious data** until RVL has signed a processing agreement (DPA), a DPIA is done and RVL and the coach approve real data.

## What runs where
- One Scaleway Instance (Ubuntu 24.04, Amsterdam (AMS 1)) with a flexible (reserved) IPv4 address.
- `app/server.py` runs as a systemd service on 127.0.0.1:8000, behind Caddy.
- Caddy serves HTTPS on `app.james.report` and gets its certificate from Let's Encrypt.
- Database and photos live in `/var/lib/james`. Settings and secrets live in `/etc/james.env` (root only, never in git).

## Steps
1. Scaleway console: create an Instance in Amsterdam (AMS 1), Ubuntu 24.04, smallest size (DEV1-S, about EUR 11 a month excl. VAT with disk and IP), with your SSH key and a public flexible IPv4. Allow inbound TCP 22, 80 and 443 in the security group.
2. TransIP DNS for `james.report`: add one record `app`, type `A`, value = the server IP. Do not change the existing `@`, `www`, MX, SPF, DKIM or DMARC records (the root name is used for mail).
3. From the repo folder on your computer (the app itself never runs on your computer):
   ```
   bash deploy/scaleway/upload.sh SERVER_IP
   ```
4. On the server: `nano /etc/james.env`, add `JAMES_USERS="Name:password;Other Name:password2"` (and later `SCW_SECRET_KEY=...` with `JAMES_AI_PROVIDER=scaleway`), then `systemctl restart james`.
5. Open `https://app.james.report`. Check `systemctl status james` and `journalctl -u james -n 50` if it does not load.

## Update the code later
Repeat step 3. Data and `/etc/james.env` are kept.

## Hand over to RVL (Rolf)
The Scaleway organisation and the domain `james.report` already belong to RVL, so a hand-over is mostly paperwork:
1. Billing: Rolf puts his own payment method on the Scaleway organisation and removes the old one (Billing in the console). Nothing on the server changes.
2. Access: Rolf changes the password of the account, or we add him and a team member as IAM users with the right permissions, and we remove personal access we no longer need.
3. Keys: create a new API key under Rolf's account, put it in `/etc/james.env` (`SCW_SECRET_KEY`), `systemctl restart james`, and delete the old key.
4. Logins: replace `JAMES_USERS` with his own names and passwords.
5. Only if the server has to move to another Scaleway account: `bash deploy/scaleway/backup.sh OLD_IP`, create the new server, run `upload.sh NEW_IP`, copy the backup back (`tar xzf` on the new server from `/`), change the `app` A record in DNS.

## Not done yet
- No back-ups (turn on Scaleway snapshots of the volume as a first step).
- IHM export needs the RVL template (`JAMES_IHM_TEMPLATE`), which is a real RVL document and is not on the server.
- One server, one process; no roles, no retention rules.
- Account owner and payment method: agree with RVL (the Scaleway organisation is on Rolf's name).

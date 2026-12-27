#!/bin/bash
# Install from a reviewed export. Never called by the web admin or automatic updates.
set -euo pipefail
cd "$(dirname "$0")"
test "$(id -u)" = 0
test -x /opt/node-v24.15.0-linux-x64/bin/node
for u in tax-build tax-agent; do
  id "$u" &>/dev/null || useradd --system --create-home --home-dir "/var/lib/$u" --shell /usr/sbin/nologin "$u"
done
install -d -m 755 /opt/tax-agent /opt/tax-agent/upstream /var/lib/tax-ops
install -d -m 700 /etc/tax-agent
install -m 644 agent.mjs job.py /opt/tax-agent/
install -m 644 upstream/{gateway.js,agent.js,store.js,package.json} /opt/tax-agent/upstream/
install -m 644 tax-agent.service tax-job@.service tax-update.timer /etc/systemd/system/
umask 077
candidate=$(mktemp)
trap 'rm -f "$candidate"' EXIT
for job in check deploy backup restart reload policies enable pause rollback webrestart dnsflush timesync journal scheduler syslog; do
  echo "tax-agent ALL=(root) NOPASSWD: /usr/bin/systemctl --no-block start tax-job@$job.service" >>"$candidate"
done
visudo -cf "$candidate"
install -m 440 "$candidate" /etc/sudoers.d/tax-agent
# The existing policy watcher imports repository modules. Do not execute these as root.
install -d -m 755 /etc/systemd/system/tax-policy-watch.service.d
install -m 644 watch.conf /etc/systemd/system/tax-policy-watch.service.d/identity.conf
state=/opt/tax-credit-agent/backend/data/policy_watch_state.json
test -e "$state" || echo '{}' >"$state"
chown www-data:www-data "$state"
install -d -m 755 /etc/systemd/system/tax-api.service.d
install -m 644 socket.conf /etc/systemd/system/tax-api.service.d/ops-socket.conf
systemctl daemon-reload
systemctl enable tax-agent.service
systemctl restart tax-agent.service
systemctl is-active tax-agent.service

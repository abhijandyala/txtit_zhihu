#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 server for Txtit. Safe to run again.
# Run as root (or with sudo) on the server:
#   BRIDGE_PUBKEY="ssh-ed25519 AAAA... you@mac" bash server_setup.sh
# If BRIDGE_PUBKEY is empty, root's own authorized_keys are copied to the bridge user.
#
# What it does:
#   - updates the system; installs Docker (official repo) + compose plugin, ufw, fail2ban, unattended-upgrades
#   - a "bridge" user (sudo, docker) that logs in with SSH keys only; password and root logins are turned off
#   - firewall: only 22 (SSH), 80 and 443 (web, 443/udp for HTTP/3)
#   - 2 GB swap, UTC clock, automatic security updates
#   - /srv/bridge/{app,backups} and a nightly database backup at 03:15 UTC
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run as root (sudo bash server_setup.sh)"; exit 1; }
export DEBIAN_FRONTEND=noninteractive
step() { echo; echo "== $* =="; }

step "system updates"
apt-get update -q
apt-get -yq upgrade
apt-get -yq install ca-certificates curl gnupg ufw fail2ban unattended-upgrades git rsync

step "bridge user (SSH keys only)"
id bridge >/dev/null 2>&1 || adduser --disabled-password --gecos "Txtit" bridge
usermod -aG sudo bridge
echo "bridge ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/90-bridge && chmod 440 /etc/sudoers.d/90-bridge
install -d -m 700 -o bridge -g bridge /home/bridge/.ssh
KEYS=/home/bridge/.ssh/authorized_keys
touch "$KEYS"
if [ -n "${BRIDGE_PUBKEY:-}" ]; then
  grep -qxF "$BRIDGE_PUBKEY" "$KEYS" || echo "$BRIDGE_PUBKEY" >> "$KEYS"
elif [ -s /root/.ssh/authorized_keys ]; then
  cat /root/.ssh/authorized_keys >> "$KEYS"; sort -u "$KEYS" -o "$KEYS"
fi
chown bridge:bridge "$KEYS"; chmod 600 "$KEYS"
[ -s "$KEYS" ] || { echo "No SSH key for the bridge user: set BRIDGE_PUBKEY and run again (password login stays on until then)"; exit 1; }

step "SSH: keys only, no root login"
cat > /etc/ssh/sshd_config.d/90-bridge.conf <<'CONF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
PubkeyAuthentication yes
CONF
sshd -t && (systemctl reload ssh 2>/dev/null || systemctl reload sshd)

step "firewall: 22, 80, 443"
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 443/udp
ufw --force enable
systemctl enable --now fail2ban

step "Docker"
if ! command -v docker >/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get -yq install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
usermod -aG docker bridge
systemctl enable --now docker
# keep container logs small
cat > /etc/docker/daemon.json <<'JSON'
{ "log-driver": "json-file", "log-opts": { "max-size": "20m", "max-file": "5" } }
JSON
systemctl restart docker

step "swap 2 GB"
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

step "UTC clock + automatic security updates"
timedatectl set-timezone UTC
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
CONF

step "/srv/bridge + nightly backup"
install -d -o bridge -g bridge /srv/bridge /srv/bridge/app /srv/bridge/backups
CRON="15 3 * * * cd /srv/bridge/app && BACKUP_DIR=/srv/bridge/backups scripts/backup.sh >> /srv/bridge/backups/backup.log 2>&1"
( crontab -u bridge -l 2>/dev/null | grep -vF "scripts/backup.sh" || true; echo "$CRON" ) | crontab -u bridge -

step "done"
echo "Log in from now on with:  ssh bridge@$(curl -fsS https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')"

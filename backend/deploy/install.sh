#!/usr/bin/env bash
# Prepares a blank Ubuntu server and starts VideoSave on it. Run as root: install.sh <commit>
# Needs /opt/videosave/.env first. Safe to run again.
set -euo pipefail
commit=$1
root=/opt/videosave
export DEBIAN_FRONTEND=noninteractive

if ! swapon --show | grep -q /swapfile; then
  fallocate -l 3G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo "/swapfile none swap sw 0 0" >>/etc/fstab
fi
# BBR keeps downloads fast on connections that lose data
echo tcp_bbr >/etc/modules-load.d/bbr.conf
printf 'net.core.default_qdisc=fq\nnet.ipv4.tcp_congestion_control=bbr\n' >/etc/sysctl.d/91-bbr.conf
modprobe tcp_bbr && sysctl -q -p /etc/sysctl.d/91-bbr.conf

apt-get -o DPkg::Lock::Timeout=600 update -q
apt-get -o DPkg::Lock::Timeout=600 install -y -q docker.io docker-compose-v2 docker-buildx git curl
systemctl enable --now docker
usermod -aG docker ubuntu

[ -d "$root/repo" ] || git clone -q https://github.com/alyankabir17/Tiktok_youtube_save.git "$root/repo"
git config --system --replace-all safe.directory "$root/repo"
git -C "$root/repo" fetch -q origin main
git -C "$root/repo" reset -q --hard "$commit"
ln -sfn "$root/.env" "$root/repo/backend/.env"
mkdir -p "$root/routes"

cd "$root/repo/backend"
export COMPOSE_PROJECT_NAME=videosave APP_COMMIT=${commit:0:7}
docker compose pull -q caddy pot-provider
docker compose build -q api
docker compose up -d
echo "$commit" >"$root/deployed"
chown -R ubuntu:ubuntu "$root"

cp deploy/videosave-update.service deploy/videosave-update.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now videosave-update.timer
echo INSTALL_DONE

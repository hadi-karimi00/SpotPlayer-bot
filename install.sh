#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if (( EUID != 0 )); then exec sudo bash ./install.sh; fi
apt-get update
apt-get install -y python3-venv ffmpeg
python3 -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ required"'
dir=/opt/spotplayer-bot
install -d -m 755 "$dir"
python3 -m venv "$dir/venv"
"$dir/venv/bin/pip" install -r requirements.txt
"$dir/venv/bin/python" -m unittest
if [[ ! -s /etc/spotplayer-bot.env ]]; then
    read -rsp 'BotFather token (hidden, paste then press Enter): ' token </dev/tty
    echo
    [[ $token =~ ^[0-9]+:[a-zA-Z0-9_-]+$ ]] || { echo "Invalid bot token" >&2; exit 1; }
    (umask 077; printf 'BOT_TOKEN=%s\n' "$token" >/etc/spotplayer-bot.env)
fi
install -m 644 main.py "$dir/main.py"
cat >/etc/systemd/system/spotplayer-bot.service <<'UNIT'
[Unit]
Description=Telegram MP4 bot
After=network-online.target
[Service]
DynamicUser=yes
EnvironmentFile=/etc/spotplayer-bot.env
WorkingDirectory=/opt/spotplayer-bot
ExecStart=/opt/spotplayer-bot/venv/bin/python -B /opt/spotplayer-bot/main.py
PrivateTmp=yes
ProtectHome=yes
ProtectSystem=strict
NoNewPrivileges=yes
Restart=on-failure
RestartSec=10
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable spotplayer-bot
systemctl restart spotplayer-bot
systemctl is-active spotplayer-bot

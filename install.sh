#!/usr/bin/env bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")"
root=$(pwd -P)
fail() { echo "$*" >&2; exit 1; }
[[ $EUID != 0 ]] || fail "Run as the desktop user, without sudo."
[[ $root =~ ^/[a-zA-Z0-9_./-]+$ ]] || fail "Choose a simple path without spaces."
for tool in uv google-chrome ffmpeg python3 systemctl loginctl; do
    command -v "$tool" >/dev/null || fail "Missing $tool. See README.md."
done
unit="$HOME/.config/systemd/user/raidanflow.service"
if [[ -e /etc/systemd/system/raidanflow.service || -e .env || -e "$unit" || -L "$unit" ]]; then
    fail "Existing deployment detected. No overwrite. See README for maintenance."
fi
systemctl --user show-environment >/dev/null || fail "Log in to a normal systemd desktop session."
read -rp 'Mesh IPv4 on this host [127.0.0.1 for local testing]: ' host
host=${host:-127.0.0.1}
python3 - "$host" <<'PY'
import ipaddress, socket, sys
ip=ipaddress.IPv4Address(sys.argv[1])
if str(ip) != '127.0.0.1' and ip not in ipaddress.ip_network('100.64.0.0/10'):
    sys.exit('Use the local Mesh address or loopback.')
with socket.socket() as s:
    s.bind((str(ip),18763))
PY
chmod 700 "$root"
mkdir -p data output logs config
chmod 700 data output logs config
uv venv --python 3.12 --allow-existing .venv
uv pip install --python .venv/bin/python -r requirements.lock
.venv/bin/python -m unittest discover -s tests
echo "Sign into your own Google Flow account, then close the login window."
export GFLOW_CLI_HOME="$root/data" GFLOW_CLI_OUTPUT_DIR="$root/output" GFLOW_CLI_TELEMETRY=0 DO_NOT_TRACK=1 GFLOW_CLI_UPDATE_CHECK=0
.venv/bin/gflow auth login --browser chrome --profile default
read -rp 'Allow paid jobs with an open budget? Type ENABLE to opt in [read-only]: ' paid
.venv/bin/python - "$host" "$paid" <<'PY'
from pathlib import Path
import json, secrets, sys, os
os.umask(0o077)
full=sys.argv[2]=='ENABLE'
if full:
    with open('config/generation-policy.json','x') as f:
        json.dump(dict(owner_approved=True,credit_limit='unlimited'),f)
with open('.env','x') as f:
    os.fchmod(f.fileno(),0o600)
    for line in Path('.env.example').read_text().splitlines():
        key=line.split('=',1)[0]
        values={'GFLOW_DAEMON_TOKEN':secrets.token_hex(48),'RAIDANFLOW_HOST':sys.argv[1],
                'GFLOW_MCP_NO_SPEND':str(int(not full))}
        print(key+'='+values[key] if key in values else line.replace('/absolute/path/to/project',str(Path.cwd())),file=f)
PY
mkdir -p "$(dirname "$unit")"
set -C
cat > "$unit" <<EOF
[Unit]
Description=RaidanFlow private MCP
StartLimitIntervalSec=0
[Service]
WorkingDirectory=$root
EnvironmentFile=$root/.env
ExecStart=$root/.venv/bin/uvicorn app.server:create_app --factory --host $host --port 18763 --no-access-log
Restart=always
RestartSec=8
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
[Install]
WantedBy=default.target
EOF
set +C
systemctl --user daemon-reload
systemctl --user enable --now raidanflow.service
loginctl enable-linger "$(id -un)" || echo 'Enable lingering as described in README for unattended boot.'
for n in {1..30}; do
    if .venv/bin/python -c 'import socket,sys; socket.create_connection((sys.argv[1],18763),1).close()' "$host" 2>/dev/null; then break; fi
    sleep 1
done
.venv/bin/python scripts/check-service.py
if [[ $host != 127.0.0.1 ]]; then
    read -rp 'Set up a new private Cloudflare MCP portal now? [y/N] ' setup
    if [[ $setup == y ]]; then .venv/bin/python scripts/setup_cloudflare.py; fi
fi

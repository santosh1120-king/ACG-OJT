#!/usr/bin/env bash
# Set up the AutoDev OS backend with Docker and HTTPS on a fresh Ubuntu 22.04/24.04 server.
#
#   sudo bash server-setup.sh <server-dns-name> <frontend-url>
#   e.g. sudo bash server-setup.sh autodev.centralindia.cloudapp.azure.com https://frontend-self-theta-21.vercel.app
#
# Contains no secrets. After it finishes, add them to /etc/autodev.env and start the service.
# Safe to run again (it updates the code and keeps /etc/autodev.env).
set -euo pipefail

HOST="${1:?Usage: sudo bash server-setup.sh <server-dns-name> <frontend-url>}"
FRONTEND="${2:?Usage: sudo bash server-setup.sh <server-dns-name> <frontend-url>}"
REPO="https://github.com/santosh1120-king/ACG-OJT.git"
APP=/opt/autodev
WORKSPACES=/srv/agent-workspaces

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y docker.io git python3-venv python3-pip caddy
systemctl enable --now docker

# A dedicated account runs the backend. Note: membership of the docker group is root-equivalent.
id autodev >/dev/null 2>&1 || useradd --system --create-home --shell /usr/sbin/nologin autodev
usermod -aG docker autodev

if [ -d "$APP/.git" ]; then
  git -C "$APP" -c safe.directory="$APP" pull --ff-only
else
  git clone "$REPO" "$APP"
fi

docker build -t acg-agent-sandbox:latest - < "$APP/Dockerfile.agent-sandbox"
python3 -m venv "$APP/backend/venv"
"$APP/backend/venv/bin/pip" install -q -r "$APP/backend/requirements.txt"

# A small demo repository the first project can point at.
mkdir -p "$WORKSPACES/demo"
if [ ! -f "$WORKSPACES/demo/calculator.py" ]; then
  printf 'def add(a, b):\n    return a + b\n' > "$WORKSPACES/demo/calculator.py"
  printf 'from calculator import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n' > "$WORKSPACES/demo/test_calculator.py"
fi
chown -R autodev:autodev "$WORKSPACES"

if [ ! -f /etc/autodev.env ]; then
  cat > /etc/autodev.env <<ENV
ENVIRONMENT=production
CORS_ORIGINS=$FRONTEND
AGENT_WORKSPACE_ROOT=$WORKSPACES
AGENT_WORKSPACE=$WORKSPACES
GEMINI_MODEL=
SUPABASE_URL=
GOOGLE_CLIENT_ID=
SUPABASE_KEY=
GEMINI_API_KEY=
JWT_SECRET_KEY=
ALLOWED_EMAILS=
ENV
fi
chmod 600 /etc/autodev.env

# --no-access-log: WebSocket URLs carry the session token, so request URLs must not be logged.
cat > /etc/systemd/system/autodev.service <<UNIT
[Unit]
Description=AutoDev OS backend
After=network-online.target docker.service
Requires=docker.service

[Service]
User=autodev
WorkingDirectory=$APP/backend
EnvironmentFile=/etc/autodev.env
ExecStart=$APP/backend/venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --no-access-log
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT

# Caddy obtains and renews the HTTPS certificate automatically.
cat > /etc/caddy/Caddyfile <<CADDY
$HOST {
    reverse_proxy 127.0.0.1:8000
}
CADDY

systemctl daemon-reload
systemctl enable autodev
systemctl restart caddy

echo
echo "Setup finished. Next:"
echo "  1. sudo nano /etc/autodev.env      (fill in the empty values)"
echo "  2. sudo systemctl restart autodev"
echo "  3. curl https://$HOST/health"

#!/usr/bin/env bash
# Run only from a reviewed, fixed Git commit. Never invoked by the project MCP.
set -euo pipefail
umask 077
base=/opt/docker/enova
source_repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
revision=$(git -C "$source_repo" rev-parse HEAD)
if [ "$(id -u)" != 0 ]; then
  echo 'Bitte diesen einmaligen Einrichtungsschritt als root ausführen.' >&2
  exit 1
fi
if [ -e "$base" ] || [ -L "$base" ]; then
  echo "$base existiert bereits; keine bestehenden Dateien überschrieben." >&2
  exit 1
fi
if [ -n "$(git -C "$source_repo" status --porcelain)" ]; then
  echo 'Quellcheckout ist verändert; zuerst festen Commit prüfen.' >&2
  exit 1
fi
docker compose version >/dev/null
engine_version=$(docker version --format '{{.Server.Version}}')
engine_major=${engine_version%%.*}
if ! [[ "$engine_major" =~ ^[0-9]+$ ]] || [ "$engine_major" -lt 28 ]; then
  echo 'Docker Engine >=28 ist für das isolierte Projektnetz erforderlich.' >&2
  exit 1
fi
install -d -m 0755 "$base" "$base/control"
install -d -m 0700 "$base/app"
install -d -m 0700 "$base/secrets" "$base/state"
git clone --bare --no-hardlinks -- "$source_repo" "$base/github.git"
chmod 0700 "$base/github.git"
git --git-dir="$base/github.git" remote set-url origin https://github.com/BiboXXX/eNoVa-Webeditor.git
install -d -m 0750 -o 10000 -g 10000 "$base/jobs"
git clone --no-hardlinks -- "$source_repo" "$base/workspace"
git -C "$base/workspace" checkout --detach "$revision"
git -C "$base/workspace" remote set-url origin https://github.com/BiboXXX/eNoVa-Webeditor.git
git -C "$base/workspace" switch -c picard-development
for file in Dockerfile .dockerignore requirements.txt jobs.py server.py egress.py ops_client.py compose.yaml deploy.py enable-updates.sh enova-update.service enova-update.timer; do
  install -m 0644 "$source_repo/infra/picard/$file" "$base/control/$file"
done
install -m 0644 "$source_repo/compose.yaml" "$base/app/compose.yaml"
install -m 0600 "$source_repo/.env.example" "$base/app/.env"
install -m 0644 "$source_repo/infra/traefik/enova.yml" "$base/control/traefik-enova.yml"
install -d -m 0700 "$base/workspace/.home"
chown -R 10000:10000 "$base/workspace"
chmod 0750 "$base/workspace"
printf '%s\n' "$revision" > "$base/control/source-commit"
printf '%s\n' \
  'CONTROL_PLANE_TUNNEL_ID=REPLACE_WITH_NEW_PROJECT_TUNNEL_ID' \
  'CONTROL_PLANE_API_KEY=REPLACE_WITH_PROJECT_RUNTIME_KEY' > "$base/secrets/tunnel.env"
echo "Vorbereitet: $base aus $revision. Noch keine Container gestartet."
echo 'Zuerst app/.env bearbeiten und den ersten geprüften Image-Start ausführen.'
echo 'Für den optionalen KI-Zugang secrets/tunnel.env mit eigenen Tunnel-Zugangsdaten befüllen.'
echo 'Anschließend die Start- und Abnahmebefehle in infra/picard/README.md ausführen.'

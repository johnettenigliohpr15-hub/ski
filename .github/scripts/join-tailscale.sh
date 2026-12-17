#!/usr/bin/env bash
set -euo pipefail
[[ -n "${TAILSCALE_AUTHKEY:-}" ]] || { echo 'TAILSCALE_AUTHKEY is missing'; exit 1; }

# Use the official signed package repository and a system service. The upstream
# CI action has an unconditional logout post-action, even for an online node.
. /etc/os-release
[[ "$ID" == ubuntu && "$VERSION_CODENAME" =~ ^[a-z]+$ ]] || { echo 'Unsupported runner OS'; exit 1; }
sudo install -d -m 755 /usr/share/keyrings
curl --fail --silent --show-error --retry 3 --connect-timeout 15 --max-time 60 \
  "https://pkgs.tailscale.com/stable/ubuntu/$VERSION_CODENAME.noarmor.gpg" \
  | sudo tee /usr/share/keyrings/tailscale-archive-keyring.gpg >/dev/null
curl --fail --silent --show-error --retry 3 --connect-timeout 15 --max-time 60 \
  "https://pkgs.tailscale.com/stable/ubuntu/$VERSION_CODENAME.tailscale-keyring.list" \
  | sudo tee /etc/apt/sources.list.d/tailscale.list >/dev/null
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends tailscale
sudo systemctl enable --now tailscaled

auth_file="$(mktemp "$RUNNER_TEMP/tailscale-auth.XXXXXX")"
trap 'rm -f -- "$auth_file"' EXIT
chmod 600 "$auth_file"
printf '%s' "$TAILSCALE_AUTHKEY" > "$auth_file"
sudo tailscale up --auth-key="file:$auth_file" --hostname=ski \
  --advertise-exit-node --accept-dns=false --timeout=120s
echo 'Tailscale started; no automatic logout or service-stop hook is installed.'

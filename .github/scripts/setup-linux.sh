#!/usr/bin/env bash
set -euo pipefail

[[ "$(id -un)" == runner ]] || { echo 'Unexpected runner account'; exit 1; }
[[ "${SSH_PUBLIC_KEY:-}" =~ ^(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp256)[[:space:]] ]] || { echo 'Set SSH_PUBLIC_KEY to a valid public key'; exit 1; }
[[ "$SSH_PUBLIC_KEY" != *$'\n'* && "$SSH_PUBLIC_KEY" != *$'\r'* ]] || { echo 'SSH_PUBLIC_KEY must contain one line'; exit 1; }

if [[ ! -x /usr/sbin/sshd ]]; then
  sudo apt-get update -qq
  sudo apt-get install -y --no-install-recommends openssh-server
fi
ip="$(tailscale ip -4)"
[[ "$ip" =~ ^100\.[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo 'No Tailscale IPv4 address'; exit 1; }

chmod go-w "$HOME"
install -d -m 700 "$HOME/.ssh"
printf '%s\n' "$SSH_PUBLIC_KEY" > "$HOME/.ssh/authorized_keys"
chmod 600 "$HOME/.ssh/authorized_keys"
ssh-keygen -lf "$HOME/.ssh/authorized_keys" >/dev/null
sudo usermod -p "$(openssl rand -base64 48 | openssl passwd -6 -stdin)" runner
sudo ssh-keygen -A
sudo install -d -m 755 /run/sshd

sudo tee /etc/ssh/sshd_config.workflow >/dev/null <<EOF
Port 22
AddressFamily inet
ListenAddress $ip
HostKey /etc/ssh/ssh_host_ed25519_key
AuthorizedKeysFile .ssh/authorized_keys
PubkeyAuthentication yes
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
AllowUsers runner
UsePAM yes
Subsystem sftp internal-sftp
EOF
sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config.workflow
sudo install -d -m 755 /etc/systemd/system/ssh.service.d
sudo tee /etc/systemd/system/ssh.service.d/10-workflow.conf >/dev/null <<'EOF'
[Service]
ExecStart=
ExecStart=/usr/sbin/sshd -D -e -f /etc/ssh/sshd_config.workflow
EOF
sudo systemctl disable --now ssh.socket 2>/dev/null || true
sudo systemctl daemon-reload
sudo systemctl enable ssh
sudo systemctl restart ssh
sudo systemctl is-active --quiet ssh
python3 .github/scripts/manage-linux.py

echo "SSH ready: runner@$ip (device ski)"
{
  echo '### Linux SSH'
  echo "- Device: ski"
  echo "- SSH: runner@$ip"
  echo '- Authentication: SSH public key'
  echo '- Host key: available in linux-connection-info artifact'
} >> "$GITHUB_STEP_SUMMARY"

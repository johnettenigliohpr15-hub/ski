#!/usr/bin/env bash
set -euo pipefail
deadline=$((SESSION_JOB_STARTED_AT + 358 * 60))
previous_state=''
while (( $(date +%s) < deadline )); do
  state="$(python3 .github/scripts/tailscale_health.py)"
  if [[ "$state" != "$previous_state" ]]; then
    echo "$(date -u +%FT%TZ) Tailscale device state: $state; no logout requested."
    if [[ "$state" != online ]]; then
      echo '::warning::Device is offline or status is unknown; retaining registration and waiting for Tailscale to reconnect.'
    fi
    previous_state="$state"
  fi
  sudo systemctl is-active --quiet ssh
  remaining=$((deadline - $(date +%s)))
  (( remaining > 0 )) || break
  sleep_for=30
  (( remaining < sleep_for )) && sleep_for=$remaining
  sleep "$sleep_for"
done
if [[ "${AUTO_RESTART:-false}" == true ]]; then
  gh workflow run linux.yml --repo "$GH_REPO" --ref "$GH_REF" -f auto_restart=true
  echo 'Next Linux session requested; it starts after this session finishes.'
fi

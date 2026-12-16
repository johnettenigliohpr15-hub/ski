#!/usr/bin/env bash
set -euo pipefail
deadline=$((SESSION_JOB_STARTED_AT + 358 * 60))
while (( $(date +%s) < deadline )); do
  tailscale status --json | python3 -c 'import json,sys; s=json.load(sys.stdin); assert s["BackendState"]=="Running" and s["Self"].get("Online"), "Tailscale is offline"'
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

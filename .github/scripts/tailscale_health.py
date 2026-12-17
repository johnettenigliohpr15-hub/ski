"""Conservative device checks: online or unknown devices must be preserved."""
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.request

OFFLINE_GRACE_SECONDS = 180


def api(method, path, body=None):
    credential = os.environ.get("TS_API_KEY", "")
    if not credential:
        raise RuntimeError("TS_API_KEY is missing")
    authorization = base64.b64encode((credential + ":").encode()).decode()
    request = urllib.request.Request(
        "https://api.tailscale.com/api/v2" + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={"Authorization": "Basic " + authorization, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = response.read()
            return json.loads(data) if data else {}
    except urllib.error.HTTPError as error:
        raise RuntimeError("Tailscale API HTTP %d" % error.code) from None
    except (OSError, ValueError):
        raise RuntimeError("Tailscale API status unavailable") from None


def confirmed_offline(device, now=None):
    """An explicit false plus a stale timestamp is required; unknown is safe."""
    if device.get("connectedToControl") is not False:
        return False
    try:
        seen = datetime.fromisoformat(device["lastSeen"].replace("Z", "+00:00"))
        if seen.tzinfo is None:
            return False
        age = ((now or datetime.now(timezone.utc)) - seen).total_seconds()
        return age >= OFFLINE_GRACE_SECONDS
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def device_state(status, device=None, now=None):
    own = status.get("Self") or {}
    if status.get("BackendState") == "Running" and own.get("Online") is True:
        return "online"
    if not device or own.get("ID") not in (device.get("nodeId"), device.get("id")):
        return "unknown"
    if device.get("connectedToControl") is True:
        return "online"
    # Missing/malformed local status never counts as proof of being offline.
    if own.get("Online") is False and confirmed_offline(device, now):
        return "offline"
    return "unknown"


def current_state():
    try:
        status = json.loads(subprocess.check_output(
            ["tailscale", "status", "--json"], timeout=15, stderr=subprocess.DEVNULL
        ))
    except (OSError, ValueError, subprocess.SubprocessError):
        return "unknown"
    state = device_state(status)
    if state == "online":
        return state
    try:
        meta = json.loads((Path(os.environ["RUNNER_TEMP"]) / "linux-connection.json").read_text())
        if str(meta["runId"]) != os.environ["GITHUB_RUN_ID"]:
            return "unknown"
        device = api("GET", "/device/" + meta["deviceId"] + "?fields=all")
        return device_state(status, device)
    except (OSError, KeyError, ValueError, RuntimeError):
        return "unknown"


if __name__ == "__main__":
    print(current_state())

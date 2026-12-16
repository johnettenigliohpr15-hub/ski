"""Manage only this Linux node and older offline Linux nodes named ski."""
import base64
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.request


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
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read()
            return json.loads(data) if data else {}
    except urllib.error.HTTPError as error:
        raise RuntimeError("Tailscale API HTTP %d for %s" % (error.code, path)) from None


def main():
    status = json.loads(subprocess.check_output(["tailscale", "status", "--json"]))
    current = status["Self"]
    if status["BackendState"] != "Running" or not current.get("Online"):
        raise RuntimeError("Current node is not online")
    devices = api("GET", "/tailnet/-/devices?fields=all")["devices"]
    matches = [d for d in devices if current["ID"] in (d.get("nodeId"), d.get("id"))]
    if len(matches) != 1 or matches[0].get("os") != "linux":
        raise RuntimeError("Cannot uniquely identify this Linux device")
    device = matches[0]
    device_id = device["id"]
    for candidate in devices:
        same_name = candidate.get("hostname") == "ski" or candidate.get("name", "").split(".")[0] == "ski"
        if candidate["id"] != device_id and candidate.get("os") == "linux" and same_name:
            if candidate.get("connectedToControl") is not False:
                continue
            latest = api("GET", "/device/" + candidate["id"] + "?fields=all")
            if latest.get("connectedToControl") is False:
                api("DELETE", "/device/" + candidate["id"])
    api("POST", "/device/" + device_id + "/key", {"keyExpiryDisabled": True})
    if device.get("name", "").split(".")[0] != "ski":
        api("POST", "/device/" + device_id + "/name", {"name": "ski"})
    verified = api("GET", "/device/" + device_id + "?fields=all")
    if verified.get("keyExpiryDisabled") is not True:
        raise RuntimeError("Device key expiry was not disabled")
    if verified.get("name", "").split(".")[0] != "ski":
        raise RuntimeError("Canonical device name did not become ski")
    public_key = Path("/etc/ssh/ssh_host_ed25519_key.pub").read_text().strip().split()
    if len(public_key) < 2 or public_key[0] != "ssh-ed25519":
        raise RuntimeError("SSH host public key is missing")
    ipv4 = next(a for a in current["TailscaleIPs"] if ":" not in a)
    metadata = {
        "runId": os.environ["GITHUB_RUN_ID"],
        "nodeId": current["ID"],
        "deviceId": device_id,
        "hostname": "ski",
        "address": ipv4,
        "username": "runner",
        "keyExpiryDisabled": True,
        "knownHosts": ipv4 + " " + public_key[0] + " " + public_key[1],
    }
    destination = Path(os.environ["RUNNER_TEMP"]) / "linux-connection.json"
    destination.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print("Device ski verified; key expiry disabled; connection information saved")


if __name__ == "__main__":
    main()

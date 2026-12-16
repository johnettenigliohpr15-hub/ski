# ski

Deployment status: Linux configuration scripts are committed. Publishing `.github/workflows/linux.yml` is blocked by the supplied token's Workflows write permission. No Linux session has started yet.

Linux SSH access over Tailscale. This repository contains only the Linux workflow and its setup scripts.

- Start **Linux SSH** from the Actions page.
- Tailscale device name: `ski`; SSH account: `runner`.
- SSH accepts public keys and listens only on the Tailscale IPv4 address.
- IPv4 and IPv6 forwarding are enabled; the node advertises exit routes. Route approval and successful internet forwarding are separate checks.
- The Tailscale device key is set not to expire. Older offline Linux devices with the exact name `ski` are removed; online devices and Windows devices are preserved.
- The job has a 360-minute limit. It finishes its session about 358 minutes after the first step, allowing time for cleanup. Setup time is included.
- `auto_restart` defaults to true: another run is queued when the session ends. Manual cancellation or a failed setup does not automatically start another run.
- Read the `linux-connection-info` artifact for the current address and SSH host public key.

Required repository Secrets:

| Name | Purpose |
| --- | --- |
| `TAILSCALE_AUTHKEY` | Register the Linux device |
| `TS_API_KEY` | Manage this device's name and expiry |
| `SSH_PUBLIC_KEY` | Authorize your SSH client |

Secret values and SSH private keys are never committed. The hostname, scripts and session connection metadata can be visible in this public repository's Actions pages.

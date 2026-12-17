# ski

Linux SSH access over Tailscale. This repository contains only the Linux workflow and its setup scripts.

- Start **Linux SSH** from the Actions page.
- Tailscale device name: `ski`; SSH account: `root`.
- SSH accepts the configured public key or root password and listens only on the Tailscale IPv4 address.
- IPv4 and IPv6 forwarding are enabled; the node advertises exit routes. Route approval and successful internet forwarding are separate checks.
- The Tailscale device key is set not to expire. Older Linux devices with the exact name `ski` are removed only if two API reads both confirm disconnection and a last-seen time at least three minutes old. Online, recently seen, unknown and Windows devices are preserved.
- Device status is checked every 30 seconds. A temporary offline/unknown result no longer aborts the session or triggers logout; the Tailscale daemon can reconnect. The workflow never explicitly logs out or stops an online node.
- Tailscale is installed from its official signed Ubuntu repository and runs as a system service, without the CI action's unconditional logout post-action. A GitHub-hosted VM is still reclaimed when its job ends; this does not keep a machine online beyond the job lifetime. Ephemeral devices may then disappear automatically from Tailscale.
- The job has a 360-minute limit. It finishes its session about 358 minutes after the first step, allowing time for cleanup. Setup time is included.
- `auto_restart` defaults to true: another run is queued when the session ends. Manual cancellation or a failed setup does not automatically start another run.
- Read the `linux-connection-info` artifact for the current address and SSH host public key.

Required repository Secrets:

| Name | Purpose |
| --- | --- |
| `TAILSCALE_AUTHKEY` | Register the Linux device |
| `TS_API_KEY` | Manage this device's name and expiry |
| `SSH_PUBLIC_KEY` | Authorize your SSH client |
| `SSH_ROOT_PASSWORD` | Set the root login password |

Secret values and SSH private keys are never committed. The hostname, scripts and session connection metadata can be visible in this public repository's Actions pages.

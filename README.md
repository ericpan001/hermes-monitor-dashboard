# Hermes Monitor Dashboard

[繁體中文說明](README.zh-TW.md)

A lightweight, self-hosted dashboard for monitoring a **macOS host** and a local [Hermes Agent](https://github.com/NousResearch/hermes-agent) runtime.

> **Privacy note** — this dashboard can expose host metrics, local IP addresses, Hermes session metadata, model usage, and gateway status. Keep it private. Do not publish it on the internet without HTTPS and authentication.

## What it shows

- **macOS host metrics:** CPU, memory, disk usage, thermal status, top processes, and local IPs.
- **Hermes status:** installed version, default provider/model, gateway state, connected platforms, and Hermes processes.
- **Usage data:** token totals for 24 hours / 7 days / 30 days, per-model usage, recent sessions, and 24-hour / 30-day charts.
- **Security:** optional HTTP Basic Authentication via environment variables.

## Requirements

- macOS (the host-metric commands are macOS-specific)
- Python 3.9+ (standard library only; no `pip install` required)
- A local Hermes Agent installation if you want Hermes-specific status and usage data
- Optional: a reverse proxy or tunnel that provides HTTPS when accessing it remotely

## Quick start

```bash
git clone https://github.com/ericpan001/hermes-monitor-dashboard.git
cd hermes-monitor-dashboard
cp .env.example .env.dashboard
```

Edit `.env.dashboard` and use a **long, unique password**:

```dotenv
DASHBOARD_BASIC_AUTH_USER=dashboard
DASHBOARD_BASIC_AUTH_PASS=replace-with-a-long-random-password
DASHBOARD_PUBLIC_BASE_URL=https://dash.example.com
DASHBOARD_LAUNCHD_LABEL=com.example.hermes-monitor-dashboard
```

Start the dashboard:

```bash
bash ./start-dashboard.sh
```

Then open <http://127.0.0.1:8765>.

### Verify locally

```bash
curl -i http://127.0.0.1:8765/health
```

A healthy response is `HTTP/1.0 200 OK` with body `ok`.

> `/health` is intentionally unauthenticated for reverse-proxy/tunnel health checks. The dashboard UI and `/api/status` require Basic Auth when both Basic Auth environment variables are set.

## Configure Hermes location

By default the dashboard reads Hermes data from `~/.hermes/`. For another Hermes profile/home, set `HERMES_HOME` before starting the app or add it to `.env.dashboard`:

```dotenv
HERMES_HOME=/path/to/hermes-home
```

The dashboard reads, but does not modify:

- `state.db` — session and token history
- `config.yaml` — default provider/model
- `gateway_state.json` — gateway/platform state

## Run as a macOS LaunchAgent

1. Copy the template:

   ```bash
   cp examples/com.example.hermes-monitor-dashboard.plist \
     "$HOME/Library/LaunchAgents/com.example.hermes-monitor-dashboard.plist"
   ```

2. Edit the copied plist. Replace both occurrences of `__PROJECT_DIR__` with the absolute path to this cloned repository, for example `/Users/your-name/hermes-monitor-dashboard`.

3. Load it (replace the label if you changed it):

   ```bash
   launchctl bootstrap "gui/$(id -u)" \
     "$HOME/Library/LaunchAgents/com.example.hermes-monitor-dashboard.plist"
   ```

4. Confirm it is running:

   ```bash
   launchctl print "gui/$(id -u)/com.example.hermes-monitor-dashboard"
   ```

The supplied helper scripts use the label in `DASHBOARD_LAUNCHD_LABEL`:

```bash
./status-dashboard.sh
./restart-dashboard.sh
./log-dashboard.sh
```

## Remote access: security checklist

If you expose the dashboard through Cloudflare Tunnel, Tailscale, or a reverse proxy:

- Keep `DASHBOARD_BASIC_AUTH_USER` and `DASHBOARD_BASIC_AUTH_PASS` set.
- Terminate TLS/HTTPS at the tunnel or proxy.
- Do **not** commit `.env.dashboard`, tunnel credentials, logs, or generated launchd plists.
- Restrict the remote endpoint with an access policy when possible.
- Treat `/api/status` as sensitive: it includes operational metadata and session usage.

## Project layout

```text
app.py                         Python HTTP server and status API
static/index.html              Dashboard page
static/app.js                  Rendering and history charts
static/styles.css              Dashboard styling
.env.example                   Safe configuration template
start-dashboard.sh             Start script
status-dashboard.sh            Service and health check helper
restart-dashboard.sh           LaunchAgent restart helper
log-dashboard.sh               Local log viewer
examples/*.plist               Portable LaunchAgent template
```

## Development checks

```bash
python3 -m py_compile app.py
bash -n start-dashboard.sh status-dashboard.sh restart-dashboard.sh log-dashboard.sh
```

## License

This repository is provided as-is. Hermes Agent itself is maintained by [Nous Research](https://github.com/NousResearch/hermes-agent).

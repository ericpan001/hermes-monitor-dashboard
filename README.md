# Hermes Monitor Dashboard

A lightweight web dashboard for monitoring a macOS host and Hermes Agent runtime status.

## Features

- macOS host metrics
  - CPU usage
  - memory usage
  - disk usage
  - top processes
- Hermes Agent status
  - Hermes version
  - default model / provider
  - gateway state and connected platforms
  - Hermes-related processes
  - token summaries for 24h / 7d / 30d
  - model usage breakdown
  - recent session list
  - raw `hermes status --all` output
- History charts
  - last 30 days token trend
  - last 24 hours token trend
- Security
  - Basic Auth support via environment variables

## Quick start

### 1. Configure environment

Copy the example file and edit it for your environment:

```bash
cp .env.example .env.dashboard
```

Example variables:

```bash
DASHBOARD_BASIC_AUTH_USER=dashboard
DASHBOARD_BASIC_AUTH_PASS=change-me
DASHBOARD_PUBLIC_BASE_URL=https://dash.example.com
DASHBOARD_LAUNCHD_LABEL=com.example.hermes-monitor-dashboard
```

### 2. Start manually

```bash
bash ./start-dashboard.sh
```

### 3. Optional launchd autostart (macOS)

Create a LaunchAgent that points to `start-dashboard.sh`.

## Operations helpers

### Status

```bash
./status-dashboard.sh
```

### Restart

```bash
./restart-dashboard.sh
```

### Logs

```bash
./log-dashboard.sh
```

## URLs

- local: <http://127.0.0.1:8765>
- public: set `DASHBOARD_PUBLIC_BASE_URL` in `.env.dashboard`

## Project files

- `app.py` — backend API + static file serving
- `static/index.html` — main frontend page
- `static/app.js` — frontend rendering + history charts
- `static/styles.css` — styling
- `.env.example` — example environment variables
- `start-dashboard.sh` — launch script
- `status-dashboard.sh` — service status helper
- `restart-dashboard.sh` — one-command restart helper
- `log-dashboard.sh` — log viewer helper

## Notes

- `.env.dashboard`, runtime logs, and Python cache files are ignored by `.gitignore`.
- Public deployment details (domain, auth, tunnel config, launchd plist path) are intentionally left out of the repo and should be configured per machine.

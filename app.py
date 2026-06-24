#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import json
import os
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
HERMES_HOME = Path(os.environ.get("HERMES_HOME", str(Path.home() / ".hermes"))).expanduser()
STATE_DB = HERMES_HOME / "state.db"
CONFIG_PATH = HERMES_HOME / "config.yaml"
GATEWAY_STATE_PATH = HERMES_HOME / "gateway_state.json"
DEFAULT_PORT = 8765
AUTH_USER = os.environ.get("DASHBOARD_BASIC_AUTH_USER", "")
AUTH_PASS = os.environ.get("DASHBOARD_BASIC_AUTH_PASS", "")
PUBLIC_BASE_URL = os.environ.get("DASHBOARD_PUBLIC_BASE_URL", "https://dash.example.com")


def run_cmd(command: list[str], timeout: int = 15) -> str:
    try:
        proc = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return (proc.stdout or proc.stderr or "").strip()
    except Exception as exc:
        return f"ERROR: {exc}"


def run_shell(command: str, timeout: int = 15) -> str:
    try:
        proc = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return (proc.stdout or proc.stderr or "").strip()
    except Exception as exc:
        return f"ERROR: {exc}"


def safe_read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def now_ts() -> float:
    return time.time()


def iso_from_ts(ts: float | int | None) -> str | None:
    if not ts:
        return None
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).astimezone().isoformat()
    except Exception:
        return None


def human_bytes(num: float) -> str:
    step = 1024.0
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    value = float(num)
    for unit in units:
        if abs(value) < step or unit == units[-1]:
            return f"{value:.1f} {unit}"
        value /= step
    return f"{num} B"


def local_ips() -> list[str]:
    candidates: set[str] = set()
    try:
        host = socket.gethostname()
        for info in socket.getaddrinfo(host, None, family=socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127."):
                candidates.add(ip)
    except Exception:
        pass

    for cmd in (["ipconfig", "getifaddr", "en0"], ["ipconfig", "getifaddr", "en1"]):
        output = run_cmd(cmd)
        if output and not output.startswith("ERROR"):
            candidates.add(output.strip())
    return sorted(candidates)


def parse_meminfo_macos() -> dict[str, Any]:
    vm = run_cmd(["vm_stat"])
    memsize_raw = run_cmd(["sysctl", "-n", "hw.memsize"])
    page_size = 4096
    pages: dict[str, int] = {}

    for line in vm.splitlines():
        if "page size of" in line:
            try:
                page_size = int(line.split("page size of", 1)[1].split("bytes", 1)[0].strip())
            except Exception:
                page_size = 4096
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip().rstrip(".")
        try:
            pages[key.strip()] = int(value.replace(".", ""))
        except ValueError:
            continue

    total = int(memsize_raw) if memsize_raw.isdigit() else 0
    free = (pages.get("Pages free", 0) + pages.get("Pages speculative", 0)) * page_size
    inactive = pages.get("Pages inactive", 0) * page_size
    active = pages.get("Pages active", 0) * page_size
    wired = pages.get("Pages wired down", 0) * page_size
    compressed = pages.get("Pages occupied by compressor", 0) * page_size
    used = max(total - free, 0) if total else active + wired + compressed
    percent = round((used / total) * 100, 1) if total else 0.0

    return {
        "total": total,
        "used": used,
        "free": free,
        "inactive": inactive,
        "active": active,
        "wired": wired,
        "compressed": compressed,
        "used_percent": percent,
        "summary": {
            "total": human_bytes(total),
            "used": human_bytes(used),
            "free": human_bytes(free),
            "inactive": human_bytes(inactive),
            "active": human_bytes(active),
            "wired": human_bytes(wired),
            "compressed": human_bytes(compressed),
        },
    }


def parse_cpu_status_macos() -> dict[str, Any]:
    top_output = run_cmd(["top", "-l", "1", "-n", "0"])
    usage_line = next((line for line in top_output.splitlines() if line.startswith("CPU usage:")), "")
    load_avg_line = next((line for line in top_output.splitlines() if "Load Avg:" in line), "")
    thermal_raw = run_shell("pmset -g therm 2>/dev/null || true")

    user = system = idle = nice = 0.0
    if usage_line:
        parts = usage_line.replace("CPU usage:", "").split(",")
        for part in parts:
            text = part.strip()
            try:
                val = float(text.split("%", 1)[0].strip())
            except Exception:
                continue
            if "user" in text:
                user = val
            elif "sys" in text:
                system = val
            elif "idle" in text:
                idle = val
            elif "nice" in text:
                nice = val

    load_averages: list[float] = []
    if load_avg_line and "Load Avg:" in load_avg_line:
        try:
            tail = load_avg_line.split("Load Avg:", 1)[1].split("CPU usage:", 1)[0].strip()
            load_averages = [float(x) for x in tail.split()[:3]]
        except Exception:
            load_averages = []

    return {
        "user_percent": user,
        "system_percent": system,
        "idle_percent": idle,
        "nice_percent": nice,
        "busy_percent": round(user + system + nice, 1),
        "load_average": load_averages,
        "thermal": thermal_raw.strip(),
        "summary": usage_line or "CPU status unavailable",
    }


def parse_disk_usage() -> dict[str, Any]:
    usage = shutil.disk_usage("/")
    used = usage.total - usage.free
    percent = round((used / usage.total) * 100, 1) if usage.total else 0.0
    df_root = run_cmd(["df", "-h", "/"])
    return {
        "total": usage.total,
        "used": used,
        "free": usage.free,
        "used_percent": percent,
        "summary": {
            "total": human_bytes(usage.total),
            "used": human_bytes(used),
            "free": human_bytes(usage.free),
        },
        "df": df_root,
    }


def parse_process_table(limit: int = 15) -> list[dict[str, Any]]:
    output = run_shell(
        f"ps -arcwwwxo pid,%cpu,%mem,rss,command | head -n {limit + 1}",
        timeout=10,
    )
    rows: list[dict[str, Any]] = []
    lines = [line for line in output.splitlines() if line.strip()]
    for line in lines[1:]:
        parts = line.split(None, 4)
        if len(parts) < 5:
            continue
        pid, cpu, mem, rss, command = parts
        try:
            rows.append(
                {
                    "pid": int(pid),
                    "ppid": None,
                    "user": None,
                    "command": command,
                    "cpu_percent": float(cpu),
                    "mem_percent": float(mem),
                    "rss_bytes": int(rss) * 1024,
                    "rss_human": human_bytes(int(rss) * 1024),
                    "state": None,
                    "started": None,
                    "cpu_time": None,
                }
            )
        except ValueError:
            continue
    return rows


def parse_hermes_processes() -> list[dict[str, Any]]:
    output = run_shell(
        "ps -axo pid,ppid,%cpu,%mem,command | egrep 'hermes|python.*hermes' | egrep -v 'egrep|hermes-monitor-dashboard'",
        timeout=10,
    )
    results: list[dict[str, Any]] = []
    for line in output.splitlines():
        parts = line.split(None, 4)
        if len(parts) < 5:
            continue
        pid, ppid, cpu, mem, command = parts
        try:
            results.append(
                {
                    "pid": int(pid),
                    "ppid": int(ppid),
                    "cpu_percent": float(cpu),
                    "mem_percent": float(mem),
                    "command": command,
                }
            )
        except ValueError:
            continue
    return results


def parse_hermes_version() -> dict[str, str]:
    output = run_cmd(["hermes", "--version"])
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    headline = lines[0] if lines else output
    return {
        "raw": output,
        "headline": headline,
    }


def parse_hermes_doctor_status() -> dict[str, Any]:
    output = run_cmd(["hermes", "status", "--all"], timeout=30)
    return {"raw": output}


def parse_hermes_config() -> dict[str, Any]:
    default_model = "unknown"
    provider = "unknown"
    if CONFIG_PATH.exists():
        current_section = None
        for raw_line in CONFIG_PATH.read_text().splitlines():
            line = raw_line.rstrip()
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line.startswith(" ") and line.endswith(":"):
                current_section = line[:-1].strip()
                continue
            if current_section == "model":
                stripped = line.strip()
                if stripped.startswith("default:"):
                    default_model = stripped.split(":", 1)[1].strip().strip("'\"")
                elif stripped.startswith("provider:"):
                    provider = stripped.split(":", 1)[1].strip().strip("'\"")
    return {
        "default_model": default_model,
        "provider": provider,
        "path": str(CONFIG_PATH),
    }


def parse_gateway_state() -> dict[str, Any]:
    state = safe_read_json(GATEWAY_STATE_PATH) if GATEWAY_STATE_PATH.exists() else {}
    platforms = state.get("platforms", {}) if isinstance(state, dict) else {}
    counts = Counter(platform.get("state", "unknown") for platform in platforms.values())
    return {
        "raw": state,
        "platform_counts": dict(counts),
        "platforms": platforms,
        "active_agents": state.get("active_agents", 0) if isinstance(state, dict) else 0,
        "gateway_state": state.get("gateway_state", "unknown") if isinstance(state, dict) else "unknown",
        "pid": state.get("pid") if isinstance(state, dict) else None,
        "updated_at": state.get("updated_at") if isinstance(state, dict) else None,
    }


def build_chart_series(rows: list[sqlite3.Row], label_key: str) -> list[dict[str, Any]]:
    series = []
    for row in rows:
        item = dict(row)
        series.append(
            {
                "label": item[label_key],
                "input_tokens": item.get("input_tokens", 0),
                "output_tokens": item.get("output_tokens", 0),
                "total_tokens": item.get("total_tokens", 0),
                "sessions": item.get("sessions", 0),
            }
        )
    return series


def query_sessions() -> dict[str, Any]:
    if not STATE_DB.exists():
        return {
            "exists": False,
            "recent_sessions": [],
            "token_totals": {},
            "models": [],
            "active_sessions": 0,
            "sources": [],
            "history": {"daily": [], "hourly": []},
        }

    conn = sqlite3.connect(STATE_DB)
    conn.row_factory = sqlite3.Row
    try:
        active_sessions = conn.execute("select count(*) as n from sessions where ended_at is null").fetchone()["n"]

        recent_rows = conn.execute(
            """
            select id, source, model, title, input_tokens, output_tokens,
                   cache_read_tokens, cache_write_tokens, reasoning_tokens,
                   estimated_cost_usd, started_at, ended_at, message_count, tool_call_count
            from sessions
            order by started_at desc
            limit 12
            """
        ).fetchall()

        windows = {
            "24h": now_ts() - 86400,
            "7d": now_ts() - 7 * 86400,
            "30d": now_ts() - 30 * 86400,
        }
        token_totals: dict[str, Any] = {}
        for label, threshold in windows.items():
            row = conn.execute(
                """
                select count(*) as sessions,
                       coalesce(sum(input_tokens),0) as input_tokens,
                       coalesce(sum(output_tokens),0) as output_tokens,
                       coalesce(sum(cache_read_tokens),0) as cache_read_tokens,
                       coalesce(sum(cache_write_tokens),0) as cache_write_tokens,
                       coalesce(sum(reasoning_tokens),0) as reasoning_tokens,
                       coalesce(sum(estimated_cost_usd),0) as estimated_cost_usd
                from sessions
                where started_at >= ?
                """,
                (threshold,),
            ).fetchone()
            token_totals[label] = dict(row)
            token_totals[label]["total_tokens"] = row["input_tokens"] + row["output_tokens"]

        model_rows = conn.execute(
            """
            select model,
                   count(*) as sessions,
                   coalesce(sum(input_tokens),0) as input_tokens,
                   coalesce(sum(output_tokens),0) as output_tokens,
                   coalesce(sum(input_tokens + output_tokens),0) as total_tokens,
                   coalesce(sum(estimated_cost_usd),0) as estimated_cost_usd,
                   max(started_at) as last_used_at
            from sessions
            group by model
            order by total_tokens desc, sessions desc
            limit 12
            """
        ).fetchall()

        source_rows = conn.execute(
            """
            select source,
                   count(*) as sessions,
                   coalesce(sum(input_tokens + output_tokens),0) as total_tokens
            from sessions
            group by source
            order by sessions desc
            limit 10
            """
        ).fetchall()

        daily_rows = conn.execute(
            """
            select strftime('%Y-%m-%d', datetime(started_at, 'unixepoch', 'localtime')) as day,
                   count(*) as sessions,
                   coalesce(sum(input_tokens),0) as input_tokens,
                   coalesce(sum(output_tokens),0) as output_tokens,
                   coalesce(sum(input_tokens + output_tokens),0) as total_tokens
            from sessions
            where started_at >= ?
            group by day
            order by day asc
            """,
            (now_ts() - 30 * 86400,),
        ).fetchall()

        hourly_rows = conn.execute(
            """
            select strftime('%m-%d %H:00', datetime(started_at, 'unixepoch', 'localtime')) as hour,
                   count(*) as sessions,
                   coalesce(sum(input_tokens),0) as input_tokens,
                   coalesce(sum(output_tokens),0) as output_tokens,
                   coalesce(sum(input_tokens + output_tokens),0) as total_tokens
            from sessions
            where started_at >= ?
            group by hour
            order by hour asc
            """,
            (now_ts() - 24 * 86400,),
        ).fetchall()

        recent_sessions = []
        for row in recent_rows:
            total_tokens = row["input_tokens"] + row["output_tokens"]
            recent_sessions.append(
                {
                    **dict(row),
                    "total_tokens": total_tokens,
                    "started_at_iso": iso_from_ts(row["started_at"]),
                    "ended_at_iso": iso_from_ts(row["ended_at"]),
                }
            )

        models = []
        for row in model_rows:
            item = dict(row)
            item["last_used_at_iso"] = iso_from_ts(row["last_used_at"])
            models.append(item)

        return {
            "exists": True,
            "active_sessions": active_sessions,
            "recent_sessions": recent_sessions,
            "token_totals": token_totals,
            "models": models,
            "sources": [dict(r) for r in source_rows],
            "history": {
                "daily": build_chart_series(daily_rows, "day"),
                "hourly": build_chart_series(hourly_rows, "hour"),
            },
            "db_path": str(STATE_DB),
        }
    finally:
        conn.close()


def collect_status() -> dict[str, Any]:
    system = {
        "hostname": socket.gethostname(),
        "platform": f"{sys.platform} / macOS",
        "generated_at": datetime.now().astimezone().isoformat(),
        "local_ips": local_ips(),
        "memory": parse_meminfo_macos(),
        "cpu": parse_cpu_status_macos(),
        "disk": parse_disk_usage(),
        "top_processes": parse_process_table(),
    }
    hermes_config = parse_hermes_config()
    return {
        "system": system,
        "dashboard": {
            "public_base_url": PUBLIC_BASE_URL,
            "basic_auth_enabled": bool(AUTH_USER and AUTH_PASS),
        },
        "hermes": {
            "version": parse_hermes_version(),
            "config": hermes_config,
            "gateway": parse_gateway_state(),
            "processes": parse_hermes_processes(),
            "status_command": parse_hermes_doctor_status(),
            "sessions": query_sessions(),
        },
    }


def unauthorized(handler: SimpleHTTPRequestHandler) -> None:
    body = b"Authentication required"
    handler.send_response(401)
    handler.send_header("WWW-Authenticate", 'Basic realm="Hermes Dashboard"')
    handler.send_header("Content-Type", "text/plain; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def is_authorized(handler: SimpleHTTPRequestHandler) -> bool:
    if not (AUTH_USER and AUTH_PASS):
        return True
    auth_header = handler.headers.get("Authorization", "")
    if not auth_header.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(auth_header.split(" ", 1)[1]).decode("utf-8")
    except Exception:
        return False
    if ":" not in decoded:
        return False
    user, password = decoded.split(":", 1)
    return secrets.compare_digest(user, AUTH_USER) and secrets.compare_digest(password, AUTH_PASS)


class DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def _respond_health(self, send_body: bool = True) -> None:
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def do_HEAD(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._respond_health(send_body=False)
            return
        if not is_authorized(self):
            unauthorized(self)
            return
        return super().do_HEAD()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._respond_health(send_body=True)
            return

        if not is_authorized(self):
            unauthorized(self)
            return

        if parsed.path == "/api/status":
            payload = collect_status()
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()


def main() -> None:
    parser = argparse.ArgumentParser(description="Hermes + macOS monitor dashboard")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print(f"Dashboard running at http://{args.host}:{args.port}")
    print(f"Public URL: {PUBLIC_BASE_URL}")
    if AUTH_USER and AUTH_PASS:
        print(f"Basic auth enabled for user: {AUTH_USER}")
    else:
        print("Basic auth disabled")
    for ip in local_ips():
        print(f"LAN access: http://{ip}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

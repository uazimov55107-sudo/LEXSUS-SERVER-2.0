import os
import sqlite3
import psutil

from pathlib import Path
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from config.settings import BASE_DIR, LOG_DIR

router = APIRouter(prefix="/api/v1", tags=["Management"])

DB_PATH = BASE_DIR / "database" / "lexsus.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS servers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                host TEXT NOT NULL,
                port INTEGER NOT NULL DEFAULT 22,
                created_at TEXT NOT NULL
            )
        """)


init_db()


class ServerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=22, ge=1, le=65535)


@router.get("/servers")
def list_servers():
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM servers ORDER BY id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


@router.post("/servers", status_code=201)
def add_server(server: ServerCreate):
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO servers(name, host, port, created_at) VALUES (?, ?, ?, ?)",
            (
                server.name.strip(),
                server.host.strip(),
                server.port,
                datetime.now(timezone.utc).isoformat()
            )
        )
        server_id = cur.lastrowid

    return {"success": True, "id": server_id}


@router.delete("/servers/{server_id}")
def delete_server(server_id: int):
    with db() as conn:
        cur = conn.execute("DELETE FROM servers WHERE id = ?", (server_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Server not found")
    return {"success": True}


@router.get("/processes")
def list_processes(limit: int = Query(default=100, ge=1, le=500)):
    result = []

    for proc in psutil.process_iter(
        ["pid", "name", "username", "status", "memory_info"]
    ):
        try:
            info = proc.info
            memory = info.get("memory_info")
            result.append({
                "pid": info["pid"],
                "name": info.get("name") or "Unknown",
                "username": info.get("username"),
                "status": info.get("status"),
                "memory_mb": round(memory.rss / 1024 / 1024, 2) if memory else 0
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    result.sort(key=lambda item: item["memory_mb"], reverse=True)
    return {"total": len(result), "processes": result[:limit]}


@router.get("/storage")
def storage_info():
    disks = []

    for part in psutil.disk_partitions(all=False):
        try:
            usage = psutil.disk_usage(part.mountpoint)
            disks.append({
                "device": part.device,
                "mountpoint": part.mountpoint,
                "filesystem": part.fstype,
                "total_gb": round(usage.total / 1024**3, 2),
                "used_gb": round(usage.used / 1024**3, 2),
                "free_gb": round(usage.free / 1024**3, 2),
                "usage_percent": usage.percent
            })
        except (PermissionError, OSError):
            continue

    return {"disks": disks}


@router.get("/network")
def network_info():
    interfaces = psutil.net_if_addrs()
    stats = psutil.net_if_stats()
    counters = psutil.net_io_counters(pernic=True)

    result = []

    for name, addresses in interfaces.items():
        ips = [
            address.address
            for address in addresses
            if address.family.name in ("AF_INET", "AF_INET6")
        ]

        stat = stats.get(name)
        traffic = counters.get(name)

        result.append({
            "name": name,
            "addresses": ips,
            "is_up": stat.isup if stat else False,
            "speed_mbps": stat.speed if stat else 0,
            "received_mb": round(traffic.bytes_recv / 1024**2, 2) if traffic else 0,
            "sent_mb": round(traffic.bytes_sent / 1024**2, 2) if traffic else 0
        })

    return {"interfaces": result}


@router.get("/logs")
def read_logs(
    filename: str = Query(default="lexsus-2.log"),
    lines: int = Query(default=100, ge=1, le=500)
):
    # Faqat loyiha log papkasidagi fayllarga ruxsat beriladi.
    if Path(filename).name != filename or not filename.endswith(".log"):
        raise HTTPException(status_code=400, detail="Invalid log filename")

    path = LOG_DIR / filename

    if not path.is_file():
        raise HTTPException(status_code=404, detail="Log file not found")

    try:
        with path.open("r", encoding="utf-8", errors="replace") as file:
            content = file.readlines()[-lines:]
    except OSError:
        raise HTTPException(status_code=500, detail="Cannot read log file")

    return {
        "filename": filename,
        "lines": len(content),
        "content": "".join(content)
    }


@router.get("/api-status")
def api_status():
    return {
        "status": "online",
        "version": "2.0.0",
        "modules": [
            "system", "servers", "processes",
            "storage", "network", "logs"
        ],
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

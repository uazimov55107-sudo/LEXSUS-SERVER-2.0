import asyncio
import hashlib
import os
import select
import signal
import sqlite3
import pty
import subprocess
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from config.settings import BASE_DIR

router = APIRouter()
DB = BASE_DIR / "database" / "lexsus.db"


def authorized(ws):
    client = ws.client.host if ws.client else ""
    token = ws.cookies.get("lexsus_session")

    if client in ("127.0.0.1", "::1"):
        return True

    if not token:
        return False

    digest = hashlib.sha256(token.encode()).hexdigest()
    with sqlite3.connect(DB) as db:
        row = db.execute("""
            SELECT u.role FROM sessions s
            JOIN users u ON u.id=s.user_id
            WHERE s.token_hash=? AND s.expires_at>datetime('now')
        """, (digest,)).fetchone()

    return bool(row and row[0] == "admin")


@router.websocket("/api/v1/terminal/ws")
async def terminal_ws(ws: WebSocket):
    origin = ws.headers.get("origin")
    host = ws.headers.get("host", "")

    if not origin or urlsplit(origin).netloc.lower() != host.lower():
        await ws.close(code=1008)
        return

    if not authorized(ws):
        await ws.close(code=1008)
        return

    await ws.accept()

    master, slave = pty.openpty()
    env = {
        "HOME": os.path.expanduser("~"),
        "USER": os.environ.get("USER", "student"),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "TERM": "xterm-256color",
        "LANG": "C.UTF-8",
    }

    proc = subprocess.Popen(
        ["/usr/bin/bash", "--noprofile", "--norc", "-i"],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        cwd=str(BASE_DIR),
        env=env,
        start_new_session=True,
        close_fds=True,
    )
    os.close(slave)

    async def send_output():
        while proc.poll() is None:
            ready, _, _ = await asyncio.to_thread(
                select.select, [master], [], [], 0.2
            )
            if ready:
                try:
                    data = os.read(master, 4096)
                except OSError:
                    break
                if not data:
                    break
                await ws.send_text(data.decode("utf-8", errors="replace"))

    async def receive_input():
        while proc.poll() is None:
            data = await ws.receive_text()
            if len(data) > 8192:
                continue
            os.write(master, data.encode("utf-8"))

    try:
        await asyncio.gather(send_output(), receive_input())
    except (WebSocketDisconnect, OSError, RuntimeError):
        pass
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            os.close(master)
        except OSError:
            pass

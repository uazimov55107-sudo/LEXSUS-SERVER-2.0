import asyncio
import fcntl
import hashlib
import json
import os
import pty
import pwd
import select
import signal
import sqlite3
import struct
import termios
from datetime import datetime, timezone
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from config.settings import BASE_DIR

router = APIRouter()
DB = BASE_DIR / "database" / "lexsus.db"


def authorized(ws):
    client = ws.client.host if ws.client else ""
    if client in ("127.0.0.1", "::1"):
        return True

    token = ws.cookies.get("lexsus_session")
    if not token:
        return False

    digest = hashlib.sha256(token.encode()).hexdigest()
    now = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(DB) as db:
        row = db.execute("""
            SELECT u.role FROM sessions s
            JOIN users u ON u.id=s.user_id
            WHERE s.token_hash=? AND s.expires_at>?
        """, (digest, now)).fetchone()

    return bool(row and row[0] == "admin")


@router.websocket("/api/v1/terminal/ws")
async def terminal_ws(ws: WebSocket):
    origin = ws.headers.get("origin")
    host = ws.headers.get("host", "")

    if not origin or urlsplit(origin).netloc.lower() != host.lower():
        await ws.close(code=1008)
        return

    await ws.accept()

    if not authorized(ws):
        await ws.close(code=1008)
        return

    # Terminal hech qachon root huquqida ishga tushmasin.
    if os.getuid() == 0:
        await ws.close(code=1011)
        return

    master, slave = pty.openpty()
    account = pwd.getpwuid(os.getuid())
    env = {
        "HOME": account.pw_dir,
        "USER": account.pw_name,
        "LOGNAME": account.pw_name,
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "TERM": "xterm-256color",
        "LANG": "C.UTF-8",
    }

    proc = None
    tasks = []

    def resize(cols, rows):
        cols = max(20, min(int(cols), 300))
        rows = max(5, min(int(rows), 120))
        fcntl.ioctl(
            master, termios.TIOCSWINSZ,
            struct.pack("HHHH", rows, cols, 0, 0)
        )

    resize(100, 30)

    try:
        proc = __import__("subprocess").Popen(
            ["/usr/bin/bash", "--noprofile", "--norc", "-i"],
            stdin=slave, stdout=slave, stderr=slave,
            cwd=str(BASE_DIR), env=env,
            start_new_session=True, close_fds=True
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
                message = await ws.receive_text()
                if len(message) > 16384:
                    continue
                try:
                    item = json.loads(message)
                except json.JSONDecodeError:
                    continue

                if not isinstance(item, dict):
                    continue

                if item.get("type") == "input":
                    data = item.get("data", "")
                    if isinstance(data, str) and len(data) <= 8192:
                        os.write(master, data.encode("utf-8"))

                elif item.get("type") == "resize":
                    resize(item.get("cols", 100), item.get("rows", 30))

        tasks = [
            asyncio.create_task(send_output()),
            asyncio.create_task(receive_input())
        ]
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

    except (WebSocketDisconnect, OSError, RuntimeError, ValueError, TypeError):
        pass
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        if proc and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                await asyncio.to_thread(proc.wait, 2)
            except (ProcessLookupError, Exception):
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

        for fd in (master, slave):
            try:
                os.close(fd)
            except OSError:
                pass

import os
import hmac
import hashlib
import secrets
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, Response, Depends
from pydantic import BaseModel, Field
from config.settings import BASE_DIR

router = APIRouter(prefix="/api/v1", tags=["Access"])
DB = BASE_DIR / "database" / "lexsus.db"
COOKIE = "lexsus_session"


def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          username TEXT UNIQUE NOT NULL,
          password_hash TEXT NOT NULL,
          role TEXT NOT NULL DEFAULT 'operator',
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
          token_hash TEXT PRIMARY KEY,
          user_id INTEGER NOT NULL,
          expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS security_events (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          username TEXT,
          event TEXT NOT NULL,
          detail TEXT,
          created_at TEXT NOT NULL
        );
        """)


def event(username, name, detail=""):
    with connect() as c:
        c.execute(
            "INSERT INTO security_events(username,event,detail,created_at) VALUES(?,?,?,?)",
            (username, name, detail[:500], datetime.now(timezone.utc).isoformat())
        )


def password_hash(password):
    salt = secrets.token_bytes(16)
    value = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + "$" + value.hex()


def verify_password(password, stored):
    try:
        salt, expected = stored.split("$")
        value = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(value.hex(), expected)
    except Exception:
        return False


def create_user(username, password, role="admin"):
    if role not in ("admin", "operator", "viewer"):
        raise ValueError("Invalid role")
    with connect() as c:
        c.execute(
            "INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
            (username, password_hash(password), role, datetime.now(timezone.utc).isoformat())
        )


def current_user(request: Request):
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Login required")
    digest = hashlib.sha256(token.encode()).hexdigest()
    with connect() as c:
        row = c.execute("""
          SELECT u.id,u.username,u.role FROM sessions s
          JOIN users u ON u.id=s.user_id
          WHERE s.token_hash=? AND s.expires_at>?
        """, (digest, datetime.now(timezone.utc).isoformat())).fetchone()
    if not row:
        raise HTTPException(401, "Session expired")
    return dict(row)


def admin(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin permission required")
    return user


class LoginData(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=12, max_length=200)


class UserData(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=12, max_length=200)
    role: str = "operator"


class TerminalData(BaseModel):
    command: str


init_db()


@router.post("/auth/login")
def login(data: LoginData, response: Response):
    with connect() as c:
        user = c.execute("SELECT * FROM users WHERE username=?", (data.username,)).fetchone()
    if not user or not verify_password(data.password, user["password_hash"]):
        event(data.username, "login_failed")
        raise HTTPException(401, "Invalid username or password")
    token = secrets.token_urlsafe(32)
    expiry = datetime.now(timezone.utc) + timedelta(hours=8)
    with connect() as c:
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (
            hashlib.sha256(token.encode()).hexdigest(), user["id"], expiry.isoformat()
        ))
    response.set_cookie(COOKIE, token, httponly=True, secure=False,
                        samesite="strict", max_age=28800, path="/")
    event(data.username, "login_success")
    return {"status": "ok", "username": user["username"], "role": user["role"]}


@router.post("/auth/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        with connect() as c:
            c.execute("DELETE FROM sessions WHERE token_hash=?",
                      (hashlib.sha256(token.encode()).hexdigest(),))
    response.delete_cookie(COOKIE, path="/", samesite="strict")
    return {"status": "logged_out"}


@router.get("/auth/me")
def me(user=Depends(current_user)):
    return user


@router.get("/users")
def users(user=Depends(admin)):
    with connect() as c:
        rows = c.execute("SELECT id,username,role,created_at FROM users ORDER BY id").fetchall()
    return [dict(r) for r in rows]


@router.post("/users", status_code=201)
def add_user(data: UserData, user=Depends(admin)):
    if data.role not in ("admin", "operator", "viewer"):
        raise HTTPException(400, "Invalid role")
    try:
        create_user(data.username, data.password, data.role)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username already exists")
    event(user["username"], "user_created", data.username)
    return {"status": "created"}


@router.get("/security/events")
def security_events(user=Depends(admin)):
    with connect() as c:
        rows = c.execute(
            "SELECT id,username,event,detail,created_at FROM security_events ORDER BY id DESC LIMIT 100"
        ).fetchall()
    return [dict(r) for r in rows]


COMMANDS = {
    "hostname": ["hostname"],
    "uptime": ["uptime"],
    "disk": ["df", "-h"],
    "memory": ["free", "-h"],
    "system": ["uname", "-a"],
    "identity": ["whoami"]
}


@router.get("/terminal/commands")
def terminal_commands(user=Depends(admin)):
    return {"allowed": list(COMMANDS)}


@router.post("/terminal/run")
def terminal_run(data: TerminalData, user=Depends(admin)):
    args = COMMANDS.get(data.command)
    if not args:
        raise HTTPException(400, "Command not allowed")
    try:
        result = subprocess.run(args, capture_output=True, text=True,
                                timeout=5, check=False, shell=False)
        output = (result.stdout + result.stderr)[:12000]
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Command timed out")
    event(user["username"], "terminal_command", data.command)
    return {"command": data.command, "returncode": result.returncode, "output": output}

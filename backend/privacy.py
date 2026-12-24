"""Local, short-lived reveals. Never send the PIN or verifier in a response."""

import hashlib
import secrets
import time
from fastapi import APIRouter, HTTPException, Request
from .core import lock, read, save

router = APIRouter()
tokens = {}
attempts = []
lifetime = 300


def configured():
    return bool(read("privacy"))


def digest(pin, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", pin.encode(), bytes.fromhex(salt), 600000
    ).hex()


def initialize(pin):
    if (
        not isinstance(pin, str)
        or not pin.isascii()
        or not pin.isdigit()
        or not 5 <= len(pin) <= 12
    ):
        raise HTTPException(400, "Use 5 to 12 digits.")
    with lock:
        if configured():
            raise HTTPException(409, "A PIN already exists.")
        salt = secrets.token_hex(16)
        save("privacy", {"salt": salt, "digest": digest(pin, salt)})


def revealed(req):
    with lock:
        return (
            not configured()
            or tokens.get(req.headers.get("x-reveal"), 0) > time.monotonic()
        )


def status():
    return {"configured": configured()}


@router.get("/api/privacy")
def session_status(req: Request):
    # A refresh can resume an existing reveal, but never renew its deadline.
    with lock:
        expires = tokens.get(req.headers.get("x-reveal"), 0)
        return {**status(), "seconds": max(0, expires - time.monotonic())}


@router.post("/api/privacy/lock")
def hide(req: Request):
    with lock:
        tokens.pop(req.headers.get("x-reveal"), None)
    return status()


@router.post("/api/privacy/{mode}")
async def unlock(mode: str, req: Request):
    # Avoid returning any PIN input in validation errors.
    try:
        body = await req.json()
        pin = body["pin"]
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, "Enter your PIN.")
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(verify, mode, pin)


def verify(mode, pin):
    with lock:
        if mode == "setup":
            initialize(pin)
            return status()
        if mode != "unlock" or not configured():
            raise HTTPException(400, "Set a PIN first.")
        now = time.monotonic()
        attempts[:] = [t for t in attempts if now - t < 60]
        if len(attempts) >= 5:
            raise HTTPException(429, "Too many attempts. Wait one minute.")
        check = read("privacy")
        if (
            not isinstance(pin, str)
            or len(pin) > 12
            or not secrets.compare_digest(digest(pin, check["salt"]), check["digest"])
        ):
            attempts.append(now)
            raise HTTPException(403, "Incorrect PIN. Try again.")
        attempts.clear()
        for key, t in list(tokens.items()):
            if t <= now:
                tokens.pop(key)
        token = secrets.token_urlsafe(32)
        tokens[token] = now + lifetime
        return {"token": token, "seconds": lifetime}

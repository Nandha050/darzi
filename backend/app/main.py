import asyncio
import logging
from contextlib import asynccontextmanager

import os
import time
from typing import Literal

from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy.exc import SQLAlchemyError

from .alternative import conversation, provider
from .book import Change, Pending, lookup, profile, report
from .database import Customer, Session
from .voice import connect, voice_setting
from . import offline


def warm_up():
    try:
        with offline.lock:
            offline.load()
    except Exception:
        logging.getLogger(__name__).warning(
            "Whisper preloading failed. Retrying on first audio."
        )


@asynccontextmanager
async def lifespan(app):
    task = None
    if provider() == "whisper" and (offline.MODEL / "model.bin").is_file():
        task = asyncio.create_task(asyncio.to_thread(warm_up))
    try:
        yield
    finally:
        if task:
            await task


app = FastAPI(title="Darzi", lifespan=lifespan)
origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
pending = {}


@app.get("/api/health")
def health():
    mode = provider()
    return {
        "voice": mode != "gemini_live" or bool(voice_setting("GEMINI_API_KEY")),
        "provider": mode,
    }


@app.get("/api/dashboard")
@app.get("/api/orders")
@app.get("/api/deliveries")
def dashboard(
    period: Literal[
        "all", "pending", "today", "tomorrow", "week", "overdue", "completed_today"
    ] = "all",
):
    with Session() as db:
        return report(db, period=period)


@app.get("/api/customers")
def customers(q: str = ""):
    with Session() as db:
        return lookup(db, q)


@app.get("/api/customers/{cid}")
@app.get("/api/customers/{cid}/orders")
def customer(cid: int):
    with Session() as db:
        c = db.get(Customer, cid)
        if not c:
            raise HTTPException(404, "Customer not found")
        return {**profile(c), **report(db, customer_id=cid)}


@app.get("/api/orders/{oid}")
def order(oid: int):
    with Session() as db:
        rows = report(db, order_id=oid)["orders"]
        if not rows:
            raise HTTPException(404, "Order not found")
        return rows[0]


@app.get("/api/orders/{oid}/payments")
def payments(oid: int):
    return order(oid)["payments"]


@app.get("/api/orders/{oid}/measurements")
def measurements(oid: int):
    return order(oid)["garments"]


@app.post("/api/preview")
async def preview(x: Change):
    for key, (_, expiry) in list(pending.items()):
        if expiry < time.monotonic():
            pending.pop(key, None)
    p = Pending()
    try:
        result = p.preview(x)
        pending[result["token"]] = (p, time.monotonic() + 300)
        return result
    except ValueError as e:
        raise HTTPException(422, str(e))
    except SQLAlchemyError:
        raise HTTPException(409, "Preview failed")


@app.post("/api/decision")
async def decision(body: dict):
    p, expiry = pending.pop(str(body.get("token")), (None, 0))
    if not p or expiry < time.monotonic():
        raise HTTPException(409, "Review again")
    if body.get("confirm") is not True:
        return {"cancelled": True}
    try:
        return p.confirm(body["token"])
    except ValueError as e:
        raise HTTPException(409, str(e))
    except SQLAlchemyError:
        raise HTTPException(409, "Save failed")


@app.websocket("/api/live")
async def live(ws: WebSocket, lang: Literal["en", "te", "hi"] = "en"):
    if ws.headers.get("origin") != origin:
        await ws.close(code=1008)
        return
    await connect(ws, lang)


@app.websocket("/api/assistant")
async def assistant(
    ws: WebSocket,
    lang: Literal["en", "te", "hi"] = "en",
    speech: Literal["auto", "en", "te", "hi", "tenglish", "hinglish"] = "auto",
):
    if ws.headers.get("origin") != origin:
        await ws.close(code=1008)
        return
    await conversation(ws, lang, speech)

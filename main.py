import os
import re
import secrets
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pymongo import MongoClient
from pymongo.errors import ConfigurationError, OperationFailure, PyMongoError, ServerSelectionTimeoutError

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")  # <- the only thing you must change (.env)
DB_NAME = os.getenv("DB_NAME", "ds_roadmap")
API_KEY = os.getenv("API_KEY", "")  # optional: protects your data if the site is public
USER_ID = "me"  # single-user app: one document holds everything

client = MongoClient(MONGODB_URL, serverSelectionTimeoutMS=5000)
col = client[DB_NAME]["progress"]

KEY_RE = re.compile(r"^\d{1,2}\.\d{1,2}\.\d{1,3}$")
DAY_RE = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}$")

app = FastAPI(title="DS Roadmap API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(PyMongoError)
async def mongo_error(request, exc: PyMongoError):
    """Turns a bare 500 into a readable reason (no passwords are ever included)."""
    if isinstance(exc, ServerSelectionTimeoutError):
        hint = "Cannot reach MongoDB. Check MONGODB_URL and Atlas > Network Access (allow 0.0.0.0/0)."
    elif isinstance(exc, OperationFailure):
        hint = "MongoDB rejected the login or the action. Check the username/password and the user's permissions."
    elif isinstance(exc, ConfigurationError):
        hint = "MONGODB_URL looks invalid. Re-copy it from Atlas > Connect > Drivers."
    else:
        hint = "MongoDB error."
    print("MONGO ERROR:", type(exc).__name__, str(exc)[:300])
    return JSONResponse(status_code=503, content={"error": type(exc).__name__, "hint": hint})


def auth(x_api_key: Optional[str] = Header(default="")):
    if API_KEY and not secrets.compare_digest(x_api_key or "", API_KEY):
        raise HTTPException(status_code=401, detail="Invalid API key")


class SyncBody(BaseModel):
    add: List[str] = Field(default_factory=list, max_length=600)
    remove: List[str] = Field(default_factory=list, max_length=600)
    day: str
    delta: int = 0


def enc(k: str) -> str:  # Mongo field names can't safely contain "."
    return k.replace(".", "_")


@app.get("/api/health")
def health():
    client.admin.command("ping")
    return {"ok": True}


@app.get("/api/state", dependencies=[Depends(auth)])
def get_state():
    doc = col.find_one({"_id": USER_ID}) or {}
    ticks = {k.replace("_", "."): True for k in doc.get("ticks", {})}
    return {"ticks": ticks, "days": doc.get("days", {})}


@app.post("/api/sync", dependencies=[Depends(auth)])
def sync(body: SyncBody):
    if not DAY_RE.match(body.day):
        raise HTTPException(400, "bad day")
    if not all(KEY_RE.match(k) for k in body.add + body.remove):
        raise HTTPException(400, "bad topic key")
    day = body.day
    upd = {}
    if body.add:
        upd["$set"] = {f"ticks.{enc(k)}": True for k in body.add}
    if body.remove:
        upd["$unset"] = {f"ticks.{enc(k)}": "" for k in body.remove}
    if body.delta:
        upd["$inc"] = {f"days.{day}": body.delta}
    if upd:
        col.update_one({"_id": USER_ID}, upd, upsert=True)
    if body.delta:  # drop days that fell to 0 so streaks stay correct
        col.update_one({"_id": USER_ID, f"days.{day}": {"$lte": 0}}, {"$unset": {f"days.{day}": ""}})
    return {"ok": True}


@app.post("/api/reset", dependencies=[Depends(auth)])
def reset():
    col.update_one({"_id": USER_ID}, {"$set": {"ticks": {}}}, upsert=True)
    return {"ok": True}


# Serves the web page at "/" (keep this LAST so /api routes win)
app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static"), html=True), name="web")

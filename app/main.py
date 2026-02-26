import os
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException, Query
import docker

app = FastAPI()

CONTROL_API_TOKEN = os.getenv("CONTROL_API_TOKEN", "")
ALLOW_SERVICES = os.getenv("ALLOW_SERVICES", "")
ALLOWED = {s.strip() for s in ALLOW_SERVICES.split(",") if s.strip()}

client = docker.DockerClient(base_url="unix:///var/run/docker.sock")

def auth(x_control_token: Optional[str]):
    if not CONTROL_API_TOKEN:
        raise HTTPException(status_code=500, detail="CONTROL_API_TOKEN not set")
    if x_control_token != CONTROL_API_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")

def check_service(name: str):
    if name not in ALLOWED:
        raise HTTPException(status_code=403, detail=f"Service '{name}' is not allowed")

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/services")
def services(x_control_token: Optional[str] = Header(default=None, alias="X-Control-Token")):
    auth(x_control_token)
    out = []
    for name in sorted(ALLOWED):
        try:
            c = client.containers.get(name)
            out.append({
                "name": name,
                "status": c.status,
                "image": (c.image.tags[0] if c.image.tags else str(c.image.id)),
            })
        except docker.errors.NotFound:
            out.append({"name": name, "status": "not_found"})
    return {"services": out}

@app.post("/services/{name}/restart")
def restart_service(
    name: str,
    x_control_token: Optional[str] = Header(default=None, alias="X-Control-Token")
):
    auth(x_control_token)
    check_service(name)
    try:
        c = client.containers.get(name)
        c.restart()
        return {"ok": True, "name": name}
    except docker.errors.NotFound:
        raise HTTPException(status_code=404, detail="Container not found")

@app.get("/services/{name}/logs")
def logs_service(
    name: str,
    tail: int = Query(default=100, ge=1, le=2000),
    x_control_token: Optional[str] = Header(default=None, alias="X-Control-Token")
):
    auth(x_control_token)
    check_service(name)
    try:
        c = client.containers.get(name)
        logs = c.logs(tail=tail).decode("utf-8", errors="replace")
        return {"name": name, "tail": tail, "logs": logs}
    except docker.errors.NotFound:
        raise HTTPException(status_code=404, detail="Container not found")

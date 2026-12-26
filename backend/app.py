import hmac, json, os, re, time, uuid
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from store import AwsStore, LocalStore

LOCAL = os.getenv("APP_MODE", "local") == "local"
TOKEN = os.getenv("API_TOKEN", "dev-token" if LOCAL else "")
MAX_BYTES = 10 * 1024 * 1024
store = LocalStore(os.getenv("DATA_DIR", str(Path(__file__).parent.parent / ".data"))) if LOCAL else AwsStore()

def auth(x_api_key: str = Header("")):
    if not TOKEN or not hmac.compare_digest(x_api_key.encode(), TOKEN.encode()):
        raise HTTPException(401, "Invalid access token")

class Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    category: str = Field("General", min_length=1, max_length=40)

class Item(Strict):
    type: Literal["note", "link"]
    content: str = Field("", max_length=20000)
    url: str = Field("", max_length=2000)
    @model_validator(mode="after")
    def check_url(self):
        if self.type == "link" and not re.match(r"^https?://[^\s]+$", self.url):
            raise ValueError("Links need a URL starting with http:// or https://")
        return self

class Upload(Strict):
    size: int = Field(gt=0, le=MAX_BYTES)

def now(): return int(time.time() * 1000)
def found(item_id):
    item = store.get(item_id)
    if not item: raise HTTPException(404, "Item not found")
    return item

api = APIRouter(prefix="/api", dependencies=[Depends(auth)])

@api.get("/items")
def list_items():
    return sorted((i for i in store.list() if i.get("status") != "pending"), key=lambda i: -i["updatedAt"])

@api.post("/items", status_code=201)
def create(body: Item):
    item = {**body.model_dump(), "id": uuid.uuid4().hex, "createdAt": now(), "updatedAt": now()}
    store.put(item)
    return item

@api.put("/items/{item_id}")
def update(item_id: str, body: Item):
    old = found(item_id)
    if old["type"] != body.type: raise HTTPException(400, "Item type cannot change")
    item = {**old, **body.model_dump(), "updatedAt": now()}
    store.put(item)
    return item

@api.delete("/items/{item_id}", status_code=204)
def delete(item_id: str):
    item = found(item_id)
    if item["type"] == "file": store.delete_file(item_id)
    store.delete(item_id)

@api.post("/files", status_code=201)
def start_upload(body: Upload):
    item = {**body.model_dump(), "id": uuid.uuid4().hex, "type": "file", "status": "pending",
            "createdAt": now(), "updatedAt": now()}
    store.put(item)
    return {"id": item["id"], "upload": store.upload_target(item["id"], MAX_BYTES)}

@api.post("/files/{item_id}/complete")
def complete(item_id: str):
    item = found(item_id)
    if item["type"] != "file": raise HTTPException(400, "Not a file")
    size = store.file_size(item_id)
    if size is None: raise HTTPException(409, "Upload has not finished")
    item.update(status="ready", size=size)
    store.put(item)
    return item

@api.get("/files/{item_id}/download")
def download(item_id: str):
    item = found(item_id)
    if item["type"] != "file": raise HTTPException(400, "Not a file")
    return {"url": store.download_url(item_id, item["title"])}

app = FastAPI(title="CloudPocket", docs_url="/docs" if LOCAL else None, openapi_url="/openapi.json" if LOCAL else None)
app.include_router(api)

if LOCAL:  # these two routes stand in for S3 presigned URLs
    @app.post("/api/local-upload/{item_id}", status_code=204)
    async def local_upload(item_id: str, request: Request):
        found(item_id)
        upload = (await request.form())["file"]
        data = await upload.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES: raise HTTPException(413, "File is over 10 MB")
        store.save_file(item_id, data)

    @app.get("/api/local-files/{item_id}")
    def local_file(item_id: str):
        item = found(item_id)
        if store.file_size(item_id) is None: raise HTTPException(404, "File not found")
        return FileResponse(store.path(item_id), filename=item["title"], media_type="application/octet-stream")

try:
    from mangum import Mangum
    handler = Mangum(app, lifespan="off")
except ImportError:
    handler = None

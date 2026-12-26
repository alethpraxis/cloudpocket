import json, os
from pathlib import Path
from urllib.parse import quote

SAMPLES = [
    {"id": "s1", "type": "note", "title": "Welcome to CloudPocket", "category": "General",
     "content": "Edit or delete this note, then add your own.", "url": "", "createdAt": 1, "updatedAt": 2},
    {"id": "s2", "type": "link", "title": "FastAPI documentation", "category": "Learning",
     "content": "", "url": "https://fastapi.tiangolo.com", "createdAt": 1, "updatedAt": 1},
]

class LocalStore:
    def __init__(self, root):
        self.root = Path(root); (self.root / "files").mkdir(parents=True, exist_ok=True)
        self.db = self.root / "items.json"
        if not self.db.exists(): self._save({i["id"]: i for i in SAMPLES})
    def _load(self): return json.loads(self.db.read_text())
    def _save(self, data): self.db.write_text(json.dumps(data, indent=1))
    def list(self): return list(self._load().values())
    def get(self, i): return self._load().get(i)
    def put(self, item): d = self._load(); d[item["id"]] = item; self._save(d)
    def delete(self, i): d = self._load(); d.pop(i, None); self._save(d)
    def path(self, i): return self.root / "files" / i
    def save_file(self, i, data): self.path(i).write_bytes(data)
    def file_size(self, i): return self.path(i).stat().st_size if self.path(i).exists() else None
    def delete_file(self, i): self.path(i).unlink(missing_ok=True)
    def upload_target(self, i, limit): return {"url": f"/api/local-upload/{i}", "fields": {}}
    def download_url(self, i, name): return f"/api/local-files/{i}"

class AwsStore:
    USER = "owner"  # single-user workspace
    def __init__(self):
        import boto3
        from botocore.config import Config
        region = os.environ["AWS_REGION"]
        self.table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
        self.bucket = os.environ["FILES_BUCKET"]
        self.s3 = boto3.client("s3", region_name=region, endpoint_url=f"https://s3.{region}.amazonaws.com",
                               config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))
    def _key(self, i): return {"userId": self.USER, "id": i}
    def _clean(self, item):
        item.pop("userId", None)
        return {k: int(v) if k in ("size", "createdAt", "updatedAt") else v for k, v in item.items()}
    def list(self):
        from boto3.dynamodb.conditions import Key
        args, out = {"KeyConditionExpression": Key("userId").eq(self.USER)}, []
        while True:
            page = self.table.query(**args)
            out += [self._clean(i) for i in page["Items"]]
            if "LastEvaluatedKey" not in page: return out
            args["ExclusiveStartKey"] = page["LastEvaluatedKey"]
    def get(self, i):
        item = self.table.get_item(Key=self._key(i)).get("Item")
        return self._clean(item) if item else None
    def put(self, item): self.table.put_item(Item={**item, "userId": self.USER})
    def delete(self, i): self.table.delete_item(Key=self._key(i))
    def upload_target(self, i, limit):
        return self.s3.generate_presigned_post(self.bucket, f"uploads/{i}",
            Conditions=[["content-length-range", 1, limit]], ExpiresIn=300)
    def file_size(self, i):
        from botocore.exceptions import ClientError
        try: return self.s3.head_object(Bucket=self.bucket, Key=f"uploads/{i}")["ContentLength"]
        except ClientError: return None
    def delete_file(self, i): self.s3.delete_object(Bucket=self.bucket, Key=f"uploads/{i}")
    def download_url(self, i, name):
        return self.s3.generate_presigned_url("get_object", ExpiresIn=300, Params={
            "Bucket": self.bucket, "Key": f"uploads/{i}",
            "ResponseContentDisposition": f"attachment; filename*=UTF-8''{quote(name)}"})

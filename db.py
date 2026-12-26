import json, threading, time
from pathlib import Path

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "db.json"
_lock = threading.Lock()

DEFAULT = {
    "owner": 0,
    "admins": [],
    "users": {},
    "jobs": {},
    "channels": [],
    "maintenance": False,
    "pricing": {"host_cost": 5},
    "template_repo": "",
    "user_gh_tokens": {},
}

def load():
    with _lock:
        if DB_PATH.exists():
            try:
                d = json.loads(DB_PATH.read_text())
                for k, v in DEFAULT.items():
                    d.setdefault(k, v)
                for k, v in DEFAULT["pricing"].items():
                    d["pricing"].setdefault(k, v)
                return d
            except Exception:
                pass
        return json.loads(json.dumps(DEFAULT))

def save(d):
    with _lock:
        DB_PATH.write_text(json.dumps(d, indent=2, ensure_ascii=False))

def ensure_user(d, uid):
    s = str(uid)
    if s not in d["users"]:
        d["users"][s] = {"credits": 0, "created": int(time.time())}
        save(d)
    return d["users"][s]

def get_jobs(d, uid):
    return {k: v for k, v in d["jobs"].items() if v.get("owner") == uid}

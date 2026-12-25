import os

import uvicorn

if os.environ.get("SABOOT_PUBLIC") != "1":
    os.environ.setdefault("SABOOT_TRACE_FILE", "data/traces.jsonl")  # a local copy to look at, also without Future AGI keys

uvicorn.run("saboot.api.app:app", host=os.environ.get("SABOOT_HOST", "127.0.0.1"), port=int(os.environ.get("SABOOT_PORT") or os.environ.get("PORT") or 8000))

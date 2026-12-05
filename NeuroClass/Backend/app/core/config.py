from __future__ import annotations
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_runtime_value = os.getenv("NEUROCLASS_RUNTIME_DIR")
RUNTIME = Path(_runtime_value).resolve() if _runtime_value else ROOT / "runtime"
RUNTIME.mkdir(parents=True, exist_ok=True)
DATABASE_URL = os.getenv("NEUROCLASS_DATABASE_URL", f"sqlite:///{(RUNTIME / 'neuroclass_v2.db').as_posix()}")
SECRET = os.getenv("NEUROCLASS_SECRET", "")
SESSION_MINUTES = int(os.getenv("NEUROCLASS_SESSION_MINUTES", "60"))
MAX_UPLOAD_MB = int(os.getenv("NEUROCLASS_MAX_UPLOAD_MB", "20"))
ALLOWED_ORIGINS = [x.strip() for x in os.getenv("NEUROCLASS_ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",") if x.strip()]

def require_secret() -> str:
    if len(SECRET) < 32:
        raise RuntimeError("Defina NEUROCLASS_SECRET com pelo menos 32 caracteres")
    return SECRET

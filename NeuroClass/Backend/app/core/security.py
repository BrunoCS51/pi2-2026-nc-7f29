from __future__ import annotations
import base64, hashlib, hmac, json, os, time
from fastapi import HTTPException
from .config import SESSION_MINUTES, require_secret

def hash_password(password: str) -> str:
    salt=os.urandom(16); digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,310000)
    return f"pbkdf2_sha256$310000${base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(digest).decode()}"
def verify_password(password: str, encoded: str) -> bool:
    try:
        _, rounds, salt, expected=encoded.split("$")
        actual=hashlib.pbkdf2_hmac("sha256",password.encode(),base64.urlsafe_b64decode(salt),int(rounds))
        return hmac.compare_digest(actual,base64.urlsafe_b64decode(expected))
    except Exception: return False
def issue_token(user_id: int, institution_id: int, role: str) -> str:
    body={"sub":user_id,"tenant":institution_id,"role":role,"exp":int(time.time())+SESSION_MINUTES*60}
    raw=base64.urlsafe_b64encode(json.dumps(body,separators=(",",":"),sort_keys=True).encode()).rstrip(b"=")
    sig=hmac.new(require_secret().encode(),raw,hashlib.sha256).digest()
    return raw.decode()+"."+base64.urlsafe_b64encode(sig).rstrip(b"=").decode()
def decode_token(token: str) -> dict:
    try:
        raw,sig=token.split("."); rb=raw.encode(); pad=lambda s:s+"="*(-len(s)%4)
        expected=hmac.new(require_secret().encode(),rb,hashlib.sha256).digest()
        if not hmac.compare_digest(expected,base64.urlsafe_b64decode(pad(sig))): raise ValueError
        body=json.loads(base64.urlsafe_b64decode(pad(raw)))
        if int(body["exp"]) < int(time.time()): raise HTTPException(401,"Sessão expirada")
        return body
    except HTTPException: raise
    except Exception: raise HTTPException(401,"Sessão inválida")


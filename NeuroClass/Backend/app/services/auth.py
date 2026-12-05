from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..core.security import decode_token
from ..models import Institution, User

def current_user(authorization:str|None=Header(None), db:Session=Depends(get_db)) -> User:
    if not authorization or not authorization.startswith("Bearer "): raise HTTPException(401,"Autenticação necessária")
    data=decode_token(authorization[7:]); user=db.get(User,int(data["sub"]))
    institution=db.get(Institution,user.institution_id) if user else None
    if not user or not user.active or not institution or not institution.active or user.institution_id!=int(data["tenant"]): raise HTTPException(401,"Sessão inválida")
    return user
def roles(*allowed):
    def dep(user:User=Depends(current_user)):
        if user.role not in allowed: raise HTTPException(403,"Permissão insuficiente")
        return user
    return dep

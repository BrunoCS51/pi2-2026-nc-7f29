from ..core.database import Base,engine,SessionLocal
from ..core.security import hash_password
from ..models import Institution,User
def bootstrap():
    Base.metadata.create_all(engine); db=SessionLocal()
    if not db.query(Institution).count():
        inst=Institution(name="Instituição Demonstração"); db.add(inst); db.flush()
        for email,role in (("admin@neuroclass.local","admin"),("acompanhamento@neuroclass.local","follow_up"),("leitura@neuroclass.local","read_only")):
            db.add(User(institution_id=inst.id,email=email,password_hash=hash_password("NeuroClass!2026"),role=role))
        db.commit()
    db.close()
if __name__=="__main__": bootstrap()


from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEMO_ROOT = ROOT / "runtime" / "demonstracao"
CURRENT = DEMO_ROOT / "atual"
SNAPSHOT = DEMO_ROOT / "estado_inicial"
DATASETS = ROOT / "DATASET_PARA_SIMULACAO_NA_APRESENTACAO"


def configure() -> None:
    CURRENT.mkdir(parents=True, exist_ok=True)
    os.environ["NEUROCLASS_SECRET"] = "neuroclass-demonstracao-local-2026-seguro"
    os.environ["NEUROCLASS_RUNTIME_DIR"] = str(CURRENT)
    os.environ["NEUROCLASS_DATABASE_URL"] = f"sqlite:///{(CURRENT / 'neuroclass_demo.db').as_posix()}"


def remove_scoped(path: Path) -> None:
    resolved = path.resolve()
    if resolved.parent != DEMO_ROOT.resolve():
        raise RuntimeError(f"Recusa de remoção fora do ambiente de demonstração: {resolved}")
    if resolved.exists():
        shutil.rmtree(resolved)


def prepare() -> None:
    remove_scoped(CURRENT)
    configure()
    from Backend.app.core.bootstrap import bootstrap
    from Backend.app.core.database import SessionLocal
    from Backend.app.models import User
    from Backend.app.services.cycle import process_csv

    bootstrap()
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "admin@neuroclass.local").one()
        for period in (1, 2, 3):
            path = DATASETS / f"periodo_{period:02d}.csv"
            result = process_csv(db, user, period, 1, path.read_bytes())
            print(f"periodo={period}; linhas={result['rows']}; decisao={result['cycle']['decision']}")
    finally:
        db.close()
    remove_scoped(SNAPSHOT)
    shutil.copytree(CURRENT, SNAPSHOT)
    print(f"estado_inicial={SNAPSHOT}")
    print("proximo_periodo=4")


def restore() -> None:
    if not SNAPSHOT.exists():
        raise RuntimeError("Estado inicial da demonstração não foi preparado.")
    remove_scoped(CURRENT)
    shutil.copytree(SNAPSHOT, CURRENT)
    print("Demonstração restaurada para o estado inicial preparado (próximo período: 4).")


def status() -> None:
    configure()
    from Backend.app.core.database import SessionLocal
    from Backend.app.models import CycleRun, ImportBatch, ModelVersion, Prediction

    db = SessionLocal()
    try:
        print(f"importacoes={db.query(ImportBatch).count()}")
        print(f"ciclos={db.query(CycleRun).count()}")
        print(f"previsoes={db.query(Prediction).count()}")
        versions = db.query(ModelVersion).filter(ModelVersion.current.is_(True)).all()
        print("modelos=" + ",".join(f"{x.kind}:v{x.version}" for x in versions))
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepara ou restaura somente o ambiente local de demonstração.")
    parser.add_argument("action", choices=("prepare", "restore", "status"))
    args = parser.parse_args()
    {"prepare": prepare, "restore": restore, "status": status}[args.action]()

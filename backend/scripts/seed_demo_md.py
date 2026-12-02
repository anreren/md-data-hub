"""Gera dados sinteticos realistas de dinamica molecular (3 temperaturas x 3 replicas RMSD e RMSF)
na Home do usuario admin para facilitar demonstracoes e testes rapidos."""
import sys
from pathlib import Path
import numpy as np
from sqlalchemy import select

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db import get_session_factory, init_db  # noqa: E402
from app.main import seed_default_admin  # noqa: E402
from app.models import Node, User  # noqa: E402
from app.security import ensure_user_home  # noqa: E402
from app.storage import save_blob_bytes  # noqa: E402


def get_or_create_folder(db, ws_id: int, parent_id: int | None, name: str, user_id: int) -> Node:
    existing = db.scalar(
        select(Node).where(
            Node.workspace_id == ws_id,
            Node.name == name,
            Node.parent_id.is_(None) if parent_id is None else Node.parent_id == parent_id,
        )
    )
    if existing:
        return existing
    folder = Node(workspace_id=ws_id, parent_id=parent_id, name=name, node_type="folder", size_bytes=0, created_by=user_id)
    db.add(folder)
    db.flush()
    return folder


def upsert_file(db, ws_id: int, parent_id: int, name: str, content: bytes, user_id: int) -> None:
    existing = db.scalar(
        select(Node).where(Node.workspace_id == ws_id, Node.parent_id == parent_id, Node.name == name)
    )
    if existing:
        return
    key, size = save_blob_bytes(content)
    db.add(
        Node(
            workspace_id=ws_id,
            parent_id=parent_id,
            name=name,
            node_type="file",
            storage_key=key,
            size_bytes=size,
            mime_type="text/plain",
            created_by=user_id,
        )
    )


def main() -> None:
    init_db()
    seed_default_admin()
    settings = get_settings()
    rng = np.random.default_rng(42)

    with get_session_factory()() as db:
        admin = db.scalar(select(User).where(User.username == settings.admin_user.strip().lower()))
        if not admin:
            print("Usuario admin nao encontrado.")
            return
        home = ensure_user_home(db, admin)
        root_folder = get_or_create_folder(db, home.id, None, "Demo_MD_3Temps_3Reps", admin.id)

        frames = np.arange(0, 1001, dtype=int)
        time_ns = frames * 0.1  # 0..100 ns
        residues = np.arange(1, 151, dtype=int)

        temp_profiles = [
            ("300K", 1.6, 0.22, 0.9),
            ("350K", 2.4, 0.35, 1.4),
            ("400K", 3.5, 0.55, 2.2),
        ]

        for temp_label, base_rmsd, noise_scale, rmsf_scale in temp_profiles:
            temp_folder = get_or_create_folder(db, home.id, root_folder.id, temp_label, admin.id)
            for rep in range(1, 4):
                rep_folder = get_or_create_folder(db, home.id, temp_folder.id, f"rep{rep}", admin.id)

                # RMSD trajectory with equilibration curve + slow drift + thermal noise
                equil = base_rmsd * (1.0 - np.exp(-time_ns / 8.0))
                drift = (rep - 2) * 0.18 * (time_ns / 100.0)
                rmsd = np.clip(equil + drift + rng.normal(0.0, noise_scale, size=len(frames)), 0.05, None)
                rmsd_lines = ["#Time_ns    RMSD_A"] + [f"{t:8.2f}  {v:8.4f}" for t, v in zip(time_ns, rmsd)]
                upsert_file(db, home.id, rep_folder.id, "rmsd.dat", ("\n".join(rmsd_lines) + "\n").encode("utf-8"), admin.id)

                # RMSF profile with flexible loops around residues 40, 88, 130
                loops = (
                    1.8 * np.exp(-((residues - 40) ** 2) / 36.0)
                    + 2.4 * np.exp(-((residues - 88) ** 2) / 50.0)
                    + 1.5 * np.exp(-((residues - 130) ** 2) / 28.0)
                )
                rmsf = np.clip(rmsf_scale * (0.45 + loops) + rng.normal(0.0, 0.08 * rmsf_scale, size=len(residues)), 0.1, None)
                rmsf_lines = ["#Residue    RMSF_A"] + [f"{r:6d}  {v:8.4f}" for r, v in zip(residues, rmsf)]
                upsert_file(db, home.id, rep_folder.id, "rmsf.dat", ("\n".join(rmsf_lines) + "\n").encode("utf-8"), admin.id)

        db.commit()
        print("Dados de demonstracao criados em Minha Home > Demo_MD_3Temps_3Reps (18 arquivos .dat).")


if __name__ == "__main__":
    main()

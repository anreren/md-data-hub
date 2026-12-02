import socket
import sys
from pathlib import Path
import uvicorn

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402


def detect_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def main() -> None:
    settings = get_settings()
    lan_ip = detect_lan_ip()
    print("=" * 64)
    print("  MD Data Hub — Repositorio & Estudio de Graficos")
    print("=" * 64)
    print(f"  Acesso nesta maquina : http://localhost:{settings.port}")
    print(f"  Acesso na rede local : http://{lan_ip}:{settings.port}")
    print(f"  Diretorio de dados   : {settings.data_path}")
    print("=" * 64)
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        log_level="info",
    )


if __name__ == "__main__":
    main()

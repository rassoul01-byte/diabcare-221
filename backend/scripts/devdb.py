"""Serveur PostgreSQL local pour le développement (sans Docker).

Utilise les binaires PostgreSQL embarqués par le paquet `pgserver`.
    python scripts/devdb.py start   -> démarre sur le port 5433 (données dans backend/.pgdata)
    python scripts/devdb.py stop
    python scripts/devdb.py status
En production / avec Docker, utiliser docker-compose.yml (PostgreSQL 16) à la place.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pgserver  # type: ignore

PORT = 5433
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".pgdata"
BIN = Path(pgserver.__file__).parent / "pginstall" / "bin"


def run(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run([str(BIN / args[0]), *args[1:]], check=check, capture_output=True, text=True)


def start() -> None:
    if not (DATA / "PG_VERSION").exists():
        DATA.mkdir(parents=True, exist_ok=True)
        run("initdb", "-D", str(DATA), "-U", "postgres", "--auth=trust", "-E", "UTF8", "--locale=C")
    st = run("pg_ctl", "-D", str(DATA), "status", check=False)
    if st.returncode != 0:
        log = DATA / "server.log"
        subprocess.run(
            [str(BIN / "pg_ctl"), "-D", str(DATA), "-l", str(log), "-o", f"-p {PORT} -c listen_addresses=127.0.0.1", "-w", "start"],
            check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,  # ne retient aucun tube
        )
    for db in ("diabcare", "diabcare_test"):
        r = run("psql", "-h", "127.0.0.1", "-p", str(PORT), "-U", "postgres", "-tAc",
                f"SELECT 1 FROM pg_database WHERE datname='{db}'")
        if r.stdout.strip() != "1":
            run("createdb", "-h", "127.0.0.1", "-p", str(PORT), "-U", "postgres", db)
    print(f"PostgreSQL prêt : postgresql://postgres@127.0.0.1:{PORT}/diabcare")


def stop() -> None:
    run("pg_ctl", "-D", str(DATA), "stop", "-m", "fast", check=False)
    print("arrêté")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "start"
    {"start": start, "stop": stop, "status": lambda: print(run("pg_ctl", "-D", str(DATA), "status", check=False).stdout)}[cmd]()

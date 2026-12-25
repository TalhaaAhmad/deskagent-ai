"""Set up and start everything: python dev.py

The website is http://127.0.0.1:3000 and the API is http://127.0.0.1:8000/docs.
Press Ctrl+C to stop. It needs uv, Node.js, pnpm and a running PostgreSQL.
"""

import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"


def find(tool: str, help_url: str) -> str:
    path = shutil.which(tool)
    if not path:
        sys.exit(f"{tool} is not installed. See {help_url}")
    return path


def create_secret() -> None:
    """Put a random SESSION_SECRET in backend/.env, unless it already has a good one."""
    path = BACKEND / ".env"
    text = path.read_bytes().decode("utf-8")
    line = re.search(r"^SESSION_SECRET=([^\r\n]*)", text, re.MULTILINE)
    if line and len(line[1]) >= 32:
        return
    new = f"SESSION_SECRET={secrets.token_hex(32)}"
    text = text[: line.start()] + new + text[line.end() :] if line else f"{text.rstrip()}\n{new}\n"
    path.write_bytes(text.encode("utf-8"))


def stop(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":  # also stops the programs it started
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        process.terminate()
    process.wait()


def main() -> None:
    uv = find("uv", "https://docs.astral.sh/uv/")
    pnpm = find("pnpm", "https://pnpm.io/installation")

    for folder, name in ((BACKEND, ".env"), (FRONTEND, ".env.local")):
        if not (folder / name).exists():
            shutil.copy(folder / ".env.example", folder / name)
    create_secret()

    subprocess.run([uv, "sync"], cwd=BACKEND, check=True)
    subprocess.run([pnpm, "install"], cwd=FRONTEND, check=True)
    if subprocess.run([uv, "run", "python", "-m", "app.db.check"], cwd=BACKEND).returncode:
        sys.exit(1)
    subprocess.run([uv, "run", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)
    subprocess.run([uv, "run", "python", "-m", "app.db.seed"], cwd=BACKEND, check=True)

    # The website keeps its connections to the backend open and uses them again. The backend must not close them
    # first, or a request fails now and then. The website looks for messages every 10 seconds.
    backend = ["uvicorn", "app.main:app", "--reload", "--port", "8000", "--timeout-keep-alive", "75"]
    servers = [
        subprocess.Popen([uv, "run", *backend], cwd=BACKEND),
        subprocess.Popen([pnpm, "dev"], cwd=FRONTEND),
    ]
    try:
        while all(server.poll() is None for server in servers):
            time.sleep(0.5)
        print("One server stopped, so the other is stopping too.")
    except KeyboardInterrupt:
        pass
    finally:
        for server in servers:
            stop(server)


if __name__ == "__main__":
    main()

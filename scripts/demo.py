"""Build the bundled client and run a single loopback-only FloodCut server."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
HOST = "127.0.0.1"


def build_client() -> None:
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("npm is missing. Put Node.js and npm on PATH, then run make setup.")
    if not (WEB / "node_modules" / "vite" / "bin" / "vite.js").is_file():
        raise SystemExit("Web dependencies are missing. Run make setup from the repository root.")
    # Use installed packages only. The browser calls the API on this same origin.
    env = dict(os.environ, VITE_API_URL="/api", npm_config_offline="true",
               npm_config_update_notifier="false")
    try:
        subprocess.run([npm, "run", "build"], cwd=WEB, env=env, check=True)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Web build failed ({exc.returncode}). No server started.") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5173, help="local port (default 5173)")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if sys.version_info < (3, 10):
        raise SystemExit("FloodCut requires Python 3.10 or later.")

    # The demo must never seed or reuse a developer's application database.
    for name in ("DATABASE_URL", "FLOODCUT_TEST_DATABASE_URL", "FLOODCUT_REGIONS"):
        os.environ.pop(name, None)
    os.environ["FLOODCUT_DB"] = ":memory:"
    sys.path.insert(0, str(ROOT / "api"))
    try:
        import uvicorn
        from fastapi import FastAPI
        from fastapi.staticfiles import StaticFiles
        from floodcut.main import app as api
        from floodcut.store import get_store, reset_store
    except ModuleNotFoundError as exc:
        raise SystemExit(f"Missing {exc.name}. Run make setup from the repository root.") from exc

    # Reserve the port before building. An occupied port belongs to its owner.
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind((HOST, args.port))
        except OSError as exc:
            raise SystemExit(f"Cannot bind {HOST}:{args.port} ({exc.strerror}). "
                             "Choose another port with --port or make demo PORT=5174.") from exc

        build_client()
        app = FastAPI(openapi_url=None)
        app.mount("/api", api)
        app.mount("/", StaticFiles(directory=WEB / "dist", html=True))
        config = uvicorn.Config(app, host=HOST, port=args.port, workers=1, access_log=False)
        try:
            get_store()  # Load and validate both bundles before accepting requests.
            print(f"FloodCut  http://{HOST}:{args.port}/  (Ctrl-C to stop)", flush=True)
            uvicorn.Server(config).run(sockets=[listener])
        finally:
            reset_store()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

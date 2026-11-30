"""Exercise the relocated packaged backend with Python/Node absent from PATH."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request


def main():
    source = Path(__file__).resolve().parents[1] / "server"
    temp_root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Temp" / "opencode"
    if not temp_root.is_dir():
        temp_root = Path(tempfile.gettempdir())
    with tempfile.TemporaryDirectory(prefix="DuckBridge clean ", dir=temp_root) as temp:
        root = Path(temp)
        server = root / "server"
        server.mkdir()
        for name in ("runtime", "node_modules"):
            shutil.copytree(source / name, server / name)
        for name in ("main.py", "duckai_backend.py", "jsa_jsdom.js", "website.html", "package.json"):
            shutil.copy2(source / name, server / name)

        python = server / "runtime" / "python" / "python.exe"
        node = server / "runtime" / "node" / "node.exe"
        data = root / "data"
        data.mkdir()
        env = dict(os.environ)
        for key in ("PYTHONHOME", "PYTHONPATH", "NODE_OPTIONS"):
            env.pop(key, None)
        env.update(
            PATH=str(Path(os.environ["SystemRoot"]) / "System32"),
            DATA_DIR=str(data),
            NODE_EXE=str(node),
            NODE_PATH=str(server / "node_modules"),
            PYTHONDONTWRITEBYTECODE="1",
        )
        assert shutil.which("node", path=env["PATH"]) is None
        assert shutil.which("python", path=env["PATH"]) is None

        def run(args, **kwargs):
            return subprocess.run(
                args, cwd=data, env=env, capture_output=True, text=True,
                encoding="utf-8", check=True, timeout=30, **kwargs
            ).stdout

        paths = json.loads(run([str(python), "-B", "-c", "import json,sys; print(json.dumps(sys.path))"]))
        for path in paths:
            assert os.path.commonpath([path, str(python.parent)]) == str(python.parent), (
                f"Packaged Python leaks a build/system path: {path}"
            )
        run([
            str(python), "-B", "-c",
            "import sys; sys.path.insert(0,sys.argv[1]); import uvicorn,fastapi,requests,dotenv,pydantic,socks,main",
            str(server),
        ])
        proof = json.loads(run(
            [str(node), str(server / "jsa_jsdom.js"), "-"],
            input='Promise.resolve({server_hashes: [], client_hashes: [], meta: {}})',
        ))
        assert proof == {"server_hashes": [], "client_hashes": [], "meta": {}}

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env.update(HOST="127.0.0.1", PORT=str(port))
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with open(root / "backend.log", "w+", encoding="utf-8") as log:
            process = subprocess.Popen(
                [str(python), "-B", "-m", "uvicorn", "main:app", "--app-dir", str(server),
                 "--host", "127.0.0.1", "--port", str(port)],
                cwd=data, env=env, stdout=log, stderr=log,
            )
            try:
                deadline = time.monotonic() + 30
                while True:
                    if process.poll() is not None:
                        log.seek(0)
                        raise RuntimeError(f"Packaged backend exited:\n{log.read()}")
                    try:
                        with opener.open(f"http://127.0.0.1:{port}/health", timeout=1) as response:
                            health = json.load(response)
                        break
                    except (OSError, ValueError):
                        if time.monotonic() >= deadline:
                            log.seek(0)
                            raise RuntimeError(f"Backend did not become ready:\n{log.read()}")
                        time.sleep(0.1)
                assert health["status"] == "ok" and health["node"] is True
                with opener.open(f"http://127.0.0.1:{port}/metrics", timeout=2) as response:
                    assert json.load(response)["total_requests"] == 0
                print("PASS: relocated Python, Node.js/jsdom solver, /health and /metrics with no system runtimes on PATH")
            finally:
                process.terminate()
                process.wait(timeout=10)


if __name__ == "__main__":
    main()

"""Exercise READY-only runtime slots with the actual HAProxy process when installed."""

import json
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
CONFIG = ROOT / "infra/haproxy/haproxy.cfg"


class WorkerHandler(BaseHTTPRequestHandler):
    ready = True
    identity = ""

    def do_GET(self) -> None:
        if self.path != "/readyz":
            self.send_error(404)
            return
        status = 200 if type(self).ready else 503
        response = json.dumps({"worker_id": type(self).identity}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, format: str, *args: object) -> None:
        pass


def _port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _command(sock: Path, command: str) -> None:
    with socket.socket(socket.AF_UNIX) as client:
        client.connect(str(sock))
        client.sendall((command + "\n").encode())
        client.shutdown(socket.SHUT_WR)
        response = client.recv(4096).decode()
    assert "error" not in response.lower() and "unknown" not in response.lower(), response


def _identity(port: int) -> str:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2) as response:
        return json.load(response)["worker_id"]


def _eventually(check, timeout: float = 35) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(0.5)
    raise AssertionError("HAProxy did not reach the expected READY routing state")


def test_runtime_slots_route_only_ready_workers(tmp_path: Path) -> None:
    executable = shutil.which("haproxy")
    if executable is None or not hasattr(socket, "AF_UNIX"):
        pytest.skip("HAProxy with Unix sockets is required")

    frontend_port = _port()
    config = CONFIG.read_text(encoding="utf-8")
    config = config.replace("127.0.0.1:8080", f"127.0.0.1:{frontend_port}")
    admin = tmp_path / "admin.sock"
    config = config.replace("/run/haproxy/admin.sock", str(admin))
    config = config.replace(" group elasticocr-controller", "")  # rootless test host
    config = re.sub(r"(?m)^\s*user haproxy$|^\s*group haproxy$", "", config)
    config_path = tmp_path / "haproxy.cfg"
    config_path.write_text(config, encoding="utf-8")

    servers = []
    for identity in ("worker-a", "worker-b"):
        handler = type(
            f"Handler_{identity.replace('-', '_')}", (WorkerHandler,), {"identity": identity}
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append((server, handler))
    process = subprocess.Popen(  # noqa: S603 - executable resolved from PATH by shutil.which
        [executable, "-db", "-f", str(config_path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    try:
        _eventually(lambda: admin.exists(), timeout=10)
        for index, (server, _) in enumerate(servers, 1):
            _command(
                admin,
                f"set server ocr_workers/worker{index} addr 127.0.0.1 port {server.server_port}",
            )
            _command(admin, f"enable server ocr_workers/worker{index}")
        observed: set[str] = set()

        def both_ready() -> bool:
            observed.add(_identity(frontend_port))
            return observed == {"worker-a", "worker-b"}

        _eventually(both_ready)
        servers[1][1].ready = False
        _eventually(lambda: all(_identity(frontend_port) == "worker-a" for _ in range(8)))
        servers[1][1].ready = True
        _eventually(lambda: any(_identity(frontend_port) == "worker-b" for _ in range(8)))
    finally:
        process.terminate()
        try:
            process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
        for server, _ in servers:
            server.shutdown()
            server.server_close()

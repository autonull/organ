"""M7-2 acceptance: Workbench SDK round-trips load→infer against a real
dashboard server (threaded uvicorn), and raises WorkbenchError when no
server is running.
"""

from __future__ import annotations

import threading
import uvicorn

from organforge.dashboard.server import create_app
from organforge.sdk import Workbench, WorkbenchError


def _free_port() -> int:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_sdk_round_trip_load_infer():
    port = _free_port()
    app = create_app()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    # wait for server to be reachable
    import time

    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            wb = Workbench(f"http://127.0.0.1:{port}", timeout=1)
            wb.agent_brief()
            break
        except Exception:
            time.sleep(0.1)
    else:
        raise AssertionError("dashboard did not start")

    # load → infer round-trip (load a real torch host so infer works).
    wb.load("torch-host", family="torch", tier="B")
    wb.train("z8_ledger")  # train a socket so mount works
    out = wb.infer("hello", mode="guarded")
    assert "text" in out
    wb.mount("organ-1")
    wb.revert("organ-1")
    v = wb.verify()
    assert v["sealed"] is True
    brief = wb.agent_brief()
    assert brief["mode"] == "GUIDED"
    wb.mount("organ-1")
    wb.revert("organ-1")
    v = wb.verify()
    assert v["sealed"] is True
    brief = wb.agent_brief()
    assert brief["mode"] == "GUIDED"
    server.should_exit = True
    thread.join(timeout=5)


def test_sdk_raises_when_no_server():
    wb = Workbench("http://127.0.0.1:1", timeout=1)
    try:
        wb.load("x")
    except WorkbenchError:
        pass
    else:
        raise AssertionError("expected WorkbenchError with no server")

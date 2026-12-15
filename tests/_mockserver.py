"""Start a private mock API on a free port for the tests, and point shared.mock at it.

    from tests._mockserver import MockServer
    class T(unittest.TestCase):
        @classmethod
        def setUpClass(cls): cls.srv = MockServer().start()
        @classmethod
        def tearDownClass(cls): cls.srv.stop()
        def test_x(self): self.srv.clock("appeals_paused") ...

Nobody else's server, clock or outbox is touched.
"""
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from shared import mock

ROOT = Path(__file__).resolve().parent.parent


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class MockServer:
    def start(self):
        self.port = _free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        self.proc = subprocess.Popen([sys.executable, "-I", str(ROOT / "mock-api" / "server.py"), "--port", str(self.port)],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                urllib.request.urlopen(self.base + "/clock", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        else:
            self.stop()
            raise RuntimeError("mock API didn't start")
        self._old_base, mock.BASE = mock.BASE, self.base
        return self

    def clock(self, to):
        """Reset, then jump to an ISO time or a jump name from data/story/clock.json."""
        mock.post("/clock/reset")
        if to != "start":
            mock.post("/clock/advance", {"to": to})
        return mock.get("/clock")["now"]

    def stop(self):
        mock.BASE = getattr(self, "_old_base", mock.BASE)
        self.proc.terminate()
        self.proc.wait(timeout=5)

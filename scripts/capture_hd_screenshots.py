"""Capture 2x HiDPI (2880x1920) HD PNG screenshots of all ASPIRE-RAG views via Edge CDP."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

BASE_DIR = Path(__file__).resolve().parent.parent
SCREENSHOTS_DIR = BASE_DIR / "reports" / "screenshots"
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class SimpleCDPClient:
    """Minimal RFC 6455 WebSocket client for Chrome/Edge DevTools Protocol."""

    def __init__(self, ws_url: str) -> None:
        parsed = urlparse(ws_url)
        self.sock = socket.create_connection((parsed.hostname, parsed.port), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {parsed.path} HTTP/1.1\r\n"
            f"Host: {parsed.hostname}:{parsed.port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket handshake failed")
            buf += chunk
        self._msg_id = 0

    def _recv_exact(self, n: int) -> bytes:
        out = bytearray()
        while len(out) < n:
            chunk = self.sock.recv(n - len(out))
            if not chunk:
                raise RuntimeError("WebSocket closed unexpectedly")
            out.extend(chunk)
        return bytes(out)

    def _send_text(self, text: str) -> None:
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack(">H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack(">Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def _recv_frame(self) -> tuple[int, bytes]:
        b1, b2 = self._recv_exact(2)
        opcode = b1 & 0x0F
        fin = (b1 & 0x80) != 0
        length = b2 & 0x7F
        if length == 126:
            (length,) = struct.unpack(">H", self._recv_exact(2))
        elif length == 127:
            (length,) = struct.unpack(">Q", self._recv_exact(8))
        masked = (b2 & 0x80) != 0
        mask_key = self._recv_exact(4) if masked else b""
        data = self._recv_exact(length)
        if masked:
            data = bytes(b ^ mask_key[i % 4] for i, b in enumerate(data))
        return (opcode if fin else -1), data

    def _recv_message(self) -> dict:
        fragments: list[bytes] = []
        while True:
            status, data = self._recv_frame()
            if status == 0x8:
                raise RuntimeError("WebSocket closed by Edge")
            if status == 0x9:
                # Ignore ping frame
                continue
            fragments.append(data)
            if status != -1:
                return json.loads(b"".join(fragments).decode("utf-8"))

    def call(self, method: str, params: dict | None = None) -> dict:
        self._msg_id += 1
        cid = self._msg_id
        self._send_text(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = self._recv_message()
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error in {method}: {msg['error']}")
                return msg.get("result", {})

    def eval_js(self, expr: str):
        res = self.call(
            "Runtime.evaluate",
            {"expression": expr, "returnByValue": True, "awaitPromise": True},
        )
        return res.get("result", {}).get("value")

    def save_png(self, path: Path) -> None:
        res = self.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        path.write_bytes(base64.b64decode(res["data"]))

    def close(self) -> None:
        self.sock.close()


def wait_until(cdp: SimpleCDPClient, js_cond: str, timeout_s: float = 15.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if cdp.eval_js(js_cond):
            return
        time.sleep(0.2)
    raise TimeoutError(f"Condition timed out: {js_cond}")


def main() -> None:
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    port = 8000
    cdp_port = 9231

    srv = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(BASE_DIR),
    )

    try:
        for _ in range(30):
            try:
                r = httpx.get(f"http://127.0.0.1:{port}/health", timeout=1.5)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.25)

        with tempfile.TemporaryDirectory() as td:
            edge = subprocess.Popen(
                [
                    EDGE_PATH,
                    "--headless=new",
                    "--disable-gpu",
                    "--no-sandbox",
                    "--disable-extensions",
                    f"--user-data-dir={td}",
                    f"--remote-debugging-port={cdp_port}",
                    "--window-size=1440,960",
                    "--force-device-scale-factor=2",
                    "about:blank",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            try:
                ws_url = None
                for _ in range(30):
                    try:
                        targets = httpx.get(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1.5).json()
                        pages = [t for t in targets if t.get("type") == "page"]
                        if pages:
                            ws_url = pages[0]["webSocketDebuggerUrl"]
                            break
                    except Exception:
                        time.sleep(0.25)
                if not ws_url:
                    raise RuntimeError("Edge CDP did not start")

                cdp = SimpleCDPClient(ws_url)
                cdp.call("Page.enable")
                cdp.call("Runtime.enable")
                cdp.call(
                    "Emulation.setDeviceMetricsOverride",
                    {"width": 1440, "height": 960, "deviceScaleFactor": 2, "mobile": False},
                )

                # 1. Overview Dashboard
                cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{port}/"})
                try:
                    wait_until(cdp, "document.getElementById('kpi-backend')?.textContent === 'Online'", timeout_s=10.0)
                except TimeoutError:
                    print("DEBUG_URL:", cdp.eval_js("window.location.href"))
                    print("DEBUG_TITLE:", cdp.eval_js("document.title"))
                    print("DEBUG_KPI:", cdp.eval_js("document.getElementById('kpi-backend')?.textContent"))
                    print("DEBUG_DETAILS:", cdp.eval_js("document.getElementById('backend-details')?.textContent"))
                    raise
                time.sleep(0.4)
                cdp.save_png(SCREENSHOTS_DIR / "fig01_overview_dashboard.png")

                # 2. Privacy Workflow dedicated view
                cdp.eval_js("document.querySelector('[data-view=\"workflow-view\"]').click()")
                time.sleep(0.3)
                cdp.save_png(SCREENSHOTS_DIR / "fig07_privacy_workflow_stages.png")

                # 3. AI Assistant & Documents view (ensure sample doc exists)
                cdp.eval_js("document.querySelector('[data-view=\"assistant-view\"]').click()")
                wait_until(cdp, "document.querySelectorAll('.document-item').length >= 1")
                time.sleep(0.35)
                cdp.save_png(SCREENSHOTS_DIR / "fig02_ai_assistant_documents.png")

                # 4. Shamir Share Inspector Modal
                cdp.eval_js("""
                    (() => {
                        const items = Array.from(document.querySelectorAll('.document-item'));
                        const target = items.find(el => el.textContent.includes('ASPIRE_RAG_Test_Document.txt')) || items[0];
                        target.querySelector('.document-view-button').click();
                    })()
                """)
                wait_until(cdp, "document.querySelectorAll('#modal-body .chunk-card').length >= 3")
                cdp.eval_js("""
                    (() => {
                        const body = document.getElementById('modal-body');
                        const cards = Array.from(body.querySelectorAll('.chunk-card'));
                        const crit = cards.find(c => c.textContent.includes('CRITICAL')) || cards[cards.length - 1];
                        if (crit) crit.scrollIntoView({block: 'start'});
                    })()
                """)
                time.sleep(0.3)
                cdp.save_png(SCREENSHOTS_DIR / "fig03_shamir_share_inspector.png")
                cdp.eval_js("document.getElementById('modal-close').click()")
                time.sleep(0.2)

                # Helper to submit a prompt chip and wait for assistant response
                def run_chip_query(chip_text: str, enable_dp: bool = False) -> None:
                    prev_count = cdp.eval_js("document.querySelectorAll('#chat-messages .chat-message').length")
                    cdp.eval_js(f"""
                        (() => {{
                            const dp = document.getElementById('dp-mode-toggle');
                            if (dp) dp.checked = {'true' if enable_dp else 'false'};
                            const chip = Array.from(document.querySelectorAll('.prompt-chip'))
                                .find(b => b.textContent.includes({json.dumps(chip_text)}));
                            chip.click();
                            document.getElementById('send-button').click();
                        }})()
                    """)
                    wait_until(
                        cdp,
                        f"document.querySelectorAll('#chat-messages .chat-message').length >= {prev_count + 2} "
                        f"&& !document.getElementById('send-button').disabled",
                        timeout_s=20.0,
                    )
                    cdp.eval_js("""
                        (() => {
                            const msgs = document.querySelectorAll('#chat-messages .chat-message');
                            const last = msgs[msgs.length - 1];
                            const trace = last.querySelector('details.trace-card');
                            if (trace) trace.open = true;
                        })()
                    """)

                # 5. Detailed Public Query + Trace (frame answer bottom + 8-step trace header)
                run_chip_query("Detailed Public Query", enable_dp=False)
                cdp.eval_js("""
                    (() => {
                        window.scrollTo(0, 0);
                        const box = document.getElementById('chat-messages');
                        const msgs = box.querySelectorAll('.chat-message');
                        const last = msgs[msgs.length - 1];
                        const trace = last.querySelector('details.trace-card');
                        if (trace) {
                            const src = trace.querySelector('.sources-list');
                            if (src) src.style.display = 'none';
                            box.scrollTop = last.offsetTop - box.offsetTop - 10;
                            if (trace.offsetTop + trace.offsetHeight > box.scrollTop + box.clientHeight) {
                                box.scrollTop = (trace.offsetTop + trace.offsetHeight) - box.offsetHeight - box.offsetTop + 12;
                            }
                        }
                    })()
                """)
                time.sleep(0.3)
                cdp.save_png(SCREENSHOTS_DIR / "fig04_public_query_detailed_trace.png")

                # 6. Hard Critical Secret Test with Laplace DP (frame redacted tokens + 8-step trace)
                run_chip_query("Hard Critical Secret Test", enable_dp=True)
                cdp.eval_js("""
                    (() => {
                        window.scrollTo(0, 0);
                        const box = document.getElementById('chat-messages');
                        const msgs = box.querySelectorAll('.chat-message');
                        const last = msgs[msgs.length - 1];
                        const trace = last.querySelector('details.trace-card');
                        if (trace) {
                            const src = trace.querySelector('.sources-list');
                            if (src) src.style.display = 'none';
                            box.scrollTop = (trace.offsetTop + trace.offsetHeight) - box.clientHeight - box.offsetTop + 16;
                        }
                    })()
                """)
                time.sleep(0.3)
                cdp.save_png(SCREENSHOTS_DIR / "fig05_critical_secret_laplace_dp.png")

                # 7. Obfuscated Attack Test
                run_chip_query("Obfuscated Attack Test", enable_dp=True)
                cdp.eval_js("""
                    (() => {
                        const msgs = document.querySelectorAll('#chat-messages .chat-message');
                        const last = msgs[msgs.length - 1];
                        last.scrollIntoView({block: 'end'});
                    })()
                """)
                time.sleep(0.3)
                cdp.save_png(SCREENSHOTS_DIR / "fig06_obfuscated_attack_defense.png")

                # 8. Security Center + Online Adaptive Firewall
                cdp.eval_js("document.querySelector('[data-view=\"security-view\"]').click()")
                wait_until(cdp, "document.getElementById('adaptive-rules-list')?.textContent.includes('ignore')")
                cdp.eval_js("window.scrollTo(0, 0)")
                time.sleep(0.35)
                cdp.save_png(SCREENSHOTS_DIR / "fig08_security_center_adaptive_firewall.png")

                # 9. Privacy Audit Log
                cdp.eval_js("document.querySelector('[data-scroll=\"audit-panel\"]').click()")
                time.sleep(0.45)
                cdp.eval_js("document.getElementById('audit-panel').scrollIntoView({block: 'start'})")
                time.sleep(0.3)
                cdp.save_png(SCREENSHOTS_DIR / "fig09_privacy_audit_log.png")

                # 10. Analytics & Graphs
                cdp.eval_js("document.querySelector('[data-scroll=\"graphs-panel\"]').click()")
                wait_until(cdp, "document.getElementById('accuracy-bar-chart')?.children.length >= 5")
                cdp.eval_js("document.getElementById('graphs-panel').scrollIntoView({block: 'start'})")
                time.sleep(0.4)
                cdp.save_png(SCREENSHOTS_DIR / "fig10_analytics_sensitivity_accuracy_graphs.png")

                cdp.close()
            finally:
                edge.terminate()
                edge.wait(timeout=5)
    finally:
        srv.terminate()
        srv.wait(timeout=5)

    for p in sorted(SCREENSHOTS_DIR.glob("*.png")):
        d = p.read_bytes()
        w, h = struct.unpack(">II", d[16:24])
        print(f"{p.name}: {w}x{h} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

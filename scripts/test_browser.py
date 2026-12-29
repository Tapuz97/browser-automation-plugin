"""Keep two clients open in the same directory and verify a real click in each."""
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import json
import shutil
import subprocess


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"""<button onclick="this.textContent='Click verified'">Test</button>""")


@contextmanager
def client(root):
    server = json.loads(Path("mcp.json").read_bytes())["mcpServers"]["playwright"]
    process = subprocess.Popen([shutil.which(server["command"]), *server["args"]], cwd=root,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8")
    sequence = 0

    def request(method, params, notify=False):
        nonlocal sequence
        sequence += 1
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if not notify:
            msg["id"] = sequence
        print(json.dumps(msg), file=process.stdin, flush=True)
        if notify:
            return
        for line in process.stdout:
            response = json.loads(line)
            if response.get("id") == sequence:
                assert "error" not in response, response
                return response["result"]
        raise RuntimeError("MCP disconnected during " + method)

    def tool(name, **args):
        result = request("tools/call", dict(name=name, arguments=args))
        assert not result.get("isError"), result
        return str(result["content"])

    try:
        request("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                   clientInfo=dict(name="browser-check", version="1.0")))
        request("notifications/initialized", {}, True)
        yield tool
    finally:
        process.stdin.close()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.terminate()


with HTTPServer(("127.0.0.1", 0), Fixture) as http, TemporaryDirectory() as root, ExitStack() as stack:
    Thread(target=http.serve_forever, daemon=True).start()
    stack.callback(http.shutdown)
    sessions = []
    for i in range(2):
        tool = stack.enter_context(client(root))
        tool("browser_navigate", url=f"http://127.0.0.1:{http.server_port}/{i}")
        sessions.append(tool)
    for tool in sessions:
        tool("browser_click", target="button")
        assert "Click verified" in tool("browser_snapshot")
        tool("browser_close")
    print("Both concurrent Chrome sessions passed")

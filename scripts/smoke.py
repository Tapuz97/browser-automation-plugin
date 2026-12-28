"""Check the packaged MCP commands in a read-only, credential-free Linux CI job."""
import json
import subprocess
import tempfile
from pathlib import Path


def discover(name, server, cwd):
    with subprocess.Popen(
        [server['command'], *server['args']], cwd=cwd, text=True,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    ) as process:
        def send(method, params, request_id=None):
            message = dict(jsonrpc='2.0', method=method, params=params)
            if request_id is not None:
                message['id'] = request_id
            process.stdin.write(json.dumps(message) + '\n')
            process.stdin.flush()
            if request_id is None:
                return
            for line in process.stdout:
                reply = json.loads(line)
                if reply.get('id') == request_id:
                    return reply['result']
            raise RuntimeError(f'{name} closed before replying to {method}')

        try:
            info = send('initialize', dict(protocolVersion='2025-06-18', capabilities={},
                        clientInfo=dict(name='catalog-check', version='1.0.0')), 1)
            assert info['serverInfo']['name']
            send('notifications/initialized', {})
            tools = send('tools/list', {}, 2)['tools']
            assert tools and all(tool.get('name') for tool in tools)
            print(name, len(tools), 'tools discovered', flush=True)
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()


with tempfile.TemporaryDirectory() as cwd:
    for name, server in json.loads(Path('mcp.json').read_text())['mcpServers'].items():
        discover(name, server, cwd)

subprocess.run(['bash', 'skills/playwright/scripts/playwright_cli.sh', '--version'],
               check=True, timeout=90)

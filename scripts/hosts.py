"""Derive host-specific metadata from the portable plugin and MCP manifests."""
import json
import sys
from pathlib import Path


def manifests():
    plugin = json.loads(Path('plugin.json').read_text(encoding='utf8'))
    ui = plugin['extensions']['com.openai']['interface']
    source = json.loads(Path('mcp.json').read_text(encoding='utf8'))['mcpServers']
    common = {k: plugin[k] for k in ('name', 'description', 'version')}
    metadata = dict(common, author=plugin['author'])
    # Claude discovers skills/ and .mcp.json. Cursor discovers skills/ and mcp.json.
    commands = {name: {k: v for k, v in server.items() if k != 'type'}
                for name, server in source.items()}
    return {
        '.claude-plugin/plugin.json': metadata,
        '.mcp.json': {'mcpServers': commands},
        '.cursor-plugin/plugin.json': dict(metadata, displayName=ui['displayName']),
        'gemini-extension.json': dict(common, mcpServers=commands),
    }


def verify(write=False):
    for file, value in manifests().items():
        path = Path(file)
        if write:
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf8')
        if json.loads(path.read_text(encoding='utf8')) != value:
            raise ValueError('Stale host manifest: ' + file)


if __name__ == '__main__':
    verify(write='--write' in sys.argv)

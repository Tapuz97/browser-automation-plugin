"""Validate Browser Automation offline without executing downloaded code."""
import re
from pathlib import Path
import yaml
from sync import LOCK, SOURCES, PACKAGES, read, version

lock = read(LOCK)
assert set(lock['skills']) == set(SOURCES)
assert set(lock['npm']) == set(PACKAGES)
record = lock['skills']['playwright']
assert record['repository'] == SOURCES['playwright'][0]
for field, length in [('commit', 40), ('license', 40), ('tree', 64)]:
    assert re.fullmatch('[a-f0-9]{%s}' % length, record[field])
for name, package in lock['npm'].items():
    assert (package['repository'], package['license']) == PACKAGES[name]
    version(package['version'])
    assert re.fullmatch('sha512-[a-zA-Z0-9+/]{86}==', package['integrity'])

manifest = read(Path('plugin.json'))
legacy = read(Path('.codex-plugin/plugin.json'))
assert manifest['name'] == 'browser-automation'
version(manifest['version'])
for field in ('name','version','description','author'):
    assert manifest[field] == legacy[field], field
ui = manifest['extensions']['com.openai']['interface']
assert ui == legacy['interface'] and len(ui['shortDescription']) <= 30
assert ui['developerName'] == manifest['author']['name'] == 'OpenAI and Microsoft'
assert legacy['skills'] == './skills/' and legacy['mcpServers'] == './mcp.json'
mcp = read(Path('mcp.json'))['mcpServers']
mcp_version = lock['npm']['@playwright/mcp']['version']
assert mcp == {'playwright': {'type': 'stdio', 'command': 'npx',
    'args':['-y', '@playwright/mcp@'+mcp_version, '--headless', '--browser=chrome', '--isolated']}}

pw = Path('skills/playwright')
assert list(Path('skills').iterdir()) == [pw]
assert all(not p.is_symlink() for p in Path('skills').rglob('*'))
start, header, body = (pw/'SKILL.md').read_text(encoding='utf8').split('---', 2)
skill = yaml.safe_load(header)
assert not start and skill['name'] == 'playwright' and body.strip()
assert isinstance(skill['description'],str) and skill['description'].strip()
assert (pw/'LICENSE.txt').stat().st_size > 10000
assert 'Microsoft' in (pw/'NOTICE.txt').read_text(encoding='utf8')
agent = yaml.safe_load((pw/'agents/openai.yaml').read_text(encoding='utf8'))['interface']
for icon in ['icon_small','icon_large']:
    assert (pw/agent[icon]).is_file()
wrapper = (pw/'scripts/playwright_cli.sh').read_bytes()
assert b'\r' not in wrapper
cli = '@playwright/cli@'+lock['npm']['@playwright/cli']['version']
assert cli.encode() in wrapper and cli in body
print('Browser Automation', manifest['version'], 'passed')

from hosts import verify
verify()

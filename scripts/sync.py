"""Refresh curated sources as data. Never import or run upstream code here."""
import base64
import hashlib
import json
import re
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LOCK = Path('upstream.json')
SOURCES = {'playwright': ('openai/skills', 1103643573, 14957082)}
PACKAGES = {
    '@playwright/mcp': ('microsoft/playwright-mcp', 'Apache-2.0'),
    '@playwright/cli': ('microsoft/playwright-cli', 'Apache-2.0'),
}

def read(f):
    return json.loads(f.read_text(encoding='utf8'))

def save(f, obj):
    f.write_text(json.dumps(obj, indent=2) + '\n', encoding='utf8')

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def api(repo, path):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/{path}'.rstrip('/')], timeout=60))

def version(v):
    require(re.fullmatch(r'\d+\.\d+\.\d+', v), v)
    return tuple(map(int, v.split('.')))

def npm(name, requested, old):
    repo, license_id = PACKAGES[name]
    url = 'https://registry.npmjs.org/' + name.replace('/', '%2F') + '/' + requested
    with urllib.request.urlopen(url, timeout=30) as response:
        data = json.load(response)
    v = data['version']
    require(data['name'] == name and data['license'] == license_id, name)
    require(data['repository']['url'] == f'git+https://github.com/{repo}.git', repo)
    require(requested in ('latest', v) and version(v) >= version(old.get('version','0.0.0')), name)
    integrity = data['dist']['integrity']
    require(re.fullmatch(r'sha512-[a-zA-Z0-9+/]{86}==', integrity), name)
    if old.get('version') == v:
        require(old['integrity'] == integrity, name)
    return dict(version=v, repository=repo, license=license_id, integrity=integrity)

def blob(repo, sha):
    data = base64.b64decode(api(repo, 'git/blobs/' + sha)['content'])
    require(hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest() == sha, sha)
    return data

def source(previous, force=False):
    name = 'playwright'
    repo, repo_id, owner = SOURCES[name]
    info = api(repo, '')
    require((info['id'],info['owner']['id'],info['full_name']) == (repo_id,owner,repo), repo)
    rev = api(repo, 'commits/main')['sha']
    if not force and previous.get('commit') == rev:
        return previous, None
    tree = api(repo, 'git/trees/' + rev + '?recursive=1')
    require(not tree['truncated'], repo)
    entries = {e['path']:e for e in tree['tree']}
    record = dict(repository=repo, commit=rev)
    prefix = 'skills/.curated/playwright/'
    licenses = {'LICENSE.txt':prefix+'LICENSE.txt','NOTICE.txt':prefix+'NOTICE.txt'}
    record['license'] = entries[licenses[next(iter(licenses))]]['sha']
    if previous:
        require(previous['license']==record['license'], 'Review changed license: '+repo)
    files = dict(licenses)
    for path,e in entries.items():
        if not path.startswith(prefix) or e['type']=='tree':
            continue
        rel = path[len(prefix):]
        require(all(re.fullmatch('[A-Za-z0-9_-][A-Za-z0-9_.-]*',part) for part in rel.split('/')), rel)
        require(e['mode'] in ('100644','100755') and e['size']<5000000, rel)
        require(rel in licenses or Path(rel).suffix in ('.md','.yaml','.sh','.svg','.png'),rel)
        files[rel] = path
    require('SKILL.md' in files and len(files)<200,repo)
    ids = {r:entries[p]['sha'] for r,p in files.items()}
    record['tree'] = hashlib.sha256(json.dumps(ids,sort_keys=True).encode()).hexdigest()
    if not force and previous.get('tree') == record['tree']:
        return previous,None
    with ThreadPoolExecutor(5) as pool:
        data = dict(zip(ids,pool.map(lambda sha:blob(repo,sha),ids.values())))
    return record,data

def adapt(files, cli):
    def replace(path, before, after):
        text = files[path].decode()
        require(before in text, 'Review upstream change in '+path)
        files[path] = text.replace(before,after).encode()
    wrapper='scripts/playwright_cli.sh'
    replace(wrapper,'@playwright/cli playwright-cli',f'@playwright/cli@{cli} playwright-cli')
    replace(wrapper,'set -euo pipefail','# 10x-development pins the Microsoft CLI version.\nset -euo pipefail')
    for path in files:
        if path.endswith('.md') and b'$CODEX_HOME/skills/playwright' in files[path]:
            replace(path,'$CODEX_HOME/skills/playwright','${PLAYWRIGHT_SKILL_DIR:?Set to the directory containing the installed Playwright SKILL.md}')
            replace(path,'export PWCLI=', '# Adapted for plugin-relative lookup. Set PLAYWRIGHT_SKILL_DIR to this skill directory.\nexport PWCLI=')
            portable = files[path].decode().splitlines()
            portable = [line for line in portable if not line.startswith(('export CODEX_HOME=', 'User-scoped skills install under '))]
            files[path] = ('\n'.join(portable).replace('@playwright/cli@latest', '@playwright/cli@'+cli)+'\n').encode()
    replace('SKILL.md','# Playwright CLI Skill',f'''# Playwright CLI Skill

10x-development packaging change. Resolve the skill directory from this SKILL.md and set PLAYWRIGHT_SKILL_DIR to that absolute path before using the wrapper. On Windows without Bash use `npx --yes --package @playwright/cli@{cli} playwright-cli` with the same arguments. Use the packaged Playwright MCP for browser tasks when appropriate.''')


def main():
    old = read(LOCK)
    packages = {key: npm(key, 'latest', old['npm'][key]) for key in PACKAGES}
    cli = packages['@playwright/cli']['version']
    record, files = source(old['skills']['playwright'], cli != old['npm']['@playwright/cli']['version'])
    updated = dict(skills={'playwright':record}, npm=packages)
    if updated == old:
        print('Already current')
        return
    if files is not None:
        adapt(files, cli)
        dest = Path('skills/playwright')
        for path in dest.rglob('*'):
            require(not path.is_symlink(), path)
            if path.is_file() and path.relative_to(dest).as_posix() not in files:
                subprocess.run(['git','ls-files','--error-unmatch',str(path)],check=True)
                path.unlink()
        for rel, content in files.items():
            path = dest / rel
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(content if path.suffix == '.png' else content.replace(b'\r\n', b'\n'))
            if path.suffix == '.sh':
                path.chmod(0o755)
    mcp = read(Path('mcp.json'))
    mcp['mcpServers']['playwright']['args'][1] = '@playwright/mcp@'+packages['@playwright/mcp']['version']
    save(Path('mcp.json'), mcp)
    for path in (Path('plugin.json'),Path('.codex-plugin/plugin.json')):
        data = read(path)
        major, minor, patch = version(data['version'])
        data['version'] = f'{major}.{minor}.{patch+1}'
        save(path, data)
    from hosts import verify
    verify(write=True)
    save(LOCK, updated)
    print('Updated Browser Automation', data['version'])

if __name__ == '__main__':
    main()

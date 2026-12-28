"""Verify the exact npm artifacts referenced by the proposed upstream lock."""
import base64
import hashlib
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from sync import LOCK, read, require


def verify_package(item):
    name, entry = item
    filename = name.split('/')[-1] + '-' + entry['version'] + '.tgz'
    url = f'https://registry.npmjs.org/{name}/-/{filename}'
    with urllib.request.urlopen(url, timeout=45) as response:
        require(response.url == url, 'Unexpected archive redirect')
        digest = hashlib.file_digest(response, 'sha512')
    actual = 'sha512-' + base64.b64encode(digest.digest()).decode()
    require(actual == entry['integrity'], f'Archive hash mismatch for {name}')
    print('Verified', name, entry['version'])


lock = read(LOCK)
with ThreadPoolExecutor(2) as pool:
    list(pool.map(verify_package, lock['npm'].items()))

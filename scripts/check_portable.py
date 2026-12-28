"""Validate portable manifests against the published Agent Plugins schemas."""
import json
import urllib.request
from pathlib import Path

from jsonschema import Draft202012Validator

for filename in ('plugin.json', 'mcp.json'):
    data = json.loads(Path(filename).read_text(encoding='utf8'))
    schema_url = 'https://agent-plugins.org/schemas/1.0.0/' + filename.replace('.json', '.schema.json')
    assert data['$schema'] == schema_url
    with urllib.request.urlopen(schema_url, timeout=30) as response:
        schema = json.load(response)
    Draft202012Validator(schema).validate(data)
    print(filename, 'meets Agent Plugins 1.0')

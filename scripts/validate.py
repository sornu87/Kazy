"""Checks the documentation baseline only (not application or SQL execution)."""
import csv,json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
spec=json.loads((root/'contracts/openapi.json').read_text())
assert spec['openapi']=='3.0.3'
schemas=spec['components']['schemas']; ops=[]
for paths in spec['paths'].values():
 for op in paths.values():
  ops.append(op['operationId'])
  assert 'responses' in op
assert len(set(ops))==len(ops)
for ref in re.findall(r'"\$ref":\s*"#/components/schemas/([^"]+)"',json.dumps(spec)):
 assert ref in schemas,ref
rows=list(csv.DictReader((root/'docs/backlog.csv').open()))
assert all(None not in r and all(v is not None for v in r.values()) for r in rows)
ids={r['id'] for r in rows};assert len(ids)==len(rows)
srs=(root/'docs/02-SRS.md').read_text()
req=set(re.findall(r'\b(?:FR|NFR)-\d{2}\b',srs))
for r in rows:
 assert set(r['requirements'].split(';'))<=req,r['id']
 assert all(d in ids for d in r['dependency'].split(';') if d),r['id']
coverage=set().union(*(set(r['requirements'].split(';')) for r in rows))
assert coverage==req,req-coverage
matrix=(root/'docs/09-rastreabilidade.md').read_text()
assert len(re.findall(r'^\| \d{2} ',matrix,re.M))==20
print(f'PASS: {len(ops)} API operations; {len(schemas)} schemas; {len(rows)} backlog items; {len(req)} requirements covered; 20 screen mappings.')

from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'PUBLICATION_MANIFEST.json').read_text())
for name,wanted in manifest.items():
 p=root/name
 assert p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==wanted,name
assert (root/'website/dist/index.html').is_file()
print(f"Verified {len(manifest)} supplied publication files; no scientific experiment executed")

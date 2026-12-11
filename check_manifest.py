"""Validate every packaged file listed in the SHA-256 manifest."""
import hashlib
from pathlib import Path

root = Path(__file__).resolve().parent
expected = {}
for line in (root / 'SHA256SUMS').read_text(encoding='utf-8').splitlines():
    digest, name = line.split('  ', 1)
    if name in expected or Path(name).is_absolute() or '..' in Path(name).parts:
        raise SystemExit(f'Invalid manifest entry: {name}')
    expected[name] = digest
for name, digest in expected.items():
    path = root / name
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise SystemExit(f'Missing file or checksum mismatch: {name}')
print(f'Verified {len(expected)} manifest entries.')

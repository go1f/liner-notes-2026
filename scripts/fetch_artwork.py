"""Download only the example artwork listed in the public source manifest."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

PROJECT = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--manifest', type=Path, default=PROJECT/'data/artwork-sources.json')
ap.add_argument('--root', type=Path, default=PROJECT/'assets')
ap.add_argument('--check', action='store_true', help='Check local assets without networking')
args = ap.parse_args()
for item in json.loads(args.manifest.read_text()):
    rel = Path(item['path'])
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError(f'Unsafe asset path: {rel}')
    path = args.root/rel
    if not args.check and not path.exists():
        if not item['url'].startswith('https://'):
            raise ValueError('Artwork URL must use HTTPS')
        req = Request(item['url'], headers={'User-Agent': 'LINER-NOTES/1.0'})
        with urlopen(req, timeout=30) as response:
            body = response.read(20_000_001)
        if len(body) > 20_000_000:
            raise ValueError('Artwork exceeds 20 MB limit')
        # Validate before writing; never retain a partial download.
        if hashlib.sha256(body).hexdigest() != item['sha256']:
            raise ValueError(f'Source changed for {rel}; verify the image and update the manifest explicitly')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
        raise ValueError(f'Missing or changed artwork: {rel}')
    print(f'OK {rel}')

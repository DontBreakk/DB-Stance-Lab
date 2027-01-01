"""Builds ui/workshop.gz, the furniture of the experimental workshop scenery, from the mockup's working folder.

usage: workshop.py <folder with z/*.glb, t/*.webp, st/*.webp, shots/ph_*.jpg and names4.txt>
File: gzip of [uint32 header length][JSON: [name, size]...][the files, one after the other]."""
import gzip, json, struct, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
def main(src):
    src, files, pics = Path(src), {}, set()
    for n in (src / 'names4.txt').read_text().split():
        b = (src / 'z' / (n + '.glb')).read_bytes(); files['p/%s.glb' % n] = b
        j = json.loads(b[20:20 + struct.unpack('<I', b[12:16])[0]]); pics |= {i['uri'].split('/')[-1] for i in j.get('images', []) if 'uri' in i}
    for p in sorted(pics): files['t/' + p] = (src / 't' / p).read_bytes()
    for p in sorted((src / 'st').iterdir()): files['st/' + p.name] = p.read_bytes()
    for k in 'abcdef': files['ph_%s.jpg' % k] = (src / 'shots' / ('ph_%s.jpg' % k)).read_bytes()
    head = json.dumps([[k, len(v)] for k, v in files.items()], separators=(',', ':')).encode()
    out = ROOT / 'ui' / 'workshop.gz'; out.write_bytes(gzip.compress(struct.pack('<I', len(head)) + head + b''.join(files.values()), 9, mtime=0))
    print('%s: %d files, %.1f MB' % (out.name, len(files), out.stat().st_size / 1e6))
if __name__ == '__main__': main(sys.argv[1])

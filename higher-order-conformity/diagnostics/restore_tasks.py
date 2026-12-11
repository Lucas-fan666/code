from pathlib import Path
import hashlib
p=Path(__file__).resolve().parent/'data'
out=p/'tasks.csv.gz'
h=hashlib.sha256()
with out.open('wb') as dest:
    for suffix in ('part1','part2'):
        with (p/('tasks.csv.gz.'+suffix)).open('rb') as src:
            while block:=src.read(1024*1024):
                h.update(block); dest.write(block)
expected='2267d8b677d0816330cde7608318685c37612976eeb0f4900bf70ee82b1a7b0a'
if h.hexdigest()!=expected:
    out.unlink(missing_ok=True)
    raise RuntimeError('Task table checksum mismatch')
print('Reconstructed',out,'SHA-256',h.hexdigest())

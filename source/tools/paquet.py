"""Fabrique partage/Sonic-Battle-HD.zip : le jeu seul, sans essais, parties ni cartouche. Option --version X : pour les essais de mise a jour."""
import zipfile, pathlib, hashlib, re, sys
R = pathlib.Path(__file__).resolve().parents[1]; v = sys.argv[2] if len(sys.argv) > 2 else None; S = pathlib.Path(sys.argv[3]) if v else R / 'partage/Sonic-Battle-HD.zip'; S.parent.mkdir(exist_ok=True); n = 0
with zipfile.ZipFile(S, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in [R / 'Sonic Battle.exe', R / 'README.txt', *sorted((R / 'app').rglob('*')), *sorted((R / 'runtime').rglob('*'))]:
        if not f.is_file() or '__pycache__' in f.parts or f.relative_to(R).parts[:3] in (('runtime', 'pygame', 'docs'), ('runtime', 'pygame', 'tests'), ('runtime', 'pygame', 'examples')): continue
        b = f.read_bytes(); assert f.suffix.lower() not in ('.gba', '.sav', '.bak', '.srm', '.zip', '.7z') or f.name == 'python312.zip', f
        assert b[0xA0:0xAC] != b'SONIC BATTLE' and hashlib.sha1(b).hexdigest() != '29f19b564020bd4667c33827b39adae7ade74679', f
        if v and f.name == 'maj.py': b = re.sub(rb"VERSION = '[^']+'", b"VERSION = '%s'" % v.encode(), b)
        z.writestr(zipfile.ZipInfo.from_file(f, 'Sonic Battle/' + f.relative_to(R).as_posix()), b, zipfile.ZIP_DEFLATED); n += 1
print(S.name, n, 'fichiers', S.stat().st_size, hashlib.sha256(S.read_bytes()).hexdigest())

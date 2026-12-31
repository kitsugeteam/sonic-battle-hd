"""Icone : la flamme du logo du jeu, en grands pixels."""
import pygame as pg, struct, io, pathlib
T = pathlib.Path(__file__).resolve().parent; q = pg.image.load(str(T.parent / 'app/assets/battle/logo.png')); print(q.get_size())

c = 82; s = pg.Surface((c, c), pg.SRCALPHA); s.blit(q, (12, 0), (109, 2, 58, 82)); out = []
for n in (256, 64, 48, 32, 16):
    b = io.BytesIO(); pg.image.save(pg.transform.scale(s, (n, n)) if n >= c else pg.transform.smoothscale(s, (n, n)), b, 'a.png'); out.append((n, b.getvalue()))
h = struct.pack('<3H', 0, 1, len(out)); o = 6 + 16 * len(out)
for n, d in out: h += struct.pack('<4B2H2I', n % 256, n % 256, 0, 0, 1, 32, len(d), o); o += len(d)
(T / 'icone.ico').write_bytes(h + b''.join(d for _, d in out)); pg.image.save(pg.transform.scale(s, (256, 256)), str(T.parent / 'essais/icone.png')); pg.image.save(pg.transform.scale_by(q, 4), str(T.parent / 'essais/logo.png'))

"""Icone : la flamme du logo du jeu, en grands pixels, dans son rond. En petit, on se rapproche du visage. Ecrit outils/icone.ico et app/assets/icone.ico."""
import pygame as pg, struct, io, pathlib
T = pathlib.Path(__file__).resolve().parent; q = pg.image.load(str(T.parent / 'app/assets/battle/logo.png'))
c = 82; s = pg.Surface((c, c), pg.SRCALPHA); s.blit(q, (12, 0), (109, 2, 58, 82))
for y in range(44, c):                      # les coins du bas appartiennent aux lettres du logo
    for x in range(c):
        if (x - 40.5) ** 2 + (y - 54.5) ** 2 > 29.5 ** 2: s.set_at((x, y), (0, 0, 0, 0))
def dessin(n):
    p = s if n >= 48 else s.subsurface((8, 17, 65, 65))
    return pg.transform.scale(p, (n, n)) if n >= c else pg.transform.smoothscale(p, (n, n))
out = []
for n in (256, 64, 48, 40, 32, 24, 20, 16): b = io.BytesIO(); pg.image.save(dessin(n), b, 'a.png'); out.append((n, b.getvalue()))
h = struct.pack('<3H', 0, 1, len(out)); o = 6 + 16 * len(out)
for n, d in out: h += struct.pack('<4B2H2I', n % 256, n % 256, 0, 0, 1, 32, len(d), o); o += len(d)
for f in (T / 'icone.ico', T.parent / 'app/assets/icone.ico'): f.write_bytes(h + b''.join(d for _, d in out))

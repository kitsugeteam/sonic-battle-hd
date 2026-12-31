"""Lettres elancees, au pixel pres (reprises du menu de World) : etiquettes des joueurs en combat."""
import pygame as pg
from commun import lettres
from commun.langue import trad
BLANC = (255, 255, 255)
_c = {}


def garde(k, f, *a):
    if k not in _c:
        if len(_c) > 1500: _c.clear()
        _c[k] = f(*a)
    return _c[k]


# ---- lettres
def corps(t): return 'petit' if t <= 18 else 'moyen' if t <= 25 else 'grand' if t <= 40 else 'geant'
def _melange(a, b, k): return tuple(int(x + (y - x) * k) for x, y in zip(a, b))
def _lettres(t, coul, bord, ombre, bas, c='moyen'):
    """Aplat en deux tons francs et ombre dure ; jamais de contour (bord ne sert plus qu'a donner la couleur de l'ombre)."""
    s, h, a = lettres.calque(t, c); T = lettres.TAILLES[c][2]; m = pg.mask.from_surface(s, 40); w, H2 = m.get_size(); o = (max(1, T // 2) if T > 2 else 1) if bord or ombre else 0
    z = pg.Surface((w + o, H2 + o), pg.SRCALPHA); peint = lambda q, k, d=0: z.blit(q.to_surface(setcolor=(*k, 255), unsetcolor=(0, 0, 0, 0)), (d, d))
    for d in range(1, o + 1): peint(m, ombre or bord, d)
    peint(m, coul); y = a + h // 2
    if bas or T > 2 and sum(coul) > 380:                          # titres : moitie basse d'un ton plus soutenu, separation nette
        q = pg.mask.Mask((w, H2)); q.draw(pg.mask.Mask((w, H2 - y), fill=True), (0, y)); peint(m.overlap_mask(q, (0, 0)), bas or _melange(coul, (96, 128, 216), .22))
    return z
def _repere(taille, t): s, h, a = lettres.calque(trad(t), corps(taille)); return a + h / 2
def texte(t, taille=18, coul=BLANC, bord=None, ombre=None, bas=None, pente=0):
    t = trad(t); return garde(('t', t, taille, coul, bord, ombre, bas), lambda: _lettres(t, coul, bord, ombre, bas, corps(taille)))

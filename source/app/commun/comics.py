"""Style des menus de Sonic Battle : mur de cubes du jeu, bulles biseautees, encre noire epaisse, lettrage qui danse.
Tout est dessine en petits pixels puis agrandi x3 (ou x2 pour les petits textes), jamais lisse."""
import os
from pathlib import Path
import pygame as pg
from commun import boutons
from commun.langue import trad
L, H, K = 960, 540, 3
ENCRE, BLANC = (33, 33, 33), (255, 251, 255)
ROUGE, BLEU, JAUNE, VIOLET, VERT, GRIS, OR = (238, 57, 82), (0, 148, 222), (255, 204, 0), (132, 74, 214), (0, 160, 120), (92, 100, 132), (240, 160, 0)
_c, _f = {}, {}


def garde(k, f):
    if k not in _c:
        if len(_c) > 900: _c.clear()
        _c[k] = f()
    return _c[k]


def mele(a, b, u): return tuple(int(x + (y - x) * u) for x, y in zip(a, b))
def clair(c): return mele(c, (235, 246, 255), .82)
def fonce(c): return mele(c, (0, 0, 30), .45)


# ---- mur de cubes
def _mur(im, c):
    """Les cinq teintes de la tuile d'origine (64 x 64), refaites autour d'une couleur."""
    P = {(238, 57, 82): c, (205, 41, 74): mele(c, (60, 0, 50), .2), (246, 82, 98): mele(c, BLANC, .12), (255, 123, 131): mele(c, BLANC, .36), (255, 180, 180): mele(c, BLANC, .62)}
    t = pg.Surface((64, 64))
    for y in range(64):
        for x in range(64): t.set_at((x, y), P.get(tuple(im.get_at((x, y)))[:3], c))
    t = pg.transform.scale_by(t, K); s = pg.Surface((L + 192, H + 192))
    for y in range(0, H + 192, 192):
        for x in range(0, L + 192, 192): s.blit(t, (x, y))
    return s.convert() if pg.display.get_surface() else s
def mur(d, im, c, t, x0=0, x1=L, sens=1):
    if im is None: pg.draw.rect(d, c, (x0, 0, x1 - x0, H)); return
    s = garde(('mur', c), lambda: _mur(im, c)); o = d.get_clip(); d.set_clip(pg.Rect(x0, 0, x1 - x0, H).clip(o)); d.blit(s, (-(int(t * 24 * sens) % 192), -(int(t * 12) % 192))); d.set_clip(o)


# ---- formes en petits pixels
def _encre(poly, w, h, e, dessus, ox=0, oy=0):
    """Forme pleine + gros contour noir + ombre noire decalee ; dessus(s, decalage) peint l'interieur."""
    m = e + 1; s = pg.Surface((w + 2 * m + ox, h + 2 * m + oy), pg.SRCALPHA); f = pg.Surface(s.get_size(), pg.SRCALPHA)
    pg.draw.polygon(f, BLANC, [(x + m, y + m) for x, y in poly]); k = pg.mask.from_surface(f); g = pg.mask.Mask(s.get_size())
    for dx in range(-e, e + 1):
        for dy in range(-e, e + 1):
            if abs(dx) + abs(dy) <= e + 1: g.draw(k, (dx, dy))
    o = g.copy()
    for i in range(1, max(ox, oy) + 1): o.draw(g, (min(i, ox), min(i, oy)))
    o.to_surface(s, setcolor=(*ENCRE, 255), unsetcolor=None); q = pg.Surface(s.get_size(), pg.SRCALPHA); dessus(q, m); q.blit(k.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0)), (0, 0), special_flags=pg.BLEND_RGBA_MIN); s.blit(q, (0, 0)); return s, m


def _bulle(w, h, c):
    a = max(3, min(12, h // 3)); P = [(a * .8, 0), (w * .3, 0), (w * .5, 2), (w - a * 1.4, 2), (w - 1, a), (w - a, h - 1), (a * 1.1, h - 1), (0, h - a)]; e = max(1, min(3, h // 12))
    def dessus(s, m):
        t = lambda q: [(x + m, y + m) for x, y in q]; pg.draw.polygon(s, c, t(P)); l, f = clair(c), fonce(c)
        pg.draw.polygon(s, f, t([(0, h - a), (a * 1.1, h), (w - a, h), (w - a * .8, h - 1 - e), (a * 1.4, h - 1 - e), (a * .7, h - a * 1.25)]))
        pg.draw.polygon(s, l, t([(a * .8, 0), (w * .3, 0), (w * .5, 2), (w * .82, 2), (w * .5, 2 + e * .5), (w * .3, e), (a * .8 + e, e + 1), (e, h - a - 1), (0, h - a)]))
    s, m = _encre(P, w, h, 3 if h > 12 else 2, dessus, 1, 2); return pg.transform.scale_by(s, K), m * K
def bulle(d, r, c=BLEU):
    """Panneau du choix des combattants : coins tailles, bord eclaire, base dans l'ombre."""
    x, y, w, h = (int(v) for v in r); s, m = garde(('bulle', w // K, h // K, c), lambda: _bulle(w // K, h // K, c)); d.blit(s, (x - m, y - m))


def _zone(w, h, f, force):
    s = pg.Surface((w, h), pg.SRCALPHA); pg.draw.polygon(s, (20, 0, 10, force), [(x * w, y * h) for x, y in f]); return pg.transform.scale_by(s, K)
TACHE = ((.03, .12), (.3, .04), (.62, 0), (.66, .12), (.97, .06), (1, .55), (.96, .94), (.5, 1), (.44, .9), (.02, .97), (0, .5))
def zone(d, r, f=TACHE, force=110):
    """Le mur assombri par une tache aux bords casses, sous les textes."""
    x, y, w, h = (int(v) for v in r); d.blit(garde(('zone', w // K, h // K, f, force), lambda: _zone(w // K, h // K, f, force)), (x, y))


# ---- lettrage
def _police(n, t):
    if (n, t) not in _f:
        if not pg.font.get_init(): pg.font.init()
        p = os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts', n); _f[n, t] = pg.font.Font(p if os.path.exists(p) else None, t)
    return _f[n, t]
def _titre(t, n, c, k, ombre):
    """Lettres grasses posees de travers, pied grise, contour et ombre a l'encre."""
    f = _police('ariblk.ttf', n); x = 3; L_ = []
    for i, a in enumerate(t):
        m = f.render(a, False, BLANC); z = m.get_bounding_rect(); L_.append((m, x, (0, 1, 0, -1, 1, 0, -1)[(i * 3 + ord(a)) % 7] if n > 9 else 0)); x += max(z.width + 2, n // 3) if a != ' ' else max(3, n // 3)
    h = f.get_height(); s = pg.Surface((x + 5, h + 8), pg.SRCALPHA)
    for m, u, dy in L_: s.blit(m, (u - m.get_bounding_rect().x, 3 + dy))
    k0 = pg.mask.from_surface(s, 100); z = k0.get_bounding_rects(); y0 = min([q.y for q in z] or [0]); y1 = max([q.bottom for q in z] or [1]); g = pg.mask.Mask(s.get_size())
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1): g.draw(k0, (dx, dy))
    o = g.copy()
    for i in range(1, ombre + 1): o.draw(g, (i, i))
    r = o.to_surface(setcolor=(*ENCRE, 255), unsetcolor=(0, 0, 0, 0)); r.blit(k0.to_surface(setcolor=(*c, 255), unsetcolor=(0, 0, 0, 0)), (0, 0)); bas = y1 - max(2, (y1 - y0) // 4)
    r.blit(k0.to_surface(setcolor=(*mele(c, (90, 96, 130), .32), 255), unsetcolor=(0, 0, 0, 0)), (0, bas), (0, bas, *s.get_size())); r = r.subsurface(r.get_bounding_rect()).copy(); return pg.transform.scale_by(r, k)
def lettres(t, n=14, c=BLANC, k=K, ombre=2): t = trad(t); return garde(('titre', t, n, c, k, ombre), lambda: _titre(t, n, c, k, ombre))
def titre(d, t, x, y, n=14, c=BLANC, a='g', k=K, maxi=0, ombre=2):
    """y = milieu de la ligne. maxi : largeur a ne pas depasser (le corps diminue)."""
    s = lettres(t, n, c, k, ombre)
    while maxi and s.get_width() > maxi and n > 9:
        n, k = (n - 1, k) if n > 11 or k < 3 else (15, 2)      # petits corps : pixels x2, plus lisibles
        s = lettres(t, n, c, k, ombre)
    w, h = s.get_size(); d.blit(s, (int(x - (w // 2 if a == 'c' else w if a == 'd' else 0)), int(y - h // 2))); return w
def _petit(t, n, c, k, bord):
    m = pg.mask.from_surface(_police('tahomabd.ttf', n).render(t, False, BLANC)); w, h = m.get_size(); s = pg.Surface((w + 3, h + 3), pg.SRCALPHA)
    if bord:
        for p in ((0, 1), (2, 1), (1, 0), (1, 2), (2, 2), (0, 0), (2, 0), (0, 2), (3, 2), (2, 3)): m.to_surface(s, setcolor=(*ENCRE, 255), unsetcolor=None, dest=p)
    m.to_surface(s, setcolor=(*c, 255), unsetcolor=None, dest=(1, 1)); return pg.transform.scale_by(s, k)
def petit(d, t, x, y, c=BLANC, a='g', n=11, k=2, bord=True, maxi=0):
    t = trad(t)
    while maxi and n > 9 and _police('tahomabd.ttf', n).size(t)[0] * k > maxi: n -= 1
    s = garde(('petit', t, n, c, k, bord), lambda: _petit(t, n, c, k, bord)); w, h = s.get_size(); d.blit(s, (int(x - (w // 2 if a == 'c' else w if a == 'd' else 0)), int(y - h // 2))); return w


# ---- petits signes
def _ecusson(b):
    b = boutons.etiquette(b); dessin = boutons.symbole(b, ENCRE, 9) if b[0] == '*' else None; q = dessin or _police('ariblk.ttf', 9).render(b, False, ENCRE); z = q.get_bounding_rect()
    w = max(17, 9 + (9 if dessin else _police('ariblk.ttf', 9).size(b)[0])); P = [(0, 5), (w * .55, 0), (w - 1, 4), (w - 2, 15), (1, 15)]
    def dessus(s, m): pg.draw.polygon(s, BLANC, [(x + m, y + m) for x, y in P]); pg.draw.rect(s, (168, 172, 190), (m, m + 13, w, 4)); pg.draw.line(s, (168, 172, 190), (m + w - 3, m + 4), (m + w - 3, m + 14), 2)
    s, m = _encre(P, w, 16, 2, dessus); s.blit(q, ((s.get_width() - z.width) // 2 - z.x, m + 9 - z.height // 2 - z.y)); return pg.transform.scale_by(s, 2)
def ecusson(d, b, x, y):
    s = garde(('ecusson', b, boutons.style), lambda: _ecusson(b)); d.blit(s, (int(x), int(y - s.get_height() // 2))); return s.get_width()
def _eclair(g): return pg.transform.scale_by(pg.image.load(str(Path(__file__).parents[1] / f'assets/battle/eclair_{"g" if g else "d"}.png')), K)
def eclair(d, x, y, gauche):
    """Fleche en eclair du jeu ; x, y = centre."""
    s = garde(('eclair', gauche), lambda: _eclair(gauche)); d.blit(s, (int(x - s.get_width() // 2), int(y - s.get_height() // 2)))
def _dechirure(h, c):
    w, h = 40, h // K; g = [(26, 0), (14, h * .2), (22, h * .24), (8, h * .5), (18, h * .55), (4, h * .82), (10, h * .86), (4, h)]; s = pg.Surface((w + 14, h), pg.SRCALPHA)
    pg.draw.polygon(s, ENCRE, [(x + 1, y) for x, y in g] + [(x + 13, y) for x, y in g[::-1]]); pg.draw.polygon(s, c, [(x + 4, y) for x, y in g] + [(x + 9, y) for x, y in g[::-1]]); return pg.transform.scale_by(s, K)
def dechirure(d, x, y0=0, y1=H, c=BLANC):
    """Trait d'eclair vertical qui separe deux camps."""
    s = garde(('dechirure', y1 - y0, c), lambda: _dechirure(y1 - y0, c)); d.blit(s, (int(x - 60), y0))
def contour(im, k, c=BLANC):
    """Perso decoupe : lisere blanc autour du dessin, puis agrandi."""
    m = pg.mask.from_surface(im, 60); w, h = im.get_size(); s = pg.Surface((w + 2, h + 2), pg.SRCALPHA)
    for p in ((0, 1), (2, 1), (1, 0), (1, 2)): m.to_surface(s, setcolor=(*c, 255), unsetcolor=None, dest=p)
    s.blit(im, (1, 1)); return pg.transform.scale_by(s, k)


# ---- cadre commun a tous les ecrans
def entete(d, t, droite=''):
    w = lettres(t, 13).get_width() + 54; F = ((0, 0), (1, 0), (.97, .4), (1, .55), (.96, 1), (.4, .9), (.35, 1), (0, .92)); G = ((.0, 0), (1, 0), (1, .9), (.6, 1), (.55, .88), (.0, .96), (.03, .55), (.0, .4))
    zone(d, (0, 0, w, 60), F, 130); zone(d, (w + 15, 0, L - w - 15, 60), G, 130); titre(d, t, 21, 29, 13)
    if droite: petit(d, droite, L - 18, 27, a='d', n=11)
def bas(d, *touches):
    zone(d, (0, 492, L, 48), ((0, .1), (.2, .02), (.24, .14), (.7, .04), (.74, .16), (1, .06), (1, 1), (0, 1)), 150); x = 12
    for b, t in touches: x += ecusson(d, b, x, 517) + 4; x += petit(d, t, x, 517) + 20
    return x

"""Lettres des menus : la police elancee des Sonic Advance (« SELECT A CHARACTER », « ZONE 1 »), redessinee plus finement.
Chaque taille est tracee a sa propre definition, au pixel franc : une seule epaisseur de trait T partout, coins coupes en escalier,
n et m en arche comme dans la cartouche. Aucun lissage, aucun contour."""
import unicodedata
import pygame as pg
TAILLES = {'petit': (14, 8, 2), 'moyen': (18, 11, 3), 'grand': (26, 15, 4), 'geant': (38, 22, 6)}      # hauteur, largeur, trait
_g, _t = {}, {}


class _Plume:
    def __init__(p, H, W, T, w=None):
        p.H, p.W, p.T = H, w or W, T; p.s = pg.Surface((p.W, H), pg.SRCALPHA); p.M = (H - T) // 2; p.R = p.W - T; p.B = H - T; p.c = max(1, round(T * .7)); p.bout = max(T + 1, round(H * .3))
    def r(p, x, y, w, h, c=(255, 255, 255, 255)): p.s.fill(c, (x, y, w, h))
    def v(p, x, a=0, b=None): p.r(x, a, p.T, (p.H if b is None else b) - a)
    def h(p, y, a=0, b=None): p.r(a, y, (p.W if b is None else b) - a, p.T)
    def coupe(p, *coins, c=None, x0=0, x1=None, y0=0, y1=None):
        """Coin exterieur coupe en marches d'un pixel, coin interieur rempli d'autant : le trait garde son epaisseur."""
        c = c or p.c; x1 = p.W if x1 is None else x1; y1 = p.H if y1 is None else y1; T = p.T
        for k in coins:
            for i in range(c):
                n = c - i; yy = y0 + i if 'h' in k else y1 - 1 - i; yi = y0 + T + i if 'h' in k else y1 - 1 - T - i; m = max(0, n - (1 if T < 4 else 2))
                p.r(x0 if 'g' in k else x1 - n, yy, n, 1, (0, 0, 0, 0))
                if m and T > 2: p.r(x0 + T if 'g' in k else x1 - T - m, yi, m, 1)
    def biais(p, xa, ya, xb, yb):
        """Oblique de meme epaisseur apparente, en escalier regulier ; xa et xb : bord gauche du trait en haut et en bas."""
        L = p.T + max(1, round(p.T * .35)); n = yb - ya
        for i in range(n): p.r(xa + round((xb - xa) * i / max(1, n - 1)), ya + i, L, 1)
        return L


def _dessin(ch, H, W, T):
    large = {'M': W + W // 2 + (T % 2), 'W': W + W // 2 + (T % 2), 'I': T, '1': T * 2 + (T > 2), '.': T, ',': T, ':': T, '!': T, "'": T, ' ': W // 2, '-': W * 2 // 3, '(': T * 2, ')': T * 2, '%': W + T, '&': W + T}.get(ch)
    p = _Plume(H, W, T, large); v, h, r, M, R, B, c, bt = p.v, p.h, p.r, p.M, p.R, p.B, p.coupe, p.bout; W = p.W; Lb = T + max(1, round(T * .35)); E = max(1, T // 2)
    def cran(y=None):                                        # petite encoche a droite de la barre du milieu : B, R, 3, 8
        y = M if y is None else y; r(W - E, y + (T - 1) // 2, E, 1 + (T + 1) % 2, (0, 0, 0, 0))
    if ch == 'A': v(0); v(R); h(0); h(M + 1); c('hg', 'hd')
    elif ch == 'B': v(0); v(R); h(0); h(M); h(B); c('hd', 'bd'); cran()
    elif ch == 'C': v(0); h(0); h(B); v(R, 0, bt); v(R, H - bt); c('hg', 'hd', 'bg', 'bd')
    elif ch == 'D': v(0); v(R); h(0); h(B); c('hd', 'bd')
    elif ch == 'E': v(0); h(0); h(M, 0, W - E - 1); h(B); c('hg', 'bg')
    elif ch == 'F': v(0); h(0); h(M, 0, W - E - 1); c('hg')
    elif ch == 'G': v(0); h(0); h(B); v(R, 0, bt); v(R, M); h(M, W // 2); c('hg', 'hd', 'bg', 'bd')
    elif ch == 'H': v(0); v(R); h(M)
    elif ch == 'I': v(0)
    elif ch == 'J': v(R); h(B); v(0, H - bt); c('bg', 'bd')
    elif ch == 'K': v(0); p.biais(W - Lb, 0, T, M + T); p.biais(T, M, W - Lb, H); r(T, M, 1, T)
    elif ch == 'L': v(0); h(B)
    elif ch == 'M': m = (W - T) // 2; v(0); v(m); v(R); h(0); c('hg', 'hd')
    elif ch == 'N': v(0); v(R); h(0); c('hd')
    elif ch in 'O0': v(0); v(R); h(0); h(B); c('hg', 'hd', 'bg', 'bd')
    elif ch == 'P': v(0); v(R, 0, M + T + 1); h(0); h(M + 1); c('hd'); c('bd', y1=M + T + 1)
    elif ch == 'Q': v(0); v(R); h(0); h(B); c('hg', 'hd', 'bg'); p.biais(W // 2 - 1, M + T, W - Lb, H)
    elif ch == 'R': v(0); v(R); h(0); h(M); c('hd'); cran()
    elif ch in 'S5':
        h(0); v(0, 0, M + T); h(M); v(R, M); h(B)
        if ch == 'S': v(R, 0, bt); c('hg', 'hd')
        v(0, H - bt); c('bg', 'bd'); c('bg', y1=M + T); c('hd', y0=M)
    elif ch == 'T': h(0); v((W - T) // 2)
    elif ch == 'U': v(0); v(R); h(B); c('bg', 'bd')
    elif ch == 'V':
        k = H * 11 // 20; v(0, 0, k); v(R, 0, k); m = (W - Lb) // 2; p.biais(0, k, m, H); p.biais(W - Lb, k, W - Lb - m, H)
    elif ch == 'W': m = (W - T) // 2; v(0); v(m); v(R); h(B); c('bg', 'bd')
    elif ch == 'X': p.biais(0, 0, W - Lb, H); p.biais(W - Lb, 0, 0, H)
    elif ch == 'Y': v(0, 0, M + T); v(R, 0, M + T); h(M); v((W - T) // 2, M); c('bg', 'bd', y1=M + T)
    elif ch == 'Z': h(0); h(B); p.biais(W - Lb, T, 0, B)
    elif ch == '1': v(R); r(0, T // 2 + 1, W, T)
    elif ch == '2': h(0); v(R, 0, M + T); h(M); v(0, M); h(B); v(0, 0, bt); c('hg', 'hd'); c('bd', y1=M + T); c('hg', y0=M)
    elif ch == '3': h(0); v(R); h(M, W // 3); h(B); v(0, 0, bt); v(0, H - bt); c('hg', 'hd', 'bg', 'bd'); cran()
    elif ch == '4': q = H * 2 // 3; v(0, 0, q); h(q - T); v(R - E)
    elif ch == '6': v(0); h(0); v(R, 0, bt); h(M); v(R, M); h(B); c('hg', 'hd', 'bg', 'bd'); c('hd', y0=M)
    elif ch == '7': h(0); v(R, 0, M); p.biais(R - 1, M, W // 3, H)
    elif ch == '8': v(0); v(R); h(0); h(M); h(B); c('hg', 'hd', 'bg', 'bd'); cran(); r(0, M + (T - 1) // 2, E, 1 + (T + 1) % 2, (0, 0, 0, 0))
    elif ch == '9': v(R); v(0, 0, M + T); h(0); h(M); h(B); v(0, H - bt); c('hg', 'hd', 'bg', 'bd'); c('bg', y1=M + T)
    elif ch == '.': r(0, B, T, T)
    elif ch == ',': r(0, B, T, T); r(0, H - 1, max(1, T - 1), 1)
    elif ch == ':': r(0, M - T, T, T); r(0, B - T, T, T)
    elif ch == '!': v(0, 0, H - 2 * T - 1); r(0, B, T, T)
    elif ch == "'": r(0, 0, T, 2 * T)
    elif ch == '-': h(M)
    elif ch == '+': h(M); v((W - T) // 2, M - W // 2 + T // 2, M + W // 2 + T // 2)
    elif ch == '/': p.biais(W - Lb, 0, 0, H)
    elif ch == '%': q = T + 1; r(0, 0, q, q + 1); r(W - q, H - q - 1, q, q + 1); p.biais(W - Lb - 1, 0, 1, H)
    elif ch == '(': v(0); h(0, 0, W); h(B, 0, W); c('hg', 'bg')
    elif ch == ')': v(R); h(0, 0, W); h(B, 0, W); c('hd', 'bd')
    elif ch == '&': n = W - T - 1; v(0, M); h(M, 0, W); h(B, 0, n); v(n - T, M); v(1, 0, M); h(0, 1, n); v(n - T, 0, bt); c('bg'); c('hg', x0=1)
    elif ch == '?': h(0); v(0, 0, bt); v(R, 0, M + T); h(M, (W - T) // 2); v((W - T) // 2, M, H - 2 * T - 1); r((W - T) // 2, B, T, T); c('hg', 'hd'); c('bd', y1=M + T)
    elif ch != ' ': v(0); v(R); h(0); h(B)
    return p.s


def _glyphe(ch, corps):
    if (ch, corps) not in _g: _g[ch, corps] = _dessin(ch, *TAILLES[corps])
    return _g[ch, corps]


def calque(t, corps):
    """(image blanche, hauteur des lettres, place laissee en haut aux accents)."""
    if (t, corps) in _t: return _t[t, corps]
    H, W, T = TAILLES[corps]; dec = [unicodedata.normalize('NFD', c.upper()) for c in t]; ac = any(d[1:] for d in dec); a = 2 * T + 1 if ac else 0; esp = T if T < 3 else T - 1 if T < 6 else T - 2
    g = [_glyphe('/' if d[0] == '\\' else "'" if d[0] == '\u2019' else d[0], corps) for d in dec]; w = max(1, sum(q.get_width() + esp for q in g) - esp); q = max(1, T - 1) if ',' in t else 0; s = pg.Surface((w, a + H + max(a and T, q)), pg.SRCALPHA); x = 0; b = (255, 255, 255, 255)      # q : la queue de la virgule, sous la ligne
    for q, d in zip(g, dec):
        s.blit(q, (x, a)); m = x + q.get_width() // 2; e = T
        if d[0] == ',': s.fill(b, (x, a + H, max(1, T - 1), max(1, T - 1)))       # sans elle, la virgule se lisait comme un point (29/12)
        for k in d[1:]:
            if k == '\u0301': [s.fill(b, (m - e // 2 + (e - 1 - i), i, e, 1)) for i in range(e + (T < 3))]
            elif k == '\u0300': [s.fill(b, (m - e + i, i, e, 1)) for i in range(e + (T < 3))]
            elif k == '\u0302': [s.fill(b, (m - e // 2 - 1 - i, i, e + 1 + 2 * i, 1)) for i in range(e)]; s.fill((0, 0, 0, 0), (m - e // 2, e - 1, max(1, e - 1), 1))
            elif k == '\u0308': s.fill(b, (x, 0, e, e)); s.fill(b, (x + q.get_width() - e, 0, e, e))
            elif k == '\u0327': s.fill(b, (m - e // 2, a + H, e, e - 1)); s.fill(b, (m - e, a + H + e - 1, e + e // 2, 1))
        x += q.get_width() + esp
    if len(_t) > 600: _t.clear()
    _t[t, corps] = s, H, a; return _t[t, corps]

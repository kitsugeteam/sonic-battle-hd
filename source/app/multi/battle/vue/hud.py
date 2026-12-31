"""Barres de vie de l'Arcade : la jauge d'origine (cartouche noir a liseres bleus, orange sur rouge, barre
d'energie), une par combattant aux quatre coins, en miroir a droite, avec sa petite tete et ses manches.
Les dessins (assets/battle/hud) viennent des sprites du jeu : barre_<perso> 128x20, tete_<perso> 16x16.
Rien n'est ecrit dans le jeu : l'ancien affichage est retire de la copie des sprites donnee au rendu."""
import struct
from pathlib import Path
import pygame as pg

import commun; ASSETS = Path(commun.__file__).resolve().parents[1] / 'assets/battle/hud'
ORANGE, ROUGE_PERDU, VERT, NOIR = (255, 164, 0), (189, 16, 0), (0, 255, 0), (0, 0, 0)
BLANC = (255, 255, 255)
CAMPS = ((0, 172, 238), (238, 57, 82), (0, 200, 120), (255, 204, 0))
DEC = 18            # place de la tete, a gauche du cartouche
L, H = 128 + DEC, 28
_bases, _blocs = {}, {}


def masquer(oam):
    """OAM sans la barre du haut ni les points du bas, et vrai si la barre du haut etait la."""
    s, vu = bytearray(oam), False
    for n in range(128):
        a, b, t = struct.unpack_from('<3H', s, n * 8)
        if a & 0x300 or a >> 14 == 3:
            continue
        y, tuile, prio = a & 255, t & 1023, t >> 10 & 3
        haut = prio == 0 and t >> 12 == 14 and 832 <= tuile < 928 and (y < 32 or y >= 232)
        bas = prio == 1 and 916 <= tuile < 976 and 136 <= y < 160
        if haut or bas:
            struct.pack_into('<H', s, n * 8, 0x200)
            vu |= haut
    return bytes(s), vu


def _base(p):
    """(cartouche sans le nom, lettres du nom, rangees de vie, rangee d'energie, tete) d'un perso."""
    if p not in _bases:
        im = pg.image.load(str(ASSETS / f'barre_{p}.png'))
        fond = pg.Surface((128, 20), pg.SRCALPHA)
        fond.blit(im, (0, 0))
        nom = pg.Surface((48, 20), pg.SRCALPHA)
        for y in range(2, 12):
            for x in range(48):
                if tuple(fond.get_at((x, y)))[:3] == (255, 255, 255):
                    nom.set_at((x, y), (255, 255, 255, 255))
                    fond.set_at((x, y), NOIR)
        vie = []            # les quatre rangees en biais de la barre orange
        for y in range(13, 17):
            xs = [x for x in range(10, 128) if tuple(fond.get_at((x, y)))[:3] in (ORANGE, (106, 24, 8))]
            vie.append((y, min(xs), max(xs) + 1))
        piste = [x for x in range(47, 128) if tuple(fond.get_at((x, 8)))[:3] in (VERT, NOIR)]
        a = b = next(x for x in piste if x >= 49)
        while b in piste:
            b += 1
        # le trapeze noir suit la longueur du nom : d colonnes retirees avant sa coupe en biais, rendues plus loin
        # aux barres (rangees du haut seulement : la barre de vie ne bouge pas)
        d = max(0, min(18, 37 - nom.get_bounding_rect().right))
        if d:
            vieux = fond.copy()
            fond.fill((0, 0, 0, 0), (0, 0, 128, 12))
            x = 0
            for x0, large in ((0, 37 - d), (37, 43), *((80, 1),) * d, (80, 48)):
                fond.blit(vieux, (x, 0), (x0, 0, large, 12))
                x += large
        _bases[p] = fond, nom, vie, (a, b), d, pg.image.load(str(ASSETS / f'tete_{p}.png'))
    return _bases[p]


def _lisere(tete, couleur):
    """La tete posee telle quelle, avec un trait d'un pixel qui suit son contour (18 x 18). Pas de case."""
    s = pg.Surface((18, 18), pg.SRCALPHA)
    ombre = pg.mask.from_surface(tete).to_surface(setcolor=couleur, unsetcolor=(0, 0, 0, 0))
    for x, y in ((0, 1), (2, 1), (1, 0), (1, 2)):
        s.blit(ombre, (x, y))
    s.blit(tete, (1, 1))
    return s


def _pieces():
    """La petite piece etoilee de l'affichage d'Advance 2 : gagnee, et la meme eteinte."""
    if 'pieces' not in _bases:
        q = pg.image.load(str(ASSETS / 'piece.png')).convert_alpha() if pg.display.get_surface() else pg.image.load(str(ASSETS / 'piece.png'))
        e = q.copy()
        for y in range(e.get_height()):
            for x in range(e.get_width()):
                r, v, b, a = q.get_at((x, y))
                if a:
                    g = (r * 3 + v * 5 + b * 2) // 10
                    e.set_at((x, y), (16 + g // 5, 28 + g // 5, 64 + g // 4, 255))
        _bases['pieces'] = q, e
    return _bases['pieces']


def _bloc(p, vie, energie, gagnees, cible, camp, droite):
    fond, nom, rangees, (a, b), d, tete = _base(p)
    s = pg.Surface((L, H), pg.SRCALPHA)
    s.blit(fond, (DEC, 0))
    for x in range(DEC):                        # le cartouche se prolonge jusqu'au bord, comme dans le jeu
        s.blit(fond, (x, 0), (0, 0, 1, 20))
    for y, x0, x1 in rangees:
        n = 0 if vie <= 0 else max(1, round((x1 - x0) * min(100, vie) / 100))
        s.fill(ORANGE, (DEC + x0, y, n, 1))
        s.fill(ROUGE_PERDU, (DEC + x0 + n, y, x1 - x0 - n, 1))
    plein = round(min(b - a, energie) * (b - a + d) / (b - a))     # la jauge d'energie s'allonge d'autant
    s.fill(NOIR, (DEC + a - d, 8, b - a + d, 1))
    s.fill(VERT, (DEC + a - d, 8, plein, 1))
    if vie <= 0:
        s.fill((130, 130, 140, 255), special_flags=pg.BLEND_RGBA_MULT)
    if droite:                                  # en miroir ; la tete et le nom restent a l'endroit
        s = pg.transform.flip(s, True, False)
        r = nom.get_bounding_rect()
        s.blit(nom, (L - DEC - 3 - r.right, 0))
    else:
        s.blit(nom, (DEC, 0))
    visage = _lisere(tete, BLANC if camp is None else CAMPS[camp % 4])
    if vie <= 0:
        visage.fill((130, 130, 140, 255), special_flags=pg.BLEND_RGBA_MULT)
    s.blit(visage, (L - 18 if droite else 0, 1))
    oui, non = _pieces()
    for i in range(min(9, max(cible or 0, gagnees))):       # une piece par manche
        x = 2 + i * 9
        s.blit(oui if i < gagnees else non, (L - 8 - x if droite else x, 20))
    return s


def dessiner(out, rect, combattants):
    """combattants : [(perso, vie 0..100, energie en pixels, manches, cible, camp)], joueur en premier.
    rect : la zone 16/9 de l'image de sortie. Pixels francs : agrandissement entier."""
    x0, y0, W, h = rect
    k = max(1, round(h / 240))
    if len({c[5] for c in combattants}) == len(combattants):      # chacun pour soi : lisere blanc ; en equipe : couleur du camp
        combattants = [(*c[:5], None) for c in combattants]
    for i, c in enumerate(combattants[:4]):
        droite, dessous = i & 1, i >> 1
        cle = (*c, droite, k)
        q = _blocs.get(cle)
        if q is None:
            if len(_blocs) > 300:
                _blocs.clear()
            q = _blocs[cle] = pg.transform.scale_by(_bloc(*c, droite), k)
        x = x0 + (W - q.get_width() if droite else 0)
        y = y0 + (h - q.get_height() - 2 * k if dessous else 3 * k)
        out.blit(q, (x, y))


def a_panneau(l, large=232):
    """0 : rien ; 1 : la petite boite du temps ; 2 : le choix des attaques."""
    n = sum(t & 1023 == 852 and t >> 12 == 14 and not t >> 10 & 3 and a & 0x300 != 0x200 and b & 511 < large and 40 < a & 255 < 120 for a, b, t in l); return 2 if n > 5 else int(n > 0)
def sans_panneau(oam):
    """Comme masquer, mais retire aussi le choix des attaques d'un joueur K.O. : la vue commune ne doit montrer que l'arene.
    Tout ce qui est devant (priorite 0) appartient alors au panneau."""
    s, _ = masquer(oam); s = bytearray(s); l = [struct.unpack_from('<3H', s, n * 8) for n in range(128)]
    for n, (a, b, t) in enumerate(l):
        if t & 1023 == 1008 and t >> 12 == 14: struct.pack_into('<H', s, n * 8, 0x200)      # les bandes noires
    p = a_panneau(l, 512)
    if p:
        for n, (a, b, t) in enumerate(l):
            if not t >> 10 & 3: struct.pack_into('<H', s, n * 8, 0x200)
    return bytes(s), bool(p)

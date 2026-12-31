"""Menu pause de l'histoire en HD (francais et anglais) : les sprites de la cartouche sont retires de la copie affichee,
puis le meme menu, redessine, est pose a leur place. Le jeu lui-meme n'est pas touche."""
import struct
from pathlib import Path
import pygame as pg

ASSETS = Path(__file__).resolve().parent.parent / 'assets' / 'battle' / 'pause'
RECT = (68.835, 30.851, 99.330, 98.297)      # place des images, en points GBA : x, y, largeur, hauteur
_images = {}


def retirer(oam):
    """(sprites sans la pause, places) ou (oam, None) hors de la pause. places : decalage en points du
    fond, de CONTINUER et de QUITTER par rapport au dessin (le mot choisi avance de 4 points)."""
    menu, vus = [], {}
    for n in range(128):
        a, b, t = struct.unpack_from('<3H', oam, n * 8)
        if a & 0x300 or t >> 12 != 15 or t >> 10 & 3 or not 832 <= t & 1023 < 1008:
            continue
        menu.append(n)
        vus[t & 1023] = (b & 511, a & 255)
    if not {832, 856, 880, 912} <= vus.keys():
        return oam, None
    s = bytearray(oam)
    for n in menu:
        struct.pack_into('<H', s, n * 8, 0x200)
    ecart = lambda t, x, y: (vus[t][0] - x, vus[t][1] - y)
    return bytes(s), (ecart(880, 71, 32), ecart(832, 67, 78), ecart(856, 71, 100))


def dessiner(out, r, places, en=False):
    """r : le rectangle 16/9 de l'image ; l'ecran GBA y est centre, sur toute la hauteur."""
    x0, y0, w, h = r
    f = h / 160
    gauche = x0 + (w - 240 * f) / 2
    taille = (round(RECT[2] * f), round(RECT[3] * f))
    noms = ('fond', 'continue', 'quit') if en else ('fond', 'continuer', 'quitter')
    if _images.get('taille') != (taille, en):
        _images['taille'] = (taille, en)
        for nom in noms:
            im = pg.image.load(str(ASSETS / ('pause_%s.png' % nom))).convert(pg.Surface((1, 1), pg.SRCALPHA, 32)).premul_alpha()    # convert_alpha() exige un ecran que le hub ne donne pas
            _images[nom] = pg.transform.smoothscale(im, taille)
    for nom, (dx, dy) in zip(noms, places):
        out.blit(_images[nom], (round(gauche + (RECT[0] + dx) * f), round(y0 + (RECT[1] + dy) * f)),
                 special_flags=pg.BLEND_PREMULTIPLIED)

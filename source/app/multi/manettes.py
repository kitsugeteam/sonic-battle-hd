"""Une manette (ou le clavier) par joueur. Lit les manettes que le hub a deja ouvertes ; ne lui prend rien."""
import pygame as pg
from commun.boutons import MANETTE
CLAVIER = {pg.K_UP: 'UP', pg.K_DOWN: 'DOWN', pg.K_LEFT: 'LEFT', pg.K_RIGHT: 'RIGHT', pg.K_z: 'A', pg.K_w: 'A', pg.K_x: 'B', pg.K_a: 'L', pg.K_q: 'L', pg.K_s: 'R', pg.K_RETURN: 'START', pg.K_BACKSPACE: 'SELECT', pg.K_c: 'X', pg.K_v: 'Y', pg.K_ESCAPE: 'PAUSE'}
DIRS = ('LEFT', 'RIGHT', 'UP', 'DOWN')


def d_une(p):
    t = {b for i, b in enumerate(MANETTE) if b and i < p.get_numbuttons() and p.get_button(i)}; x = y = 0
    if p.get_numhats(): x, y = p.get_hat(0)
    if p.get_numaxes() >= 2: ax, ay = p.get_axis(0), p.get_axis(1); x = x or (ax > .5) - (ax < -.5); y = y or (ay < -.5) - (ay > .5)
    if x: t.add('RIGHT' if x > 0 else 'LEFT')
    if y: t.add('UP' if y > 0 else 'DOWN')
    return t


class Manettes:
    """tenus / neufs : {appareil: boutons}. joueurs : appareil de chaque joueur ('clavier', un numero de manette, ou None)."""
    essai = None                    # {appareil: boutons} pour les controles sans fenetre
    def __init__(s, hub): s.h = hub; s.tenus = {}; s.neufs = {}; s.rep = {}; s.joueurs = [None, None]
    def lire(s):
        if s.essai is not None: t = {k: set(v) for k, v in s.essai.items()}
        else:
            k = pg.key.get_pressed(); t = {'clavier': {b for q, b in CLAVIER.items() if k[q]}}
            for i, p in s.h.pads.items():
                try: t[i] = d_une(p)
                except pg.error: pass
        s.neufs = {a: b - s.tenus.get(a, b) for a, b in t.items()}; s.tenus = t
        for a, b in t.items():                                   # repetition douce dans les menus
            for q in DIRS:
                if q in s.neufs[a]: s.rep[a, q] = s.h.t + .38
                elif q in b and s.h.t > s.rep.get((a, q), 9e9): s.neufs[a].add(q); s.rep[a, q] = s.h.t + .13
    def tenu(s, j): return s.tenus.get(s.joueurs[j], set())
    def neuf(s, j): return s.neufs.get(s.joueurs[j], set())
    def tous(s): return set().union(*s.tenus.values()) if s.tenus else set()
    def neuf_tous(s): return set().union(*s.neufs.values()) if s.neufs else set()
    def absent(s, j): return s.joueurs[j] is not None and s.joueurs[j] not in s.tenus
    def nom(s, j): a = s.joueurs[j]; return 'CLAVIER' if a == 'clavier' else 'MANETTE' if a is not None else ''


def jeu(b):
    """Boutons de la manette vers ceux du jeu : X frappe comme B, Y saute comme A (comme dans World)."""
    return {q for q in b if q in ('A', 'B', 'L', 'R', 'UP', 'DOWN', 'LEFT', 'RIGHT')} | ({'B'} if 'X' in b else set()) | ({'A'} if 'Y' in b else set())

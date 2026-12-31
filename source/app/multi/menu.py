"""Multijoueur local : un seul ecran, de 1 a 4 joueurs. Tient ce que multi/battle/menu.py attend ; les ecrans sont les siens."""
import time
import pygame as pg
from commun import comics as C
from commun.comics import L, H, BLANC, JAUNE
from multi import scores
from multi.manettes import Manettes
from multi.battle import menu as B
OK = {'A', 'START'}


class Son:
    """La console du joueur 1 seulement (toutes ensemble feraient un echo)."""
    def __init__(s, c): s.c = c
    pcm = property(lambda s: s.c.p[0].pcm); hz = property(lambda s: s.c.p[0].hz); fps = property(lambda s: s.c.p[0].fps)


class Multi:
    choix_jeu = None               # ce que rend « B » au premier ecran : la fin du mode
    def __init__(s, hub):
        s.h = hub; s.m = Manettes(hub); s.s = scores.charger(); s.charge = None; s.graine = None; s.n = 1; s.course = B.Combat(1); s.bat = B.Battle(s)
    fin = property(lambda s: s.h.fin)
    def ecrans(s):
        s.m.tenus = {}; etape = s.bat.rejoindre
        try:
            while etape and not s.fin: etape = yield from etape()
        finally:
            s.charge = None
            try: s.course.fermer()
            finally: s.h.son.close(); s.h.son.hz = 0
    def tic(s):
        """A chaque image d'un menu : manettes, et les consoles s'allument en douce derriere."""
        s.m.lire(); t = time.perf_counter()
        if s.charge is None and not s.course.pret: s.charge = s.course.ouvrir()
        while s.charge is not None and time.perf_counter() - t < .007:
            if next(s.charge, None) is None: s.charge = None
        if s.course.g and s.charge is not None:
            for x in s.course.p: x.pcm.clear()
    def debranchee(s, j):
        """Manette perdue : le combat attend. Le joueur reprend avec celle sur laquelle il appuie."""
        h = s.h; f = h.flou()
        while not s.fin:
            d = h.d; d.blit(f, (0, 0)); C.zone(d, (60, 150, 840, 240), force=170); C.titre(d, f'MANETTE DU JOUEUR {j + 1} DÉBRANCHÉE', L // 2, 210, 14, JAUNE, 'c', maxi=760); C.petit(d, 'REBRANCHE-LA, PUIS APPUIE SUR A', L // 2, 276, BLANC, 'c'); C.petit(d, 'B SUR UNE AUTRE MANETTE : RETOUR AU MENU', L // 2, 320, BLANC, 'c'); yield d
            s.m.lire()
            for a, n in s.m.neufs.items():
                if a not in [q for i, q in enumerate(s.m.joueurs) if i != j] and n & OK: s.m.joueurs[j] = a; h.joue('ok'); return 'reprendre'
                if n & {'B', 'PAUSE'}: h.joue('retour'); return 'carte'

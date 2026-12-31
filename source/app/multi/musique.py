"""La fin d'une epreuve a l'oreille : le jingle une fois, puis la musique des scores en boucle, jamais les deux ensemble.
Advance 1 et 3 ont leur propre fanfare : elle va jusqu'au bout pendant que les resultats s'affichent, et remplace le jingle."""
from pathlib import Path
import pygame as pg
import commun
JINGLE = Path(commun.__path__[0]).resolve().parent / 'assets' / 'son' / 'fin_jingle.wav'
FANFARES = {}


class Fin:
    """A creer quand l'epreuve s'arrete, puis pas() a chaque image des resultats et quitter() en partant."""
    def __init__(s, h, c, son=None, jeu=None):
        s.h, s.c, s.son = h, c, son; s.canal = None; s.joue = s.lance = False
        s.reste = max(0, FANFARES[jeu] - (c.f - c.depuis)) if jeu in FANFARES and (len(c.p) == 2 or None not in c.arrivee) else 0      # a trois ou quatre, la cartouche attend le dernier ; course coupee avant : pas de fanfare
        if not s.reste: s.couper()
    def couper(s):
        for x in s.c.p: x.pcm.clear()
        s.h.son.close(); s.h.son.hz = 0
    def pas(s):
        h = s.h
        if s.reste:
            s.c.g.trame([()] * len(s.c.p)); [x.pcm.clear() for x in s.c.p[1:]]; h.pousse(s.son); s.reste -= 1
            if not s.reste: s.couper(); s.joue = s.lance = True; h.fond_musical('scores')
        elif not s.joue: s.joue = True; s.jingle()
        elif not s.lance and not (s.canal and s.canal.get_busy()): s.lance = True; h.fond_musical('scores')
    def jingle(s):
        h = s.h
        if h.muet: return
        try:
            q = h.sons.get('fin_jingle')
            if q is None: q = h.sons['fin_jingle'] = pg.mixer.Sound(str(JINGLE))
            q.set_volume(h.VOL_MUS); s.canal = q.play()
        except (pg.error, OSError): pass      # sans jingle, les scores suivent aussitot
    def quitter(s):
        if s.reste: s.reste = 0; s.couper()
        if s.canal and s.canal.get_sound() is s.h.sons.get('fin_jingle'): s.canal.fadeout(250)
        s.canal = None; s.lance = True

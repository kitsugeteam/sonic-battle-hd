"""Consoles reliees dans un seul programme : une copie du coeur par joueur, cable Link officiel de mGBA. ROM lues seulement ; aucune sauvegarde ecrite ici."""
import ctypes as c
from pathlib import Path
ICI = Path(__file__).resolve().parent
NOMS = ('A', 'B', 'SELECT', 'START', 'RIGHT', 'LEFT', 'UP', 'DOWN', 'R', 'L')


def masque(b): return sum(1 << i for i, k in enumerate(NOMS) if k in b)


class Groupe:
    """n consoles branchees ensemble. trame(boutons par joueur) avance tout le monde d'une image."""
    def trame(s, touches):
        for x, b in zip(s.p, touches): x.d.lien_touches(sum(1 << i for i, k in enumerate(NOMS) if k in b))      # tout le monde appuie avant que le premier n'avance
        for x, b in zip(s.p, touches): x.trame(b)
    def vite(s, touches, j, zones, fin, val):
        """Beaucoup d'images d'un coup, sans dessin ni son (le programme reste libre pendant ce temps). touches : une liste (masque joueur 1, masque joueur 2...) par image ;
        zones : (adresse, taille) a relever chez le joueur j. S'arrete quand l'octet fin n'est plus a val. Rend (images faites, octets releves)."""
        n = len(touches); T = (c.c_uint16 * (n * s.n))(*[q for t in touches for q in t]); nz = len(zones); tot = sum(l for _, l in zones); o = c.create_string_buffer(n * tot + 1); f = s.p[0].d.lien_vite
        f.argtypes = [c.c_void_p, c.c_int, c.c_int, c.c_void_p, c.c_void_p, c.c_int, c.c_void_p, c.c_uint32, c.c_int]
        k = f(T, n, j, (c.c_uint32 * nz)(*[a for a, _ in zones]), (c.c_int * nz)(*[l for _, l in zones]), nz, o, fin, val); return k, o.raw[:k * tot]
    def etat(s): return [x.etat() for x in s.p]
    def charger(s, e):
        for x, y in zip(s.p, e): x.charger_etat(y); x.d.lien_recaler()
        for x in s.p: x.pcm.clear()
    def joue(s, script):
        """« w60 START 1:A 2:RIGHT*30 » : w = attendre, sans numero = tout le monde. Generateur : rend la main a chaque image."""
        for mot in script.split():
            if mot[0] == 'w' and mot[1:].isdigit():
                for _ in range(int(mot[1:])): s.trame([()] * s.n); yield
                continue
            qui, _, quoi = mot.rpartition(':'); quoi, _, duree = quoi.partition('*'); qui = [int(q) - 1 for q in qui.split(',')] if qui else range(s.n); b = quoi.split('+')
            for _ in range(int(duree or 4)): s.trame([b if i in qui else () for i in range(s.n)]); yield
            if not duree:
                for _ in range(8): s.trame([()] * s.n); yield
    def fermer(s):
        if s.lie:
            for x in s.p: x.d.lien_debrancher()
            for x in s.p: x.fermer()
            s.lie = False

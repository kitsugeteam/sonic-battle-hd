"""Un combat de Sonic Battle, de 1 a 4 joueurs, sur un seul grand ecran. Les places vides sont tenues par les ordinateurs de la cartouche.
Tout le monde est toujours visible : une camera commune, donnee aux consoles a la place de celle du jeu ; rien d'autre du combat n'est touche."""
import struct
import pygame as pg
from commun.advance import texte
from multi.battle.consoles import Consoles, KO, HAUTEUR, H_ORIGINE
from multi.battle.vue import rendu, hud

PERSOS = ('sonic', 'tails', 'knuckles', 'shadow', 'rouge', 'amy', 'cream', 'gamma', 'chaos', 'emerl')      # dans l'ordre du jeu ; 10 = personne
OUVERTURE = 'w600 START w100 A A START w250 A w20 START w250 RIGHT w60 A w200 A w200'
CHOIX, INTRO, DUEL = 0x801a899, 0x801ad39, 0x801b395                          # ecrans du jeu : choix des attaques, presentation, combat
ECRAN, CASES, ARENE, FORCE, REGLE, NB_KO, CACHES, SCORES = 0x3002030, 0x300524c, 0x3001623, 0x3002608, 0x3002600, 0x3002601, 0x3002189, 0x3001647
EQUIPES, CAMPS = 0x3002604, 0x3005268
FICHE, PAS = 0x1c40, 0xfc                    # un combattant : x, y, hauteur ; +0xbe vie x 256, +0xc2 barre, +0x94 energie
ANGLE, CX, CY, ZOOM = 0x3001b08, 0x3001b2c, 0x30016c0, 0x3001b04
ETENDUE = ((4864, 4864), (3328, 3328), (3840, 3840), (3840, 3840), (4864, 4864), (5995, 3072), (3072, 3072), (7936, 1792), (4352, 4352), (4096, 4096))      # demi-largeur et demi-hauteur ou l'on peut marcher, mesurees
CJ = ((224, 40, 32), (24, 96, 232), (24, 152, 64), (216, 136, 0)); GRIS = (96, 92, 112)


class Combat:
    DUREE = 2350
    def __init__(s, n=2): s.n = n; s.g = s.menu = None; s.cam = None; s.f = 0; s.depuis = None
    pret = property(lambda s: s.menu is not None); p = property(lambda s: s.g.p if s.g else ())
    # ---- avant le combat
    def ouvrir(s):
        if s.pret: return
        s.g = Consoles(s.n); i = 0
        for _ in s.g.joue(OUVERTURE): i += 1; yield min(.99, i / s.DUREE)
        s.menu = s.g.etat(); s.vue = rendu.Camera(s.g.p[0]); s.vue.sans_hud = True
    def preparer(s, persos, arene, ko, force, camps=None):
        """persos : les joueurs d'abord, puis les ordinateurs. camps : un numero par combattant, ou None (chacun pour soi)."""
        yield from s.ouvrir(); g = s.g; g.charger(s.menu); s.persos = list(persos); s.nb = len(persos); s.arene, s.ko, s.camps = arene, ko, camps and list(camps); i = 0
        g.ecrire(CACHES, g.p[0].lire(CACHES) | 6); g.ecrire(0x8000000 + KO, ko)
        for j in range(4): g.ecrire(CASES + j, PERSOS.index(persos[j]) if j < s.nb else 10); g.ecrire(CAMPS + j, 2 if camps and j < s.nb and camps[j] != camps[0] else 0)
        g.ecrire(EQUIPES, int(bool(camps))); g.ecrire(ARENE, arene); g.ecrire(FORCE, force); g.ecrire(REGLE, 0); g.ecrire(NB_KO, 0); s.centre = [0.0, 0.0, 330.0]; s.f = 0; s.depuis = None; s.morts = [0] * 4; s.scores = [0] * 4; s.gagnants = None
        for i in range(1500):
            s.viser(); g.trame([{'A'} if i % 40 < 4 and s.ecran != CHOIX else ()] * s.n); yield min(.97, i / 420)
            if s.ecran == CHOIX: break
        else: raise RuntimeError('le combat ne demarre pas')
        for _ in range(40): s.viser(); g.trame([()] * s.n); yield .98
        s.vue.reset(); s.lire()
    ecran = property(lambda s: s.g.p[0].lire(ECRAN, 4))
    # ---- pendant
    def chez(s, i):
        """La console qui tient la vie d'un combattant (les autres n'en ont qu'un reflet) : la sienne ; pour les ordinateurs des places 3 et 4, la 1 et la 2."""
        return i if i < s.n else 0 if s.n == 1 else i - 2
    def lire(s):
        R = [x.bloc(0x3000000) for x in s.g.p]; r = s.ram = R[0]; s.scores = list(r[0x1647:0x164b]); s.ou = [struct.unpack_from('<3h', r, FICHE + PAS * i) for i in range(s.nb)]
        s.vies = [struct.unpack_from('<H', R[s.chez(i)], FICHE + PAS * i + 0xbe)[0] / 256 for i in range(s.nb)]; s.jauges = [(min(100, struct.unpack_from('<H', R[s.chez(i)], FICHE + PAS * i + 0xc2)[0]), R[s.chez(i)][FICHE + PAS * i + 0x94]) for i in range(s.nb)]; s.morts = [m + 1 if v <= 0 else 0 for m, v in zip(s.morts, s.vies)]; s.choisit = [panneau(x.bloc(0x7000000)) for x in s.g.p]
    def viser(s):
        """Le centre et le recul, amortis : tous les combattants debout dans l'image, l'arene entiere s'il le faut."""
        x, y, z = s.centre; g = s.g; g.ecrire(ANGLE, 0, 2); g.ecrire(CX, int(x) & 0xffff, 2); g.ecrire(CY, int(y) & 0xffff, 2); g.ecrire(ZOOM, int(z), 2); g.ecrire(HAUTEUR, H_ORIGINE, 2)
    def suivre(s):
        l = [q for q, m in zip(s.ou, s.morts) if m < 60] or s.ou
        if s.ecran == CHOIX: x, y, z = 0, 0, 330
        else:
            a, b, c_, d = min(q[0] for q in l), max(q[0] for q in l), min(q[1] - 1.5 * q[2] for q in l), max(q[1] for q in l); x, y = (a + b) / 2, (c_ + d) / 2
            z = max(210, min(470, 280 * 8192 / max(1, b - a), 108 * 8192 * 2.133 / max(1, d - c_)))
            y -= 20 * 8192 * 2.133 / z; m = [max(0, e + 500 - v * 8192 / z) for e, v in zip(ETENDUE[s.arene], (190, 100 * 2.133))]; x, y = max(-m[0], min(m[0], x)), max(-m[1] - 1700, min(m[1], y))      # le bord de l'arene reste au bord de l'image
        q = s.centre; q[0] += (x - q[0]) * .09; q[1] += (y - q[1]) * .09; q[2] += (z - q[2]) * (.10 if z < q[2] else .03)
    def pas(s, touches):
        s.suivre(); s.viser(); fini = s.depuis is not None; s.g.trame([() if fini else set(b) - {'START', 'SELECT'} for b in touches]); s.f += 1; s.lire()
        if not fini and s.ecran not in (CHOIX, INTRO):
            camps = s.camps or range(s.nb); t = {}
            for c, v in zip(camps, s.scores): t[c] = t.get(c, 0) + v
            if max(t.values()) >= s.ko: h = max(t, key=t.get); s.gagnants = [i for i, c in enumerate(camps) if c == h]; s.depuis = s.f
    # ---- l'image
    def point(s, i, W, H):
        """Ou se trouve la tete du combattant i dans l'image."""
        x, y, z = s.ou[i]; cx, cy, zo = s.vus; k = s.vue.vue * H / 576 / 160; return W / 2 + (x - cx) * zo / 8192 * k, H / 2 + ((y - cy) * zo * 256 / 546 / 8192 - z * zo / 512 / 8 - 40) * k
    def image(s, taille, noms=None):
        W, H = taille; r = s.ram; s.vus = [struct.unpack_from('<h', r, a - 0x3000000)[0] for a in (CX, CY, ZOOM)]; s.vue.vue = 400; e = s.vue.rendre(taille)
        if e is None: e = pg.Surface(taille, 0, 32); return e
        k = max(1, round(H / 240)); choix = s.ecran == CHOIX
        if choix: s.grille(e, k)
        else:
            for i in range(s.nb):
                if s.morts[i] < 20: s.repere(e, i, k, noms)
            if s.ecran == DUEL: s.barres(e, k)
        return e
    def etiquette(s, i, noms=None): return f'J{i + 1}' if i < s.n else 'ORDI'
    def repere(s, e, i, k, noms):
        x, y = s.point(i, *e.get_size()); q = texte(s.etiquette(i), 9 * k, tuple(min(255, v + 90) for v in CJ[i]) if i < s.n else (200, 200, 210), (0, 0, 0)); w, h = q.get_size(); W, H = e.get_size(); e.blit(q, (max(2, min(W - w - 2, round(x) - w // 2)), max(2, min(H - h - 2, round(y) - h))))
    def barres(s, e, k):
        c = [(p, *s.jauges[i], s.scores[i], s.ko if s.ko <= 5 else None, (0 if s.camps[i] == s.camps[0] else 1) if s.camps else i) for i, p in enumerate(s.persos)]
        hud.dessiner(e, (0, 0, *e.get_size()), c)
        for i in range(s.n):
            if s.choisit[i]: q = s.panneau(i, k); W, H = e.get_size(); e.blit(q, (0 if i % 2 == 0 else W - q.get_width(), 30 * k if i < 2 else H - 32 * k - q.get_height()))
    def panneau(s, i, k):
        """Apres un K.O. : les trois attaques et le temps qui reste, pris sur la console du joueur."""
        o = s.g.p[i].image(); k = max(1, k - 1)
        if s.choisit[i] == 1: r = pg.Surface((48 * k, 48 * k)); r.fill(CJ[i]); r.blit(pg.transform.scale_by(o.subsurface((0, 56, 44, 44)), k), (2 * k, 2 * k)); return r
        q = pg.Surface((180, 62)); q.blit(o, (0, 0), (0, 49, 134, 62)); q.blit(o, (134, 0), (190, 49, 46, 62)); r = pg.Surface((184 * k, 66 * k)); r.fill(CJ[i]); r.blit(pg.transform.scale_by(q, k), (2 * k, 2 * k)); return r
    def grille(s, e, k):
        """Avant le combat : le panneau du jeu de chaque joueur, entier."""
        W, H = e.get_size(); z = max(1, W // 480 + (s.n < 3)); w, h = 236 * z, 64 * z
        for i in range(s.n):
            x, y = (W // 2, H * (2 * i + 1) // (2 * s.n)) if s.n <= 2 else (W // 4 + i % 2 * W // 2, H // 4 + i // 2 * H // 2); r = pg.Rect(0, 0, w, h); r.center = x, y; q = s.g.p[i].image().subsurface((0, 47, 236, 64)); e.fill(CJ[i], r.inflate(4 * k, 4 * k))
            if s.choisit[i] == 2: e.blit(pg.transform.scale_by(q, z), r)
            else: e.fill((0, 0, 0), r); t = texte('PRÊT !', 12 * k, (255, 224, 0), (0, 0, 0)); e.blit(t, t.get_rect(center=r.center))
            t = texte(f'JOUEUR {i + 1}', 9 * k, (255, 255, 255), (0, 0, 0)); e.blit(t, (r.x + 4 * k, r.y - t.get_height() // 2 - 2 * k))
        t = texte('GAUCHE / DROITE : CHANGER      A : VALIDER', 9 * k, (255, 255, 255), (0, 0, 0)); e.blit(t, t.get_rect(midbottom=(W // 2, H - 4 * k)))
    def fermer(s):
        if s.g: s.g.fermer(); s.g = s.menu = None


def panneau(oam):
    """Vrai si la console montre le choix des attaques (le fond du panneau : tuile 844 ou 852, palette 14, devant tout)."""
    return hud.a_panneau(struct.unpack_from('<3H', oam, n * 8) for n in range(128))

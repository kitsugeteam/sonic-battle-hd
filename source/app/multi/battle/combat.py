"""Un combat de Sonic Battle, de 1 a 4 joueurs, sur un seul grand ecran. Les places vides sont tenues par les ordinateurs de la cartouche.
Une camera commune, donnee aux consoles a la place de celle du jeu : tout le monde est toujours visible, ordinateurs compris ; en duel, elle se rapproche et pivote comme celle de la cartouche ; rien d'autre du combat n'est touche."""
import math, struct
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
SAUT = 108              # points de la console : tete (44) et saut (64)
PRES = 512                                   # le zoom de la cartouche en combat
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
        g.ecrire(EQUIPES, int(bool(camps))); g.ecrire(ARENE, arene); g.ecrire(FORCE, force); g.ecrire(REGLE, 0); g.ecrire(NB_KO, 0); s.centre = [0.0, 0.0, 330.0]; s.base = s.centre[:]; s.leve = s.elan = 0.0; s.angle = 0.0; s.f = 0; s.depuis = None; s.morts = [0] * 4; s.scores = [0] * 4; s.gagnants = None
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
        """Le centre, le recul et l'angle, amortis. Au-dela du zoom de la cartouche (512), c'est la vue qui se rapproche."""
        x, y, z = s.centre; g = s.g; g.ecrire(ANGLE, int(s.angle) & 0x1fff, 2); g.ecrire(CX, int(x) & 0xffff, 2); g.ecrire(CY, int(y) & 0xffff, 2); g.ecrire(ZOOM, int(min(PRES, z)), 2); g.ecrire(HAUTEUR, H_ORIGINE, 2)
    def cadres(s):
        """Qui la camera doit montrer : tous les combattants debout, ordinateurs compris."""
        return [i for i in range(s.nb) if s.morts[i] < 60] or list(range(s.nb))
    def suivre(s):
        l = [s.ou[i] for i in s.cadres()]; proche = s.nb <= 2; angle = 0
        if s.ecran == CHOIX: x, y, z = 0, 0, 330
        else:
            if proche: angle = -(min(q[0] for q in l) + max(q[0] for q in l)) / 16      # regle de la cartouche : un huitieme de la place du heros ; ici, du milieu des joueurs
            t = s.angle * math.tau / 8192; co, si = math.cos(t), math.sin(t); v = [(x * co - y * si, x * si + y * co, h) for x, y, h in l]
            a, b, c_, d = min(q[0] for q in v), max(q[0] for q in v), min(q[1] - 1.5 * q[2] for q in v), max(q[1] for q in v); x, y = (a + b) / 2, (c_ + d) / 2
            z = max(200, min(PRES * 1.14 if proche else 470, 280 * 8192 / max(1, b - a), 100 * 8192 * 2.133 / max(1, d - c_)))
            y -= 20 * 8192 * 2.133 / z; x, y = x * co + y * si, y * co - x * si
            m = [max(0, e + 500 - v * 8192 / z) for e, v in zip(ETENDUE[s.arene], (190, 100 * 2.133))]; x, y = max(-m[0], min(m[0], x)), max(-m[1] - 1700, min(m[1], y))      # le bord de l'arene reste au bord de l'image
            u, w, k = x * co - y * si, x * si + y * co, 8192 / z; bord = 115.2 * min(1, PRES / z)      # mais les joueurs passent avant le bord : jamais sous les barres ni hors de l'image
            if proche: u = max(b - 150 * k, min(a + 150 * k, u))
            w = max(d - (bord - 12) * 2.133 * k, min(min(q[1] for q in v) + (bord - SAUT) * 2.133 * k, w)); x, y = u * co + w * si, w * co - u * si      # la place d'un saut reste libre au-dessus de celui du fond
        q = s.base; q[0] += (x - q[0]) * .09; q[1] += (y - q[1]) * .09; q[2] += (z - q[2]) * (.10 if z < q[2] else .05 if proche else .03); s.angle += (angle - s.angle) * .09; s.centre[:] = q; s.lever(l)
    def lever(s, l):
        """Un joueur projete plus haut qu'un saut : la camera se leve doucement pour garder sa tete visible, sans cacher celui du bas."""
        if s.ecran == CHOIX: s.leve = s.elan = 0.0; return
        t = s.angle * math.tau / 8192; co, si = math.cos(t), math.sin(t); u = s.base[2] / 8192 / 2.133; w = (s.base[0] * si + s.base[1] * co) * u; bord = 115.2 * min(1, PRES / s.base[2])
        p = [(x * si + y * co) * u for x, y, h in l]; but = max(0, min(max(w + 44 - bord + q[2] - y for q, y in zip(l, p)), bord - 5 + w - max(p)))      # points de la console
        s.elan += max(-.4, min(.8, max(-2, min(4, (but - s.leve) * .15)) - s.elan)); s.leve = max(0.0, s.leve + s.elan); s.centre[0] -= s.leve / u * si; s.centre[1] -= s.leve / u * co
    def pas(s, touches):
        s.suivre(); s.viser(); fini = s.depuis is not None; s.g.trame([() if fini else set(b) - {'START', 'SELECT'} for b in touches]); s.f += 1; s.lire()
        if not fini and s.ecran not in (CHOIX, INTRO):
            camps = s.camps or range(s.nb); t = {}
            for c, v in zip(camps, s.scores): t[c] = t.get(c, 0) + v
            if max(t.values()) >= s.ko: h = max(t, key=t.get); s.gagnants = [i for i, c in enumerate(camps) if c == h]; s.depuis = s.f
    # ---- l'image
    def point(s, i, W, H):
        """Ou se trouve la tete du combattant i dans l'image."""
        x, y, z = s.ou[i]; cx, cy, zo, t = s.vus; k = s.vue.vue * H / 576 / 160; co, si = math.cos(t * math.tau / 8192), math.sin(t * math.tau / 8192); x, y = (x - cx) * co - (y - cy) * si, (x - cx) * si + (y - cy) * co
        return W / 2 + x * zo / 8192 * k, H / 2 + (y * zo * 256 / 546 / 8192 - z - 40) * k      # la console leve d'un point par unite de hauteur, quel que soit le zoom
    def image(s, taille, noms=None):
        W, H = taille; r = s.ram; s.vus = [struct.unpack_from('<h', r, a - 0x3000000)[0] for a in (CX, CY, ZOOM, ANGLE)]; s.vue.vue = round(400 * max(1, s.centre[2] / PRES)); e = s.vue.rendre(taille)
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
            if s.choisit[i]: q = s.panneau(i, max(1, k - 1)); W, H = e.get_size(); e.blit(q, (0 if i % 2 == 0 else W - q.get_width(), 30 * k if i < 2 else H - 32 * k - q.get_height()))
    def panneau(s, i, z):
        """Apres un K.O. : les trois attaques et le temps qui reste, decoupes (l'arene passe derriere les coins arrondis). Le bout plat touche le bord de l'ecran."""
        droite = i % 2; t = s.onglet(i, z); h = t.get_height(); o = decoupe(s.g.p[i], droite, False); u, v = (144, 192) if droite else (134, 184); l = u + 240 - v
        q = pg.Surface((l, HP), pg.SRCALPHA); q.blit(o, (0, 0), (0, YP, u, HP)); q.blit(o, (u, 0), (v, YP, 240 - v, HP))
        g = glisse(s.g.p[i]); w = max(1, round(50 + (l - 50) * (g + 190) / 190) if g > -190 else 240 + g)      # replie, il n'en reste que la petite boite du temps
        if w < l:
            p = pg.Surface((w, HP), pg.SRCALPHA)
            if not droite: p.blit(q, (w - l, 0))                       # il sort par la gauche
            elif w < 50: p.blit(q, (0, 0), (0, 0, 8, HP)); p.blit(q, (8, 0), (l - 42, 0, 42, HP))
            else: p.blit(q, (0, 0), (0, 0, w - 42, HP)); p.blit(q, (w - 42, 0), (l - 42, 0, 42, HP))
            q = p
        r = pg.Surface((q.get_width() * z, h + q.get_height() * z), pg.SRCALPHA); r.blit(t, (r.get_width() - t.get_width() if droite else 0, 0)); r.blit(pg.transform.scale_by(q, z), (0, h)); return r
    def onglet(s, i, z):
        """Le nom du joueur, dans sa couleur, pose sur le panneau."""
        t = texte(f'JOUEUR {i + 1}', 8 * z, (255, 255, 255), (0, 0, 0)); r = pg.Surface((t.get_width() + 8 * z, t.get_height() + z)); r.fill(CJ[i]); r.blit(t, (4 * z, z)); return r
    def grille(s, e, k):
        """Avant le combat : le panneau du jeu de chaque joueur. Jusqu'a deux, il traverse l'ecran comme en solo ; a trois ou quatre, chacun le sien contre son bord."""
        W, H = e.get_size(); seul = s.n <= 2; z = max(1, min(W // 240, round(H / (200 if s.n == 1 else 240)))) if seul else max(1, W // 480)
        for i in range(s.n):
            g = s.g.p[i]; droite = not seul and i % 2; y = H * (2 * i + 1) // (2 * s.n) if seul else H // 4 + i // 2 * H // 2; y -= HP * z // 2; pret = s.choisit[i] != 2; F = pg.transform.scale_by(fond(g), z)
            l = W if seul else 240 * z; x = 0 if seul or not droite else W - l
            if seul or pret:
                for u in range(x, x + l, F.get_width()):
                    if seul or 0 < u - x < l - F.get_width() or (u == x) != bool(droite): e.blit(F, (u, y))
                if not seul: e.blit(pg.transform.flip(pg.transform.scale_by(fond(g, 64), z), droite, 0), (x if droite else x + l - 16 * z, y))
            if pret: t = texte('PRÊT !', 12 * z, (255, 224, 0), (0, 0, 0)); e.blit(t, t.get_rect(center=(x + l // 2, y + HP * z // 2)))
            else:
                o = decoupe(g, 2 if seul else droite).subsurface((0, YP, 240, HP)); u = (W - 240 * z) // 2 if seul else x
                if seul and u > 0:       # la barre du titre file jusqu'au bord gauche, comme en solo
                    e.blit(pg.transform.scale(o.subsurface((0, 6, 1, 16)), (u, 16 * z)), (0, y + 6 * z))
                e.blit(pg.transform.scale_by(o, z), (u, y))
            t = s.onglet(i, max(1, z - 1)); e.blit(t, (x + l - t.get_width() if droite else x, y - t.get_height()))
        t = texte('GAUCHE / DROITE : CHANGER      A : VALIDER', 9 * k, (255, 255, 255), (0, 0, 0)); e.blit(t, t.get_rect(midbottom=(W // 2, H - 4 * k)))
    def fermer(s):
        if s.g: s.g.fermer(); s.g = s.menu = None


def panneau(oam):
    """Vrai si la console montre le choix des attaques (le fond du panneau : tuile 844 ou 852, palette 14, devant tout)."""
    return hud.a_panneau(struct.unpack_from('<3H', oam, n * 8) for n in range(128))


# ---- le panneau des attaques, decoupe : seuls ses lutins sont dessines, sur du vide
YP, HP = 52, 64                              # sa place dans l'ecran de la cartouche
CLE = (255, 0, 255)
VIDE = bytes(96)
def _lutins(console, oam):
    s = pg.Surface((240, 160), 0, 32); pal = b'\x1f\x7c' + console.bloc(0x5000000)[2:]
    rendu._lib.carte(s._pixels_address, 240, 160, VIDE, pal, console.bloc(0x6000000), bytes(oam), 0, 0); s.set_colorkey(CLE); q = pg.Surface((240, 160), pg.SRCALPHA); q.blit(s, (0, 0)); return q
def glisse(console):
    """Le panneau entre et sort en glissant : son ecart avec sa place, en points (0 : pose)."""
    for a, b, t in struct.iter_unpack('<3H2x', console.bloc(0x7000000)):
        if a & 0x300 != 0x200 and t >> 12 == 14 and t & 1023 == 832 and not t >> 10 & 3: return min(0, (b & 511) - (512 if b & 511 >= 352 else 0) - 194)
    return 0
def decoupe(console, bout=0, perso=True):
    """bout 0 : arrondi a droite, plat a gauche (comme dans le jeu) ; 1 : l'inverse ; 2 : plat des deux cotes."""
    o, _ = hud.masquer(console.bloc(0x7000000)); o = bytearray(o); g = glisse(console)
    for n in range(128):
        a, b, t = struct.unpack_from('<3H', o, n * 8); c = t & 1023 if t >> 12 == 14 else 0
        if g and not t >> 10 & 3 and not a & 0x100: b = b & 0xfe00 | (b & 511) - g & 511; struct.pack_into('<H', o, n * 8 + 2, b)
        if not perso and not t >> 10 & 3:        # panneau court : sans la fenetre du personnage
            if c in (860, 876, 892, 868, 884, 900): t = t & 0xfc00 | (844 if c in (860, 876, 892) else 852); struct.pack_into('<H', o, n * 8 + 4, t)
            elif c == 924 or not c and t >> 12 != 15: struct.pack_into('<H', o, n * 8, 0x200); continue
        if t >> 10 & 3 or t & 1023 == 1008: struct.pack_into('<H', o, n * 8, 0x200)
        elif bout and t >> 12 == 14 and t & 1023 in (908, 916): struct.pack_into('<H', o, n * 8 + 4, t - 64)
        elif bout == 1 and t >> 12 == 14 and t & 1023 in (844, 852) and b & 511 == 0: struct.pack_into('<2H', o, n * 8 + 2, b | 0x1000, t + 64)
        elif bout == 1 and c not in (844, 852) and not a & 0x100: struct.pack_into('<H', o, n * 8 + 2, b & 0xfe00 | (b & 511) + 8 & 511)      # tout le contenu laisse voir l'arrondi
    q = _lutins(console, o)
    if bout == 1:                            # le fond, sous le contenu decale
        f, r = fond(console), pg.Surface((240, 160), pg.SRCALPHA)
        for x in range(16, 240, 16): r.blit(f, (x, YP))
        r.blit(q, (0, 0)); r.fill((0, 0, 0, 0), (0, YP, 16 - fond(console, 64).get_bounding_rect().right, HP)); return r
    return q
def fond(console, bout=0):
    """Une tranche du fond du panneau, a repeter (bout 64 : son bout arrondi)."""
    o = bytearray(b'\0\2\0\0\0\0\0\0' * 128); struct.pack_into('<3H', o, 0, 0x8000 | YP, 0x8000, 14 << 12 | 844 + bout); struct.pack_into('<3H', o, 8, 0x8000 | YP + 32, 0x8000, 14 << 12 | 852 + bout)
    for n in range(0, 1024, 32): struct.pack_into('<h', o, n + 6, 256); struct.pack_into('<h', o, n + 30, 256)
    return _lutins(console, o).subsurface((0, YP, 16, HP))

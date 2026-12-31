"""Rendu large HD de Sonic Battle, 60 images/s, faces de blocs recalculees en sous-pixel.

Cause du tremblement d'origine : le jeu arrondit chaque coin de bloc au pixel, puis recalcule le
milieu et la taille de chaque face a partir de ces coins ; le sol et les toits (couches affines)
glissent eux au 1/256 de pixel. On refait ici la projection sans arrondir (sommets 0x3002AD0)."""
import ctypes as c
import os
import struct
import zlib
from pathlib import Path
import pygame as pg
import hud

os.environ.setdefault('OMP_WAIT_POLICY', 'passive')
P, I = c.c_void_p, c.c_int
_lib = c.CDLL(str(Path(__file__).with_name('raster.dll').resolve()))
_lib.draw.argtypes = [P, I, I, I] + [P] * 8
_lib.carte.argtypes = [P, I, I, P, P, P, P, I, I]
CARTE = (384, 216)     # points du jeu montres sur la carte de la ville (le jeu en montre 240 x 160)


def _texte_devant(emu, reg):
    """Vrai si la couche BG0 (menus, bulles) montre quelque chose a l'ecran."""
    cnt = struct.unpack_from('<H', reg, 8)[0]
    hx, vy = (v & 511 for v in struct.unpack_from('<2H', reg, 16))
    v = emu.bloc(0x6000000)
    sb, cb = (cnt >> 8 & 31) * 0x800, (cnt >> 2 & 3) * 0x4000
    plein = {}
    for j in range(20):
        y = (vy // 8 + j) % (64 if cnt & 0x8000 else 32)
        bloc = sb + (0x800 * (2 if cnt >> 14 == 3 else 1) if y >= 32 else 0)
        for i in range(30):
            t = struct.unpack_from('<H', v, bloc + (y % 32) * 64 + ((hx // 8 + i) % 32) * 2)[0] & 1023
            if t not in plein:
                plein[t] = any(v[cb + t * 32:cb + t * 32 + 32])
            if plein[t]:
                return True
    return False


def cotes(out, r):
    """Ecrans 3:2 d'origine : les cotes prolongent le bord de l'image (bande etroite en miroir, pour ne pas y
    recopier les boites des menus), floutee et un peu assombrie."""
    x, y, w, h = r
    for ou, large in ((0, x), (x + w, out.get_width() - x - w)):
        if large <= 0 or large > w:
            continue
        bout = max(1, min(large, h // 20))                    # 8 points du jeu : le fond seul
        bord = out.subsurface((x + w - bout if ou else x, y, bout, h)).copy()
        miroir = pg.transform.flip(bord, True, False)
        bande = pg.Surface((large, h), 0, out)
        for i in range((large + bout - 1) // bout):           # en partant de l'image : miroir, droit, miroir...
            bande.blit(bord if i & 1 else miroir, (i * bout if ou else large - (i + 1) * bout, 0))
        petit = pg.transform.smoothscale(bande, (max(1, large // 12), max(1, h // 12)))
        pg.transform.smoothscale(petit, (large, h), out.subsurface((ou, y, large, h)))
        out.fill((170, 170, 170), (ou, y, large, h), special_flags=pg.BLEND_MULT)


_villes, _claires = {}, {}
_voile = None


def _taille_ville(reg, vram, pal=None):
    """Largeur et hauteur en points de la carte affichee (BG3, le sol) : toutes ne font pas 512 x 512 (l'autoroute : 400 x 256).
    Une tuile toute noire compte pour du vide : la maison de Knuckles (256 de large) en est bordee."""
    c = struct.unpack_from('<H', reg, 14)[0]
    plan, tuiles, pas = (c >> 8 & 31) * 0x800, (c >> 2 & 3) * 0x4000, 64 if c & 128 else 32
    sol = bytes(vram[plan:plan + 0x2000])
    noir = frozenset() if pal is None else frozenset(i for i, (v,) in enumerate(struct.iter_unpack('<H', bytes(pal[:512]))) if not v & 0x7fff)
    # le plan arrive avant ses tuiles et ses couleurs : une ville mesuree trop tot resterait trop petite, et la vue figee dans un coin
    base = zlib.crc32(sol)
    lum = sum(pal[:512]) if pal is not None else 0
    if lum < _claires.get(base, (0,))[0]:          # la ville s'assombrit (fondu) : elle garde sa taille, la vue ne saute pas
        return _claires[base][1]
    cle = base, zlib.crc32(vram[tuiles:tuiles + 1024 * pas]), noir
    if cle not in _villes:
        if len(_villes) > 200:
            _villes.clear()
            _claires.clear()
        large = haut = 30
        pleine = {}
        for q in range(4):
            for i, (t,) in enumerate(struct.iter_unpack('<H', sol[q * 0x800:(q + 1) * 0x800])):
                k = t & 1023 if pas == 64 else t & 0xf3ff
                if k not in pleine:
                    d = tuiles + (t & 1023) * pas
                    if pas == 64:
                        pleine[k] = any(o and o not in noir for o in vram[d:d + pas])
                    else:
                        b = (t >> 12) * 16
                        pleine[k] = any((o & 15 and (b + (o & 15)) not in noir) or (o >> 4 and (b + (o >> 4)) not in noir) for o in vram[d:d + pas])
                if pleine[k]:
                    large, haut = max(large, (q & 1) * 32 + i % 32 + 1), max(haut, (q >> 1) * 32 + i // 32 + 1)
        _villes[cle] = large * 8, haut * 8
    if pal is not None:
        _claires[base] = lum, _villes[cle]
    return _villes[cle]


def carte(emu, surface, caches=None, finale=None):
    """Carte de la ville en vue elargie dans surface (CARTE), sans jamais sortir de la ville.
    Faux si l'ecran n'est pas la carte nue (menu, choix, texte sur BG0) : le jeu tel quel.
    caches : numeros des sprites a ne pas montrer ; donne pendant un dialogue, dont la bulle (BG0) est redessinee a part.
    finale : pendant l'arrivee, les couleurs que la carte aura apres son fondu (pour la mesurer des la premiere image).
    Rend sinon (camx - vx, camy - vy) : ou commence la vue du jeu dans la surface, au signe pres."""
    reg = emu.bloc(0x4000000)
    if reg[0] & 7 or any(struct.unpack_from('<H', reg, 8 + 2 * b)[0] >> 14 != 3 for b in (1, 2, 3)):
        return False
    if caches is None and reg[1] & 1 and _texte_devant(emu, reg):
        return False
    W, H = surface.get_size()
    vx, vy = (v & 511 for v in struct.unpack_from('<2H', reg, 20))
    pal = emu.bloc(0x5000000)
    LV, HV = _taille_ville(reg, emu.bloc(0x6000000), finale or pal)
    # carte plus petite que la vue (interieurs : 256 de large) : centree, bords noirs
    camx = (LV - W) // 2 if LV < W else max(0, min(LV - W, vx + 120 - W // 2))
    camy = (HV - H) // 2 if HV < H else max(0, min(HV - H, vy + 80 - H // 2))
    oam = bytearray(emu.bloc(0x7000000))
    for n in caches or ():
        oam[n * 8:n * 8 + 2] = b'\xa0\x02'
    eva = min(16, reg[0x52] & 31)
    noms = [n for n in range(0, 1024, 8) if oam[n + 1] & 0x0c == 0x04 and oam[n + 1] & 0x03 != 0x02]
    for n in noms:             # un sprite transparent est centre comme un nom de lieu ; les personnages, eux, apparaissent a leur place
        t = oam[n + 4] | oam[n + 5] << 8
        if t & 1023 < 400 or t >> 10 & 3 == 3:
            oam[n + 1] &= 0xf3
    plein = bytes(oam)
    if eva < 16:               # noms de lieu : le jeu les efface par transparence, les lutins restent en memoire
        for n in noms:
            oam[n:n + 2] = b'\xa0\x02'
    vram = emu.bloc(0x6000000)
    _lib.carte(surface._pixels_address, W, H, reg, pal, vram, bytes(oam), camx, camy)
    if noms and 0 < eva < 16:  # a demi efface : le nom fond comme dans le jeu, au lieu de rester plein (il sort en deux copies)
        global _voile
        if _voile is None or _voile.get_size() != (W, H):
            _voile = pg.Surface((W, H), 0, 32)
        _lib.carte(_voile._pixels_address, W, H, reg, pal, vram, plein, camx, camy)
        _voile.set_alpha(eva * 255 // 16)
        surface.blit(_voile, (0, 0))
    cnt, y = struct.unpack_from('<H', reg, 0x50)[0], min(16, reg[0x54] & 31)      # fondus du jeu
    if caches is not None and not cnt & 0x0e:      # dialogue : ce fondu ne vise que les portraits
        pass
    elif cnt >> 6 & 3 == 3:
        surface.fill((255 * (16 - y) // 16,) * 3, special_flags=pg.BLEND_MULT)
    elif cnt >> 6 & 3 == 2:
        surface.fill((255 * y // 16,) * 3, special_flags=pg.BLEND_ADD)
    for bord in ((0, 0, -camx, H), (LV - camx, 0, W - LV + camx, H), (0, 0, W, -camy), (0, HV - camy, W, H - HV + camy)):
        if bord[2] > 0 and bord[3] > 0:
            surface.fill(0, bord)
    return vx - camx, vy - camy


import pausehd


class Quad(c.Structure):
    _fields_ = [('on', I)] + [(n, c.c_float) for n in ('x0', 'y0', 'x1', 'y1', 'h')] + [('l', I), ('r', I)]


Quads = Quad * 128
LARGEUR_SPRITE = {(0, 2): 32, (2, 1): 8, (2, 2): 16}
VUE = 456  # hauteur (sur 576) des 160 lignes d'origine : plus petit = camera plus loin (etait 480)


def est_arene(emu):
    r = emu.bloc(0x4000000)
    return r[:2] == b'\x62\x1c' and r[12:16] == b'\x82\x9c\x87\x9e'


DIMS = (((8, 8), (16, 16), (32, 32), (64, 64)), ((16, 8), (32, 8), (32, 16), (64, 32)), ((8, 16), (8, 32), (16, 32), (32, 64)))


def papier_peint(oam):
    """Ecrans a bandes et panneau (choix des attaques, annonces) : une rangee d'au moins 128 px faite
    du meme sprite repete bord a bord est un motif ; son sprite de bout se repete jusqu'au bord.
    Renvoie un drapeau par sprite (1 : vers la gauche, 2 : vers la droite). Le bout arrondi du
    panneau est un sprite different : de ce cote, rien n'est ajoute."""
    rangees = {}
    for n in range(128):
        a, b, t = struct.unpack_from('<3H', oam, n * 8)
        if a & 0x2300 or a >> 14 == 3 or t & 1023 < (0x300 if (a >> 14, b >> 14) == (1, 2) else 0x340):
            continue
        x = (b & 511) - (512 if b & 511 >= 352 else 0)
        rangees.setdefault((a & 255, a >> 14, b >> 14), []).append((x, n, (t, b & 0x3000)))
    rep, bandes = bytearray(128), 0
    for (_, forme, taille), r in rangees.items():
        r.sort()
        w = DIMS[forme][taille][0]
        i = 0
        while i < len(r):
            j = i + 1
            while j < len(r) and r[j][2] == r[i][2] and r[j][0] == r[j - 1][0] + w:
                j += 1
            if (j - i) * w >= 128:
                if i == 0:
                    rep[r[i][1]] |= 1
                if j == len(r):
                    rep[r[j - 1][1]] |= 2
            bandes += (j - i) * w >= 240
            i = j
    # titres (GROUND ATTACK, K.O. BATTLE) : morceaux de 32x16 aux tuiles successives. Drapeau 64 : meme
    # echelle que le panneau. Celui du panneau (5 morceaux) va jusqu'au bord gauche : drapeau 4
    # + 8 * (nombre de morceaux avant celui-ci)
    hauts = [y for (y, f, _), r in rangees.items() if f == 2 and any(rep[n] & 1 for _, n, _ in r)]
    for (y, forme, taille), r in rangees.items():
        r = sorted((t & 1023, x, n) for x, n, (t, _) in r)
        if (forme, taille) != (1, 2) or any(b[0] - a[0] != 8 or (b[1] - a[1]) % 512 != 32 for a, b in zip(r, r[1:])):
            continue
        for _, _, n in r:
            rep[n] |= 64
        if any(0 < y - p < 16 for p in hauts):   # le dernier morceau dessine tous ceux d'avant
            rep[r[-1][2]] |= 4 | 4 << 3
    # sans les deux bandes (en plein combat), rien : la barre de vie est faite de morceaux repetes
    return bytes(rep) if bandes >= 2 else bytes(128)


def habiller(oam):
    """Le panneau des attaques (et son compte a rebours) en 16/9 : son bout arrondi, pose au bord des 240 points,
    est remplace par le fond du panneau repete jusqu'au bord de l'image ; drapeau 128 sur tout ce qui est
    dedans, pour que ce qui glisse ne soit pas coupe a l'ancien cadre. Renvoie (sprites, drapeaux)."""
    rep = bytearray(papier_peint(oam))
    if not any(rep):
        return oam, bytes(rep)
    s, rangs, tous = bytearray(oam), {}, []
    for n in range(128):
        a, b, t = struct.unpack_from('<3H', oam, n * 8)
        if a & 0x300 or a >> 14 == 3 or t & 1023 < 0x340:
            continue
        if not (t & 1023 == 924 and b & 511 >= 352):     # fenetre du portrait sortie a gauche (vide) : reste cachee
            tous.append((n, a & 255))
        if (a >> 14, b >> 14) == (2, 2):
            rangs.setdefault(a & 255, []).append(((b & 511) - (512 if b & 511 >= 352 else 0), n, t))
    hauts = []
    for y, r in rangs.items():
        r = [e for e in r if e[0] < 262]
        fond = next((t for _, n, t in r if rep[n] & 1), None)
        if fond is None:               # replie en petite boite (compte a rebours) : collee au bord gauche de l'image
            colle = [(x, n) for x, n, t in r if -16 < x <= 16 and t & 1023 in (844, 852)]     # le fond, pas la coupe en biais
            if colle and any(t & 1023 in (908, 916) for _, _, t in r):
                rep[min(colle)[1]] |= 1     # seul le fond deborde : le portrait sorti a gauche reste cache
            continue
        hauts.append(y)
        _, n, t = max(r)
        if t != fond:
            struct.pack_into('<H', s, n * 8 + 4, fond)
        rep[n] |= 2
    for n, y in tous:
        if hauts and min(hauts) <= y < max(hauts) + 32:
            rep[n] |= 128
    # le perso qui montre l'attaque dans la petite case, ses effets et son ombre : priorite 0 (devant le panneau), alors que
    # les combattants de l'arene sont derriere. Ils se placent comme le panneau (64 : interface), pas comme l'arene
    for n in range(128):
        a, b, t = struct.unpack_from('<3H', oam, n * 8)
        if hauts and not (a & 0x300 == 0x200 or a >> 14 == 3) and t & 1023 < 0x340 and not t >> 10 & 3:
            y = a & 255
            y = y - 256 if y >= 192 else y
            if min(hauts) - 40 <= y < max(hauts) + 48:
                rep[n] |= 64 | 128
    return bytes(s), bytes(rep)


class Faces:
    """Faces de blocs calculees depuis la memoire : precises (flottants) et entieres (comme le jeu)."""

    def __init__(self, emu):
        self.sinus = struct.unpack_from('<10240h', emu.rom, 0x4df7c)

    def lire(self, ram, haut):
        def s16(a):
            return struct.unpack_from('<h', ram, a)[0]
        n, nf = ram[0x2b7c], ram[0x2c80]
        ang, z, k, h = s16(0x1b08), s16(0x1b04), s16(0x16c8), s16(0x1384)
        cx, cy = struct.unpack_from('<H', ram, 0x1b2c)[0], struct.unpack_from('<H', ram, 0x16c0)[0]
        if not (0 < n <= 96 and n % 2 == 0 and 0 < nf <= 80 and nf % 2 == 0 and z > 0 and k > 0 and h > 0 and 0 <= ang < 0x2000):
            return {}
        S, C = self.sinus[ang], self.sinus[ang + 0x800]
        sommets = struct.unpack_from('<%dh' % n, ram, 0x2ad0)
        precis, entier = [], []
        zy, zyi = z * 256 / k, (z << 8) // k
        for i in range(0, n, 2):
            a = (sommets[i] - cx + 32768) % 65536 - 32768
            b = (sommets[i + 1] - cy + 32768) % 65536 - 32768
            X, Y = (a * C - b * S) / 8192, (a * S + b * C) / 8192
            precis.append((X * z / 8192 + 120, Y * zy / 8192 + 80))
            Xi, Yi = (a * C - b * S) >> 13, (a * S + b * C) >> 13
            entier.append(((Xi * z >> 13) + 120, (zyi * Yi >> 13) + 80))
        faces = {}
        for f in range(0, nf, 2):
            i, j = ram[0x2a80 + f] >> 1, ram[0x2a81 + f] >> 1
            if i >= len(entier) or j >= len(entier):
                continue
            (xa, ya), (xb, yb) = entier[i], entier[j]
            if xa >= xb:
                continue
            dx = xb - xa
            w = 8 if dx < 16 else 16 if dx < 32 else 32
            sx = ((xa + xb) >> 1) - w
            sy = ((ya + yb) >> 1) - ((h >> 1) + 32)
            faces[f] = (sx, sy, w, i, j, precis[i] + precis[j] + (float(h),))
        return faces


def apparier(oam, historique):
    """Associe chaque sprite de face de l'OAM a une face calculee (etat le plus coherent)."""
    murs = []
    for n in range(128):
        a, b, t = struct.unpack_from('<3H', oam, n * 8)
        if a & 768 != 768 or t & 1023 < 0x260:
            continue
        w = LARGEUR_SPRITE.get((a >> 14, b >> 14))
        if w:
            x, y = b & 511, a & 255
            murs.append((n, x - 512 if x >= 352 else x, y - 256 if y >= 176 else y, w))
    meilleur, score = {}, (-1, 0)
    for faces in historique:
        trouve, erreur, pris = {}, 0, set()
        for n, x, y, w in murs:
            best, bf = 4, None
            for f, (sx, sy, fw, *_) in faces.items():
                if fw != w or f in pris:
                    continue
                d = abs((sx - x + 256) % 512 - 256) + abs((sy - y + 128) % 256 - 128)
                if d < best:
                    best, bf = d, f
            if bf is not None:
                trouve[n] = bf
                pris.add(bf)
                erreur += best
        s = (len(trouve), -erreur)
        if s > score:
            meilleur, score = (trouve, faces), s
    return (meilleur or ({}, {})), len(murs)


class Camera:
    def __init__(self, emu, precis=True, fluide=True):
        self.emu, self.precis, self.fluide = emu, precis, fluide
        self.calcul = Faces(emu)
        self.surface = None
        self.sans_hud, self.hud, self.vue = False, False, VUE
        self.pause_hd, self.pause = False, None     # menu pause de l'histoire redessine (pausehd.py)
        self.stats = [0, 0]  # faces trouvees / sprites de face
        self.reset()

    def reset(self):
        self.avant, self.tenu, self.hist = None, False, []

    def _quads(self, choix, suivant=None):
        trouve, faces = choix
        q = Quads()
        idx = {n: faces[f] for n, f in trouve.items()}
        debuts = {v[3] for v in idx.values()}
        fins = {v[4] for v in idx.values()}
        for n, f in trouve.items():
            _, _, _, i, j, geo = faces[f]
            if suivant and f in suivant:
                g2 = suivant[f][5]
                if abs(g2[0] - geo[0]) + abs(g2[1] - geo[1]) < 12:
                    geo = tuple((a + b) * .5 for a, b in zip(geo, g2))
            q[n] = Quad(1, *geo, i in fins, j in debuts)
        return q

    def rendre(self, taille):
        """Renvoie la surface HD, ou None hors des arenes."""
        e = self.emu
        self.pause = None
        if not est_arene(e):
            self.reset()
            return None
        if self.surface is None or self.surface.get_size() != taille:
            self.surface = pg.Surface(taille, 0, 32)
            self.reset()
        W, H = taille
        taille_vue = H * self.vue // 576
        reg, pal, v, obj = (e.bloc(x << 24) for x in (4, 5, 6, 7))
        if self.pause_hd:
            obj, self.pause = pausehd.retirer(obj)
        if self.precis:
            self.hist = [self.calcul.lire(e.bloc(0x3000000), 0)] + self.hist[:3]
        choix, nmurs = apparier(obj, self.hist) if self.precis else (({}, {}), 0)
        self.stats[0] += len(choix[0])
        self.stats[1] += nmurs
        sig = (reg[32:64], obj)
        prec = self.avant
        pareil = prec is not None and sig == prec[0]
        milieu = bool(self.fluide and self.tenu and not pareil)
        self.tenu = pareil
        if pareil:
            choix = prec[4]  # image tenue : memes faces, sinon elles bougeraient toutes seules
        self.avant = (sig, reg, v, obj, choix)
        cible = self.surface._pixels_address
        habille, rep = habiller(obj)
        self.hud = False
        dessin = habille
        coin = 0
        if self.sans_hud and not any(rep):   # pas sur les ecrans a bandes
            dessin, self.hud = hud.masquer(obj)
        elif not any(rep):                   # affichage d'origine : la barre du haut au coin de l'image
            coin = -(-(W - H * 3 // 2) * 80 // H)
            dessin, drapeaux = hud.caler(dessin, rep, coin)
        if milieu:
            _, r0, v0, o0, c0 = prec
            if self.hud:
                o0 = hud.masquer(o0)[0]
            o0, rep0 = habiller(o0)
            if coin:
                o0, rep0 = hud.caler(o0, rep0, coin)
            if _lib.draw(cible, W, H, taille_vue, r0, pal, v0, o0, reg, obj, self._quads(c0, choix[1]), rep0) == 2:
                return self._fondu(reg)
        _lib.draw(cible, W, H, taille_vue, reg, pal, v, dessin, None, None, self._quads(choix), drapeaux if coin else rep)
        return self._fondu(reg)

    def _fondu(self, reg):
        """Fondus du jeu sur l'ecran entier (entree et sortie d'un combat) : sans eux, les premieres images du
        choix des attaques, que la cartouche garde dans le noir, se voyaient en morceaux."""
        cnt, y = struct.unpack_from('<H', reg, 0x50)[0], min(16, reg[0x54] & 31)
        if y and cnt & 0x3f == 0x3f and cnt >> 6 & 3 == 3:
            self.surface.fill((255 * (16 - y) // 16,) * 3, special_flags=pg.BLEND_MULT)
        elif y and cnt & 0x3f == 0x3f and cnt >> 6 & 3 == 2:
            self.surface.fill((255 * y // 16,) * 3, special_flags=pg.BLEND_ADD)
        return self.surface

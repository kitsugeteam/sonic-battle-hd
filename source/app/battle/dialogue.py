"""Dialogues du mode histoire : detection, ecran recompose en HD, accelerer (B tenu) et passer (START tenu 1 s).

Le jeu dessine la bulle et le texte sur la couche BG0 ; les portraits sont deux images fixes de 96x96
(4 sprites) qu'il secoue, retourne (mise a l'echelle horizontale, l'image change au milieu) et fond au noir.
Le texte se lit dans la ROM (u16 = ASCII - 32) au curseur de la tache d'ecriture, donc dans la langue choisie."""
import hashlib
import json
import struct
import time
from pathlib import Path
import pygame as pg
from commun import comics as C
from decor import Decor

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
L, H = 960, 540
TACHE = bytes.fromhex('c56b0408')     # fonction de la tache qui ecrit le texte (curseur a +0x18 apres elle)
# lettres hors ASCII de la police du jeu (les kana ne sont pas traduits : la bulle d'origine est agrandie)
LETTRES = dict(zip(range(0x5f, 0x7e), '•ÇüéâäàçêèîÄÉôöûùÖÜñÑÂÀ?ÈÎÔÛÙ「」'))
LETTRES.update({0x166: '’', 0x180: '/', 0x183: 'ï', 0x184: 'ì', 0x18c: 'á', 0x18d: 'í', 0x18e: 'ó', 0x18f: 'ú',
                0x191: '°', 0x192: '¿', 0x338: '&', 0x35b: '¡', 0x35d: 'ü', 0x360: 'Á', 0x36b: 'Ú', 0x36e: 'ß',
                0x371: 'ò', 0x433: 'œ'})
del LETTRES[0x76]
COULEURS = {0: C.ENCRE, 3: C.ENCRE, 4: (206, 36, 52), 5: (16, 40, 214), 6: (0, 132, 74), 7: (140, 50, 180)}
AIDE = dict(fr=('ACCÉLÉRER', 'MAINTENIR : PASSER'), en=('FAST FORWARD', 'HOLD: SKIP'), de=('SCHNELLER', 'HALTEN: ÜBERSPRINGEN'),
            es=('ACELERAR', 'MANTENER: SALTAR'), it=('ACCELERA', 'TIENI: SALTA'))
DIMS = (((8, 8), (16, 16), (32, 32), (64, 64)), ((16, 8), (32, 8), (32, 16), (64, 32)), ((8, 16), (8, 32), (16, 32), (32, 64)))
DEUX = [bytes((o & 15, o >> 4)) for o in range(256)]     # un octet de tuile = deux points
CARTE = ((64, 64, 0, 0), (64, 32, 0, 64), (32, 64, 64, 0), (32, 32, 64, 64))   # les 4 sprites d'un portrait


# Portraits : False = un perso dont une expression n'a pas d'illustration reste dessine comme dans le jeu jusqu'a la
# fin de la scene (un seul changement au plus) ; True = illustration des qu'elle est identique, meme si l'on alterne.
HD_PARTOUT = False


class Scene:
    def __init__(self, emu, langue='fr'):
        self.emu, self.langue = emu, langue if langue in AIDE else 'en'
        self.curseurs, self.actif, self.depuis = {}, None, 0
        self.aide = None                       # aide « ou aller » (aide.py), posee par jeu.py
        self.rappels = True                    # rappels B / START en bas (la Collection n'en a pas)
        self.portraits, self.texte = {}, None
        self.fond = None
        self.decor = Decor()
        self.decor.sans_fleche = True      # la fleche bleue du jeu transparaissait sous les rappels ; la bulle a la sienne
        self.pixel, self.vu = set(), -9.0      # persos repasses au dessin du jeu dans la scene en cours
        try:
            self.table = json.loads((ASSETS / 'battle/portraits/table.json').read_text(encoding='utf-8'))
            self.hd = {k: self._charger(v['image']) for k, v in self.table.items() if 'image' in v}
        except (OSError, ValueError, pg.error):
            self.table, self.hd = {}, {}
        self.palettes = set()
        self.plan, self.plan_cle, self.plan_ok = pg.Surface((810, 540), 0, 32), None, False
        self.fond_grand, self.fond_points = pg.Surface((810, 540), 0, 32), None
        self._prechauffer()

    @staticmethod
    def _charger(nom):
        """Portrait HD au format des surfaces d'ici : sinon pygame le convertit a chaque affichage (lent)."""
        im = pg.image.load(str(ASSETS / 'battle/portraits' / nom))
        s = pg.Surface(im.get_size(), pg.SRCALPHA)
        s.blit(im, (0, 0), special_flags=pg.BLEND_RGBA_ADD)
        return s

    def _prechauffer(self):
        """Fabrique d'avance (pendant le chargement) le mur, les voiles et la police : rien a calculer en jeu."""
        d = pg.Surface((L, H), 0, 32)
        C.mur(d, self._image('battle/mur.png'), (58, 40, 112), 0)
        C.zone(d, (0, 0, L, H), ((0, 0), (1, 0), (1, 1), (0, 1)), 120)
        for n in (13, 12, 11, 10):
            C._police('tahomabd.ttf', n)
        self._aide(d, .5, False)
        self._bulle(d, pg.Rect(70, 372, 820, 112), None)

    def choix(self):
        """Vrai si un choix OUI / NON est affiche : deux pastilles en sprites larges, palette 1, tuiles basses
        (vu en francais, anglais et allemand)."""
        oam, n_ = self.emu.bloc(0x7000000), 0
        for n in range(128):
            a, b, t = struct.unpack_from('<3H', oam, n * 8)
            if a & 0x300 != 0x200 and a >> 14 == 1 and t >> 12 == 1 and t & 1023 < 128 and a & 255 < 144 and b & 511 < 240:
                n_ += 1
        return n_ >= 4

    # ------------------------------------------------------------ lecture
    def boite(self):
        """Rectangle GBA de la bulle, ou None. Toute autre chose sur BG0 (menu, choix) : None."""
        e = self.emu
        reg = e.bloc(0x4000000)
        if not reg[1] & 1:
            return None
        cnt = struct.unpack_from('<H', reg, 8)[0]
        v = e.bloc(0x6000000)
        sb, cb = ((cnt >> 8) & 31) * 0x800, ((cnt >> 2) & 3) * 0x4000
        vide, plein, cases = bytes(32), {}, []
        for y in range(20):
            for x, en in enumerate(struct.unpack_from('<30H', v, sb + y * 64)):
                t = en & 1023
                if t not in plein:
                    plein[t] = v[cb + t * 32:cb + t * 32 + 32] != vide
                if plein[t]:
                    cases.append((x, y))
        if not cases:
            return None
        xs, ys = [c[0] for c in cases], [c[1] for c in cases]
        x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
        w, h = (x1 - x0) * 8, (y1 - y0) * 8
        if w < 200 or not 40 <= h <= 56 or y0 < 11 or len(cases) < .8 * (x1 - x0) * (y1 - y0):
            return None
        v0 = struct.unpack_from('<H', reg, 18)[0] & 511      # le jeu ferme la bulle en la faisant glisser dehors
        haut = y0 * 8 - (v0 - 512 if v0 >= 256 else v0)
        return pg.Rect(x0 * 8, haut, w, h) if haut < 156 else None

    nombres = {}

    def suivre(self):
        """A appeler apres chaque image montree : repere la tache d'ecriture en cours."""
        ram = self.emu.bloc(0x2000000)
        i, vus = ram.find(TACHE), {}
        while i >= 0:
            if not i & 3:
                vus[i] = struct.unpack_from('<I', ram, i + 0x18)[0]
            i = ram.find(TACHE, i + 4)
        self.depuis += 1
        for i, p in vus.items():
            if self.curseurs.get(i) != p:
                self.actif, self.depuis = i, 0
                self.nombres = {}
                if self.aide:
                    self.aide.noter(p)
        self.curseurs = vus

    def _nombre(self, rang):
        """Variable n. rang des messages : entier signe de la table pointee en 0x3000274."""
        v = self.emu.lire(self.emu.lire(0x3000274, 4) + 2 * rang, 2)
        return v - 0x10000 if v & 0x8000 else v

    def lignes(self):
        """[(ligne en [(texte, couleur)])] : les deux dernieres lignes ecrites ; None si illisible."""
        p = self.curseurs.get(self.actif, 0) - 0x8000000
        rom = self.emu.rom
        if not 0x1000 < p < len(rom):
            return []     # pas encore de texte
        u = lambda a: struct.unpack_from('<H', rom, a)[0]
        d = p - 2 if u(p - 2) == 0xfffe else p
        for _ in range(400):
            if u(d - 2) == 0xfffe:
                break
            d -= 2
        lignes, coul, a = [[]], C.ENCRE, d
        while a < p:
            v = u(a)
            a += 2
            if v == 0xfffe:
                break
            if v == 0xfffd:
                lignes.append([])
                continue
            if v == 0xfff9:     # nombre insere par le jeu (points gagnes...) : valeur tiree de sa table
                p_t = (p, a)
                if p_t not in self.nombres:      # lu une fois : le jeu reprend sa table avant de fermer la bulle
                    self.nombres[p_t] = self._nombre(u(a))
                c = str(self.nombres[p_t])
                a += 2
            elif v >= 0xf000:
                if v == 0xfffb:
                    coul = COULEURS.get(u(a), C.ENCRE)
                a += 2
                continue
            else:
                c = chr(v + 32) if v < 0x5f else LETTRES.get(v)
            if c is None:
                return None
            if lignes[-1] and lignes[-1][-1][1] == coul:
                lignes[-1][-1] = (lignes[-1][-1][0] + c, coul)
            else:
                lignes[-1].append((c, coul))
        while len(lignes) > 1 and not lignes[-1]:
            lignes.pop()
        return lignes[-2:]

    def _portraits(self):
        """[(centre x, centre y, image 96x96, echelle x, echelle y)] en pixels GBA, et la pointe de la bulle."""
        e = self.emu
        oam, v, pal = e.bloc(0x7000000), e.bloc(0x6000000), e.bloc(0x5000000)
        groupes, pointe = {}, None
        for n in range(128):
            a, b, t = struct.unpack_from('<3H', oam, n * 8)
            if a & 0x300 == 0x200 or a >> 14 == 3 or 160 <= (a & 255) < 192:
                continue
            w, h = DIMS[a >> 14][b >> 14]
            x, y = b & 511, a & 255
            x, y = x - 512 if x >= 256 else x, y - 256 if y >= 160 else y
            pn = t >> 12
            if w == h == 32 and (t & 1023 == 0 and y == 88 or pn == 8 and 400 <= t & 1023 < 480):
                pointe = x + 16     # l'eclair de la bulle
            elif (w, h) in ((64, 64), (64, 32), (32, 64), (32, 32)):
                groupes.setdefault(pn, {})[(w, h)] = (x, y, t & 1023, a, b)
        out, self.palettes = [], set()
        for pn, g in groupes.items():
            if len(g) != 4:
                continue
            base = g[(64, 64)][2]
            if [g[(w, h)][2] - base for w, h, _, _ in CARTE] != [0, 64, 96, 128]:
                continue
            a, b = g[(64, 64)][3:]
            ex = ey = 1.0
            if a & 256:
                m = (b >> 9) & 31
                pa, pd = (struct.unpack_from('<h', oam, m * 32 + 6 + k)[0] for k in (0, 24))
                ex, ey = 256 / pa if pa else 0, 256 / pd if pd else 0
            cle = (bytes(v[0x10000 + base * 32:0x10000 + (base + 144) * 32]), pal[0x200 + pn * 32:0x200 + pn * 32 + 32])
            im = self.portraits.get(cle)
            if im is None:
                if len(self.portraits) > 24:
                    self.portraits.clear()
                im = self.portraits[cle] = self._dessiner(*cle)
            self.palettes.add(pn)
            x, y = g[(64, 64)][:2]
            im = self._illustration(cle, pn) or im
            if not g[(64, 64)][3] & 256 and g[(64, 64)][4] & 0x1000:     # portrait retourne : le grand sprite passe a droite
                im, ex = C.garde(('miroir', id(im)), lambda: (pg.transform.flip(im, True, False), im))[0], -1.0
            out.append((x + 32 + 16 * ex, y + 32 + 16 * ey, im, abs(ex), abs(ey)))
        return out, pointe

    def _illustration(self, cle, emplacement):
        """L'illustration officielle du meme dessin, fondue comme le portrait du jeu ; sinon None."""
        h = hashlib.md5(cle[0]).hexdigest()
        e = self.table.get(h)
        qui = e['perso'] if e else emplacement
        if h not in self.hd:
            # portrait sans illustration (les tuiles vides ou de decor, hors table, ne comptent pas)
            if e and not HD_PARTOUT:
                self.pixel.add(qui)
            return None
        if qui in self.pixel:
            return None
        ref = bytes.fromhex(e['palette'])
        blanc, noir, nb, nn = 0.0, 0.0, 0, 0
        for i in range(2, 32, 2):
            a, b = ref[i] | ref[i + 1] << 8, cle[1][i] | cle[1][i + 1] << 8
            for k in (0, 5, 10):
                u, v = a >> k & 31, b >> k & 31
                if u < 24:
                    blanc, nb = blanc + (v - u) / (31 - u), nb + 1
                if u > 8:
                    noir, nn = noir + (u - v) / u, nn + 1
        blanc, noir = round(max(0, blanc / max(1, nb)) * 16), round(max(0, noir / max(1, nn)) * 16)
        if blanc < 2 and noir < 2:
            return self.hd[h]

        # une autre coloration (double gris d'Emerl...) n'est pas un fondu : le dessin du jeu
        ecart = 0.0
        for i in range(2, 32, 2):
            a, b = ref[i] | ref[i + 1] << 8, cle[1][i] | cle[1][i + 1] << 8
            for k in (0, 5, 10):
                u = a >> k & 31
                prevu = u + (31 - u) * blanc / 16 if blanc > noir else u * (1 - noir / 16)
                ecart += abs(prevu - (b >> k & 31))
        if ecart / 45 > 3:
            return None

        def fondu():
            q = self.hd[h].copy()
            q.fill((*[int(255 * (1 - max(blanc, noir) / 16))] * 3, 255), special_flags=pg.BLEND_RGBA_MULT)
            if blanc > noir:
                q.fill((*[int(255 * blanc / 16)] * 3, 0), special_flags=pg.BLEND_RGBA_ADD)
            return q
        return C.garde(('hd', h, blanc, noir), fondu)

    @staticmethod
    def _dessiner(tuiles, pal):
        """Portrait du jeu, agrandi x4 proprement (deux passes de scale2x : contours lisses, meme dessin)."""
        coul = [(255, 0, 255)]
        for i in range(1, 16):
            p = pal[i * 2] | pal[i * 2 + 1] << 8
            coul.append(((p & 31) * 255 // 31, (p >> 5 & 31) * 255 // 31, (p >> 10 & 31) * 255 // 31))
        pix, n = bytearray(96 * 96), 0
        for w, h, ox, oy in CARTE:
            for ty in range(h // 8):
                for tx in range(w // 8):
                    for y in range(8):
                        k = (oy + ty * 8 + y) * 96 + ox + tx * 8
                        o = n * 32 + y * 4
                        pix[k:k + 8] = DEUX[tuiles[o]] + DEUX[tuiles[o + 1]] + DEUX[tuiles[o + 2]] + DEUX[tuiles[o + 3]]
                    n += 1
        im = pg.image.frombuffer(bytes(pix), (96, 96), 'P')
        im.set_palette(coul)
        im.set_colorkey(0)
        s = pg.Surface((96, 96), pg.SRCALPHA)
        s.blit(im, (0, 0))
        return pg.transform.scale2x(pg.transform.scale2x(s))

    def _sombre(self):
        """Fondu au noir du jeu (registres BLD), 0 a 1."""
        reg = self.emu.bloc(0x4000000)
        cnt, y = struct.unpack_from('<H', reg, 0x50)[0], reg[0x54] & 31
        return min(16, y) / 16 if (cnt >> 6) & 3 == 3 and cnt & 0x10 else 0.0

    @staticmethod
    def _papier(image_jeu, boite):
        """(clarte du papier de la bulle d'origine, 0 a 1 ; nombre de points d'encre). Le jeu fond ses scenes
        par la palette : la bulle HD suit la bulle d'origine, et ne garde pas un texte que le jeu a efface."""
        z = boite.inflate(-16, -12).clip(image_jeu.get_rect())
        if z.w < 40 or z.h < 12:
            return 1.0, 1
        pts = [max(image_jeu.get_at((x, y))[:3]) for y in range(z.top, z.bottom, 3) for x in range(z.left, z.right, 4)]
        m = max(pts)
        clair = 1.0 if m >= 220 else round(m / 248 * 32) / 32
        return clair, (sum(1 for p in pts if p < .55 * m) if m > 24 else 0)

    # ------------------------------------------------------------ dessin
    def composer(self, d, boite, image_jeu, t, jauge, acceleration, large=None):
        """Dessine la scene sur d (960x540). image_jeu : l'ecran 240x160 d'origine. large(caches, rects, bulle) : sur la carte de la
        ville, la meme vue large qu'avant le dialogue, sans les portraits ; None si elle n'est pas possible."""
        if not 0 <= t - self.vu < 1.0:
            self.pixel.clear()      # nouvelle scene
            self._noir_n, self._noir_fondu = 99, False
        self.vu = t
        lignes = self.lignes()
        sombre = self._sombre()
        clair, encre = self._papier(image_jeu, boite)
        # un texte que le jeu a efface ne reste pas pendant un fondu (bulle assombrie, ou couleurs du decor qui
        # changent depuis la derniere image ou il etait ecrit) ; entre deux pages, rien ne change
        teinte = sum(self.emu.bloc(0x5000000)[:0x200])
        if encre:
            self._teinte, self._retiree = teinte, None
        ref = getattr(self, '_teinte', None)
        if (lignes and any(s.strip() for li in lignes for s, _ in li) and not encre and self.depuis > 12
                and (clair < 1 or ref is not None and abs(teinte - ref) > .08 * max(ref, 200))):
            self._retiree = True      # retire jusqu'a ce que le jeu ecrive de nouveau : rien ne revient par a-coups
        self.retire = bool(lignes) and not encre and bool(getattr(self, '_retiree', None))
        self.clair = clair
        if self.retire:
            lignes = []
        portraits, pointe = self._portraits()
        # fond noir : on ne regarde que les points qu'aucun portrait ne couvre (Eggman bras leves touche le bord haut)
        points = [p for p in ((2, 2), (60, 2), (120, 2), (180, 2), (237, 2), (2, 60), (237, 60), (2, 100), (237, 100))
                  if not any(abs(p[0] - cx) <= 48 * ex and abs(p[1] - cy) <= 48 * ey for cx, cy, _, ex, ey in portraits)]
        noir = not self.choix() and len(points) >= 3 and all(sum(image_jeu.get_at(p)[:3]) < 40 for p in points)
        # la pointe de l'eclair vise le portrait le plus proche de lui : celui qui parle, comme dans la cartouche
        sens = 1 if pointe is None or not portraits or min((p[0] for p in portraits), key=lambda c: abs(c - pointe)) >= pointe else -1
        # le decor vient de fondre au noir : le mur attend 8 images ; si la bulle fond a son tour, c'est une fin de
        # scene et il reste noir jusqu'au noir complet (sinon il surgissait en violet au milieu du fondu)
        self._noir_n = getattr(self, '_noir_n', 99) + 1 if noir else 0
        if not noir or clair <= 0:
            self._noir_fondu = False
        elif clair < 1 and self._noir_n <= 8:
            self._noir_fondu = True
        if noir and clair <= 0:      # tout est noir dans le jeu (fondu de fin de scene) : rien a montrer
            d.fill((0, 0, 0))
            return
        if noir and (self._noir_n <= 8 or getattr(self, '_noir_fondu', False)):
            d.fill((0, 0, 0))
        elif noir:   # vue large : le mur du choix des combattants, assombri
            C.mur(d, self._image('battle/mur.png'), (58, 40, 112), t)
            C.zone(d, (0, 0, L, H), ((0, 0), (1, 0), (1, 1), (0, 1)), 120)
            if clair < 1:      # le mur fond au noir avec la bulle du jeu
                d.fill([int(255 * clair)] * 3, special_flags=pg.BLEND_MULT)
        if noir:
            for cx, cy, im, ex, ey in portraits:
                w, h = int(im.get_width() * ex * .9), int(im.get_height() * ey * .9)
                if w < 2 or h < 2:
                    continue
                q = pg.transform.scale(im, (w, h))
                # le bas du buste passe sous la bulle (haut a 372) : ni trou ni coupe visible, quelle que soit sa place
                x, y = int(480 + (cx - 120) * 3.9 - w / 2), int(212 + (cy - 67) * 3.6 - h / 2)
                if sombre:
                    q.fill((*[int(255 * (1 - sombre))] * 3, 255), special_flags=pg.BLEND_RGBA_MULT)
                d.blit(q, (x, y))
            r = pg.Rect(70, 372, 820, 112)     # en bas, meme sans personne : comme la cartouche
        else:        # decor visible derriere : redessine sans les portraits (poses en grand), sinon image du jeu
            vue = None
            if large:
                caches, rects, dessus = self.decor.devant(self.emu, boite, self.palettes)
                vue = large(caches, rects, boite)
            cle = None if vue else self._cle(boite, sombre, portraits)
            if not vue and cle != self.plan_cle:
                self.plan_ok = self._decor(image_jeu, boite, sombre, portraits)
                # couches pas encore toutes pretes : on reessaie a l'image suivante
                self.plan_cle = None if self.decor.en_cours else cle
            if vue:
                pg.transform.smoothscale(vue, (L, H), d)
                self._poser(d, portraits, dessus, sombre, 75)
                self.plan_cle, self.plan_ok = None, True
            else:
                d.blit(self.plan, (75, 0))
            fond = self.plan_ok
            # plus de bandes noires : le decor (sans les portraits) se prolonge en miroir sur les cotes
            src = self.fond_grand if fond else self.plan
            if not vue:
                d.blit(pg.transform.flip(src.subsurface((0, 0, 75, H)), True, False), (0, 0))
                d.blit(pg.transform.flip(src.subsurface((735, 0, 75, H)), True, False), (885, 0))
            if not fond:                     # image brute du jeu : jamais un bout de sa bulle dans les cotes
                y = max(1, min(H - 1, int(boite.y * 3.375) - 8))
                for x in (0, 885):
                    pg.transform.smoothscale(d.subsurface((x, max(0, y - 24), 75, min(y, 24))).copy(), (75, H - y), d.subsurface((x, y, 75, H - y)))
            r = pg.Rect(75 + boite.x * 3.375, boite.y * 3.375, boite.w * 3.375, boite.h * 3.375).inflate(6, 6).clip((0, 0, L, H))
            r.height = min(r.height, max(100, 490 - r.top))      # meme haut que dans le jeu, au-dessus des rappels
            if not fond:
                d.fill((0, 0, 0), (0, r.bottom - 8, L, H - r.bottom + 8))     # reste de la bulle d'origine
            if fond and pointe is not None:
                pointe = 120 + (pointe - 120) * 3.375 / 3.9
            elif not fond:
                pointe = None
        if noir:
            r.y += int((boite.y - 112) * 3.375) if boite.y > 120 else 0     # elle glisse comme dans le jeu
        if boite.y > 112 and self.rappels:       # elle entre ou sort : rien ne depasse sur les rappels du bas
            d.set_clip((0, 0, L, 494))
        self._bulle(d, r, pointe if portraits else None, sens)
        if lignes is None:     # kana ou signe inconnu : le texte d'origine, agrandi net
            zone = boite.inflate(-16, -12).clip(image_jeu.get_rect())
            if zone.w and zone.h and sum(pg.transform.average_color(image_jeu, zone)[:3]) > 450:
                k = min((r.w - 30) / zone.w, (r.h - 10) / zone.h)
                q = pg.transform.scale_by(image_jeu.subsurface(zone), k)
                d.blit(q, q.get_rect(center=r.center))
        else:
            if boite.y <= 124 or not self.rappels:
                self._ecrire(d, r, lignes)
            if self.depuis > 12 and any(lignes):
                x, y = r.right - 34, r.bottom - 26 + int(abs((t * 3) % 2 - 1) * 4)
                pg.draw.polygon(d, C.ENCRE, ((x - 3, y - 3), (x + 21, y - 3), (x + 9, y + 13)))
                pg.draw.polygon(d, C.BLEU, ((x, y - 1), (x + 18, y - 1), (x + 9, y + 10)))
        d.set_clip(None)
        if sombre:
            v = pg.Surface(r.size)
            v.set_alpha(int(255 * sombre))
            d.blit(v, r)
        if clair < 1:      # fondu par la palette : bulle, ombre, eclair et texte suivent la bulle d'origine
            z = r.union(r.move(7, 8)).inflate(8, 8)
            if portraits and pointe is not None:
                z.top -= 60
                z.height += 60
            d.fill([int(255 * clair)] * 3, z.clip((0, 0, L, H)), special_flags=pg.BLEND_MULT)
        if self.rappels:
            self._aide(d, jauge, acceleration)
            if clair < 1:
                d.fill([int(255 * clair)] * 3, (0, 466, L, H - 466), special_flags=pg.BLEND_MULT)

    def _cle(self, boite, sombre, portraits):
        """Tout ce qui change le decor : tant que rien ne bouge, on ne le recalcule pas."""
        e = self.emu
        reg, v, oam = e.bloc(0x4000000), e.bloc(0x6000000), bytearray(e.bloc(0x7000000))
        couches = []
        for bg in (1, 2, 3):
            cnt = struct.unpack_from('<H', reg, 8 + 2 * bg)[0]
            sb, cb = (cnt >> 8 & 31) * 0x800, (cnt >> 2 & 3) * 0x4000
            couches.append(hash((bytes(v[sb:sb + 0x800]), bytes(v[cb:cb + 0x4000]))))
        for n in range(0, 1024, 8):      # l'eclair de la bulle est redessine a part : ses images ne comptent pas
            t = oam[n + 4] | oam[n + 5] << 8
            if t & 1023 == 0 and oam[n] == 88 or t >> 12 == 8 and 400 <= t & 1023 < 480:
                oam[n:n + 6] = bytes(6)
        return (bytes(reg[0:2]), bytes(reg[8:32]), sombre, tuple(boite), bytes(e.bloc(0x5000000)), bytes(oam), tuple(couches),
                hash(bytes(v[0x10000:0x18000])), tuple((x, y, id(im), ex, ey) for x, y, im, ex, ey in portraits), tuple(sorted(self.pixel, key=str)))

    def _decor(self, image_jeu, boite, sombre, portraits):
        """Dessine le decor et les portraits dans self.plan (810x540). Faux : image du jeu telle quelle."""
        plan = self.plan
        fond = self.decor.image(self.emu, image_jeu, sombre, boite, self.palettes)
        if not fond:
            pg.transform.scale(image_jeu, (810, 540), plan)
            return False
        fond, dessus = fond
        points = fond.get_buffer().raw
        if points != self.fond_points:      # seul un portrait a bouge : le fond agrandi est deja pret
            self.fond_points = points
            pg.transform.smoothscale(fond.convert(self.fond_grand), (810, 540), self.fond_grand)   # leger flou
        plan.blit(self.fond_grand, (0, 0))
        self._poser(plan, portraits, dessus, sombre)
        return True

    @staticmethod
    def _poser(plan, portraits, dessus, sombre, x0=0):
        """Les portraits, puis ce qui passe devant eux."""
        for cx, cy, im, ex, ey in portraits:
            w, h = int(im.get_width() * ex * .844), int(im.get_height() * ey * .844)
            if w < 2 or h < 2:
                continue

            def pose():
                q = pg.transform.scale(im, (w, h))
                if sombre:
                    q.fill((*[int(255 * (1 - sombre))] * 3, 255), special_flags=pg.BLEND_RGBA_MULT)
                return q, im
            q = C.garde(('pose', id(im), w, h, sombre), pose)[0]
            plan.blit(q, (x0 + int(cx * 3.375 - w / 2), int(cy * 3.375 - h / 2)))
        if dessus:
            plan.blit(pg.transform.scale(dessus, (810, 540)), (x0, 0))

    def _image(self, nom):
        if self.fond is None:
            try:
                self.fond = pg.image.load(str(ASSETS / nom))
            except (pg.error, OSError):
                self.fond = False
        return self.fond or None

    @staticmethod
    def _bulle(d, r, pointe, s=1):
        x, y, w, h = r
        P = [(x + 14, y), (x + w, y + 3), (x + w - 12, y + h), (x, y + h - 4)]
        ombre = [(a + 7, b + 8) for a, b in P]
        pg.draw.polygon(d, C.ENCRE, ombre)
        def trame():
            q = pg.Surface((w, h), pg.SRCALPHA)
            forme = [(a - x, b - y) for a, b in P]
            pg.draw.polygon(q, (255, 255, 255, 255), forme)
            raies = pg.Surface((w, h), pg.SRCALPHA)
            raies.fill((255, 251, 255, 255))
            for j in range(3, h, 6):      # fines rayures, comme les bulles d'Advance 3
                raies.fill((226, 232, 250, 255), (0, j, w, 3))
            q.blit(raies, (0, 0), special_flags=pg.BLEND_RGBA_MIN)
            return q
        d.blit(C.garde(('trame', w, h), trame), (x, y))
        pg.draw.polygon(d, C.ENCRE, P, 6)
        if pointe is not None:     # eclair vers celui qui parle
            bx = max(x + 90, min(x + w - 90, int(480 + (pointe - 120) * 3.9)))
            # l'eclair entier est retourne (base comprise) : retourner les seules pointes le croisait a gauche
            Q = [(bx + s * a, y + b) for a, b in ((-34, 4), (6, -24), (-2, -22), (44, -58), (18, -20), (28, -20), (34, 4))]
            pg.draw.polygon(d, (255, 251, 255), Q)
            pg.draw.lines(d, C.ENCRE, False, Q, 5)

    def _ecrire(self, d, r, lignes):
        """Lettrage des menus (gras, jamais lisse) agrandi en gros points ; aucune ligne coupee."""
        large = lambda n: max((C._police('tahomabd.ttf', n).size(''.join(s for s, _ in l))[0] for l in lignes), default=0)
        for n, k in ((13, 3), (12, 3), (11, 3), (10, 3), (14, 2), (13, 2), (12, 2), (11, 2), (10, 2), (9, 2)):
            if large(n) * k <= r.w - 72:
                break
        f = C._police('tahomabd.ttf', n)
        pas = min(46, (r.h - 14) // 2)
        for i, ligne in enumerate(lignes):
            x = r.x + 40
            for texte, coul in ligne:
                s = C.garde(('dlg', texte, coul, n, k), lambda: pg.transform.scale_by(f.render(texte, False, coul), k))
                d.blit(s, (x, r.y + r.h // 2 - pas + i * pas + (pas - s.get_height()) // 2))
                x += s.get_width()

    def _aide(self, d, jauge, acceleration):
        a, p = AIDE[self.langue]
        C.zone(d, (0, 494, L, 46), ((0, .1), (.2, .02), (.24, .14), (.7, .04), (.74, .16), (1, .06), (1, 1), (0, 1)), 170)
        x = 14 + C.ecusson(d, 'B', 14, 518) + 6
        C.petit(d, a + (' >>' if acceleration else ''), x, 518, C.JAUNE if acceleration else C.BLANC)
        largeur = C.petit(d, p, L - 12, 518, a='d')
        x = L - 12 - largeur
        e = C.garde(('ecusson', 'START', C.boutons.style), lambda: C._ecusson('START')).get_width()
        C.ecusson(d, 'START', x - 8 - e, 518)
        if jauge > 0:
            q = pg.Rect(x - 8 - e, 472, largeur + 8 + e, 14)
            pg.draw.rect(d, C.ENCRE, q.inflate(8, 8))
            pg.draw.rect(d, (70, 74, 100), q)
            pg.draw.rect(d, C.JAUNE, (q.x, q.y, int(q.w * min(1, jauge)), q.h))

    def attente(self, d, t):
        """Pendant qu'une scene est passee : du noir, et en bas a droite trois fleches qui s'allument l'une apres l'autre."""
        d.fill((0, 0, 0))
        for i in range(3):
            v = max(0.0, 1 - ((t * 1.6 - i / 4) % 1) * 1.7)          # vient de s'allumer : 1, puis s'eteint
            c = tuple(round(a + (b - a) * v) for a, b in zip((150, 74, 0), C.JAUNE))
            if v > .75:
                c = tuple(round(a + (255 - a) * (v - .75) * 2.4) for a in c)
            x, y = 806 + i * 40, 486
            pg.draw.polygon(d, c, ((x, y - 20), (x + 30, y), (x, y + 20)))


class Passeur:
    """Fait lire la scene au jeu a toute vitesse (memes appuis A qu'un lecteur) : l'etat obtenu est celui
    d'une scene lue. S'arrete des que la bulle a disparu 3 s, sur un combat, un choix ou un menu."""
    REPOS, MAXI = 180, 40000

    def __init__(self, scene, fini):
        self.scene, self.fini = scene, fini     # fini() : vrai si l'on ne doit plus rien toucher
        self.total = self.sans = self.n = 0

    def avancer(self, budget=.013):
        """Quelques images ; renvoie True quand la scene est passee."""
        e = self.scene.emu
        t = time.perf_counter()
        present = self.scene.boite() is not None
        while True:
            if self.total % 6 == 0:
                present = self.scene.boite() is not None
                self.scene.suivre()                 # pour l'aide : retenir les repliques passees
                self.sans = 0 if present else self.sans + 6
            # jamais d'appui sans bulle (sur la carte, A choisirait un lieu) ni sur un choix OUI / NON
            if self.scene.choix():
                return True
            appui = present and self.n % 10 < 4
            self.n = self.n + 1 if present or self.n % 10 else 0
            e.trame(('A',) if appui else (), False)
            self.total += 1
            if self.sans >= self.REPOS or self.total >= self.MAXI or self.fini():
                return True
            if time.perf_counter() - t > budget:
                return False

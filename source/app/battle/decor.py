"""Redessine le fond d'une scene de dialogue (couches BG1 a BG3 et petits sprites) sans les portraits, pour poser
ceux-ci en HD. Le resultat est compare a l'image du jeu : au moindre doute, None et l'on garde l'image d'origine."""
import struct
import pygame as pg

DEUX = [bytes((o & 15, o >> 4)) for o in range(256)]
BANQUE = [bytes([0] + [(b * 16 + v) & 255 for v in range(1, 256)]) for b in range(16)]
DIMS = (((8, 8), (16, 16), (32, 32), (64, 64)), ((16, 8), (32, 8), (32, 16), (64, 32)), ((8, 16), (8, 32), (16, 32), (32, 64)))


def couleurs(pal):
    return [((p & 31) * 255 // 31, (p >> 5 & 31) * 255 // 31, (p >> 10 & 31) * 255 // 31) for (p,) in struct.iter_unpack('<H', pal)]


class Decor:
    def __init__(self):
        self.couches, self.sprites, self.en_cours = {}, {}, False
        self.sans_fleche = False   # Collection : pas de rappels en bas, donc cacher la fleche d'origine

    def _couche(self, bg, carte, tuiles, huit, taille, budget):
        """(indices de la couche, cases restant permises). Seules les cases dont le dessin a change sont refaites,
        au plus `budget` par image : None tant que la couche n'est pas complete."""
        W, H = 512 if taille & 1 else 256, 512 if taille & 2 else 256
        c = self.couches.get(bg)
        if c is None or c['cle'] != (carte, huit, taille):
            places = {}
            for bloc in range(len(carte) // 0x800):
                bx = (bloc % 2 if taille & 1 else 0) * 256
                by = (bloc // (2 if taille & 1 else 1)) * 256
                for i, (e,) in enumerate(struct.iter_unpack('<H', carte[bloc * 0x800:bloc * 0x800 + 0x800])):
                    places.setdefault(e, []).append((by + i // 32 * 8) * W + bx + i % 32 * 8)
            c = self.couches[bg] = dict(cle=(carte, huit, taille), places=places, dessins={}, pix=bytearray(W * H), taille=(W, H), im=None)
        n = 64 if huit else 32
        for e, places in c['places'].items():
            t = tuiles[(e & 1023) * n:(e & 1023) * n + n]
            if c['dessins'].get(e) == t:
                continue
            if budget <= 0:
                return None, 0
            budget -= len(places) // 4 + 1
            c['dessins'][e], c['im'] = t, None
            r = t if huit else b''.join(DEUX[o] for o in t).translate(BANQUE[e >> 12])
            r = r.ljust(64, b'\0')
            rangs = [r[k:k + 8] for k in range(0, 64, 8)]
            if e & 0x400:
                rangs = [x[::-1] for x in rangs]
            if e & 0x800:
                rangs = rangs[::-1]
            pix = c['pix']
            for k in places:
                for x in rangs:
                    pix[k:k + 8] = x
                    k += W
        return c, budget

    def _sprite(self, tuiles, pal, w, h):
        cle = (tuiles, pal, w)
        im = self.sprites.get(cle)
        if im is None:
            pix = bytearray(w * h)
            for n in range(w * h // 64):
                for y in range(8):
                    k, o = (n // (w // 8) * 8 + y) * w + n % (w // 8) * 8, n * 32 + y * 4
                    pix[k:k + 8] = b''.join(DEUX[v] for v in tuiles[o:o + 4])
            im = pg.image.frombuffer(bytes(pix), (w, h), 'P')
            im.set_palette(couleurs(pal))
            im.set_colorkey(0)
            if len(self.sprites) > 80:
                self.sprites.clear()
            im = self.sprites[cle] = im
        return im

    def devant(self, emu, bulle, portraits):
        """Pour un dialogue pose sur la carte en vue large : (sprites a cacher de la carte, rectangles des sprites, ceux qui
        passent devant les portraits en 240x160 ou None)."""
        v, pal, oam = emu.bloc(0x6000000), emu.bloc(0x5000000), emu.bloc(0x7000000)
        caches, rects, petits, rang = [], [], [], {}
        for n in range(128):
            a, b, t = struct.unpack_from('<3H', oam, n * 8)
            if a & 0x300 == 0x200 or a >> 14 == 3 or 160 <= (a & 255) < 192:
                continue
            w, h = DIMS[a >> 14][b >> 14]
            x, y = b & 511, a & 255
            x, y = x - 512 if x >= 256 else x, y - 256 if y >= 160 else y
            double, pn = 2 if a & 0x300 == 0x300 else 1, t >> 12
            rects.append(pg.Rect(x, y, w * double, h * double))
            if pn in portraits and w >= 32 and h >= 32:
                rang[pn] = min(rang.get(pn, (9, 999)), (t >> 10 & 3, n))
                caches.append(n)
            elif w == h == 32 and (t & 1023 == 0 and y == 88 or pn == 8 and 400 <= t & 1023 < 480) or w <= 16 and h <= 16 and y >= bulle.bottom - 20:
                caches.append(n)
            elif not a & 0x2c00:
                petits.append((n, a, b, t, x, y, w, h))
        dessus, limite = None, min(rang.values(), default=(-1, 0))
        for n, a, b, t, x, y, w, h in reversed(petits):
            if (t >> 10 & 3, n) < limite:
                d = 0x10000 + (t & 1023) * 32
                im = self._sprite(bytes(v[d:d + w * h // 2]), bytes(pal[0x200 + (t >> 12) * 32:0x220 + (t >> 12) * 32]), w, h)
                if not a & 0x100:
                    im = pg.transform.flip(im, bool(b & 0x1000), bool(b & 0x2000))
                if dessus is None:
                    dessus = pg.Surface((240, 160), 0, 32)
                    dessus.fill((255, 0, 255))
                    dessus.set_colorkey((255, 0, 255))
                dessus.blit(im, (x, y))
                caches.append(n)
        return caches, rects, dessus

    def image(self, emu, jeu, sombre, bulle, portraits):
        """(fond, dessus) en 240x160, sans bulle ni portraits, ou None. dessus : les sprites places devant les
        portraits (OUI / NON, emotes), ou None. portraits : numeros de palette des portraits."""
        reg, v, pal, oam = emu.bloc(0x4000000), emu.bloc(0x6000000), emu.bloc(0x5000000), emu.bloc(0x7000000)
        dispcnt = struct.unpack_from('<H', reg, 0)[0]
        if dispcnt & 7:
            return None
        fond = couleurs(pal[:512])
        ordre, budget, self.en_cours = [], 140, False
        for bg in (1, 2, 3):
            if not dispcnt & 256 << bg:
                continue
            cnt, h, y = struct.unpack_from('<H', reg, 8 + 2 * bg)[0], *struct.unpack_from('<2H', reg, 16 + 4 * bg)
            sb, cb, taille = (cnt >> 8 & 31) * 0x800, (cnt >> 2 & 3) * 0x4000, cnt >> 14
            huit = bool(cnt & 0x80)
            carte = bytes(v[sb:sb + 0x800 * (1, 2, 2, 4)[taille]])
            c, budget = self._couche(bg, carte, bytes(v[cb:min(0x10000, cb + (0x10000 if huit else 0x8000))]), huit, taille, budget)
            if c is None:
                self.en_cours = True
                return None
            if c['im'] is None or c['pal'] != fond:
                if c['im'] is None:
                    c['im'] = pg.image.frombuffer(bytes(c['pix']), c['taille'], 'P')
                c['im'].set_palette(fond)
                c['im'].set_colorkey(0)
                c['pal'] = fond
            ordre.append((cnt & 3, bg, c['im'], h & 511, y & 511))
        s = pg.Surface((240, 160), 0, 32)
        s.fill(fond[0])
        for _, _, im, h, y in sorted(ordre, key=lambda q: q[:2], reverse=True):
            W, H = im.get_size()
            for ox in range(-(h % W), 240, W):
                for oy in range(-(y % H), 160, H):
                    s.blit(im, (ox, oy))
        caches = [bulle.inflate(4, 4)] if bulle else []
        petits, rang = [], {}
        for n in range(128):
            a, b, t = struct.unpack_from('<3H', oam, n * 8)
            if a & 0x300 == 0x200 or a >> 14 == 3 or 160 <= (a & 255) < 192:
                continue
            w, h = DIMS[a >> 14][b >> 14]
            x, y = b & 511, a & 255
            x, y = x - 512 if x >= 256 else x, y - 256 if y >= 160 else y
            double = 2 if a & 0x300 == 0x300 else 1
            caches.append(pg.Rect(x, y, w * double, h * double))
            pn = t >> 12
            if pn in portraits and w >= 32 and h >= 32:
                rang[pn] = min(rang.get(pn, (9, 999)), (t >> 10 & 3, n))
                continue
            if w == h == 32 and (t & 1023 == 0 and y == 88 or pn == 8 and 400 <= t & 1023 < 480):
                continue     # portrait, ou eclair de la bulle (redessine en grand)
            if a & 0x2000:
                return None
            if self.sans_fleche and bulle and w <= 16 and h <= 16 and y >= bulle.bottom - 20:
                continue
            petits.append((n, a, b, t, x, y, w, h))
        limite = min(rang.values(), default=(9, 999))
        dessus = None
        for n, a, b, t, x, y, w, h in reversed(petits):
            d = 0x10000 + (t & 1023) * 32
            im = self._sprite(bytes(v[d:d + w * h // 2]), bytes(pal[0x200 + (t >> 12) * 32:0x220 + (t >> 12) * 32]), w, h)
            if not a & 0x100:
                im = pg.transform.flip(im, bool(b & 0x1000), bool(b & 0x2000))
            if (t >> 10 & 3, n) < limite:
                if dessus is None:
                    dessus = pg.Surface((240, 160), 0, 32)
                    dessus.fill((255, 0, 255))
                    dessus.set_colorkey((255, 0, 255))
                dessus.blit(im, (x, y))
            else:
                s.blit(im, (x, y))
        if sombre:
            s.fill([int(255 * (1 - sombre))] * 3, special_flags=pg.BLEND_RGB_MULT)
        tout = s
        if dessus:
            tout = s.copy()
            tout.blit(dessus, (0, 0))
        essais = faux = 0
        for y in range(5, 160, 13):
            for x in range(4, 240, 17):
                if any(r.collidepoint(x, y) for r in caches):
                    continue
                essais += 1
                p, q = tout.get_at((x, y)), jeu.get_at((x, y))
                faux += abs(p.r - q.r) + abs(p.g - q.g) + abs(p.b - q.b) > 40
        return (s, dessus) if essais > 20 and faux <= essais // 25 else None

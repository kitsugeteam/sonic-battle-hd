"""Menu de reglage d'Emerl : illustration officielle et fond en HD, menu d'origine en pixel art, plus petit.
Les couches du menu (cadres, lignes, objets) sont relues en memoire ; le portrait et le fond du jeu sont remplaces."""
import struct
from pathlib import Path
import pygame as pg

ICI = Path(__file__).resolve().parent / 'emerlhd'
HAUT, LARG_E, MARGE = 885, 592, 45      # Emerl dans emerl.png (echelle 1080p) et la marge de son ombre
BAS, HAUTS = bytes(v & 15 for v in range(256)), bytes(v >> 4 for v in range(256))
TAILLES = (((8, 8), (16, 16), (32, 32), (64, 64)), ((16, 8), (32, 8), (32, 16), (64, 32)), ((8, 16), (8, 32), (16, 32), (32, 64)))


class Menu:
    def __init__(self):
        self.fond = pg.image.load(str(ICI / 'fond.png'))
        self.emerl = pg.image.load(str(ICI / 'emerl.png'))
        self.tuiles, self.taille = {}, None
        self.reset()

    def reset(self):
        self.boite, self.pos = None, None

    # ------------------------------------------------------------ couches du jeu
    def _tuile(self, donnees, palette, h, v):
        cle = (donnees, palette, h, v)
        s = self.tuiles.get(cle)
        if s is None:
            if len(self.tuiles) > 6000:
                self.tuiles.clear()
            if len(donnees) == 32:                      # 16 couleurs : deux points par octet
                points = bytearray(64)
                points[0::2], points[1::2] = donnees.translate(BAS), donnees.translate(HAUTS)
            else:
                points = bytearray(donnees)
            s = pg.image.frombuffer(points, (8, 8), 'P')
            couleurs = []
            for c, in struct.iter_unpack('<H', palette):
                couleurs.append(((c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10 & 31) * 255 // 31))
            s.set_palette(couleurs)
            s = pg.transform.flip(s, h, v) if h or v else s.copy()
            s.set_colorkey(0)
            self.tuiles[cle] = s
        return s

    def _plan(self, ou, reg, pal, v, k):
        cnt = struct.unpack_from('<H', reg, 8 + 2 * k)[0]
        hx, vy = (a & 511 for a in struct.unpack_from('<2H', reg, 16 + 4 * k))
        large, haut = ((32, 32), (64, 32), (32, 64), (64, 64))[cnt >> 14]
        cb, sb, plein = (cnt >> 2 & 3) * 0x4000, (cnt >> 8 & 31) * 0x800, cnt & 0x80
        n = 64 if plein else 32
        for j in range(21):
            y = (vy // 8 + j) % haut
            for i in range(31):
                x = (hx // 8 + i) % large
                bloc = (x >= 32) + (y >= 32) * (2 if large == 64 else 1)
                t = struct.unpack_from('<H', v, sb + bloc * 0x800 + ((y % 32) * 32 + x % 32) * 2)[0]
                a = cb + (t & 1023) * n
                d = v[a:a + n]
                if d.count(0) == n:
                    continue
                p = pal[:512] if plein else pal[(t >> 12) * 32:(t >> 12) * 32 + 32]
                ou.blit(self._tuile(d, p, bool(t & 0x400), bool(t & 0x800)), (i * 8 - (hx & 7), j * 8 - (vy & 7)))

    def _objets(self, ou, reg, pal, v, oam):
        ligne1 = struct.unpack_from('<H', reg, 0)[0] & 0x40
        for num in range(127, -1, -1):
            a, b, t = struct.unpack_from('<3H', oam, num * 8)
            if a & 0x300 == 0x200 or a >> 14 == 3:
                continue
            w, h = TAILLES[a >> 14][b >> 14]
            x, y = b & 511, a & 255
            x, y = x - 512 if x >= 256 else x, y - 256 if y >= 160 else y
            if x >= 240 or x + w <= 0 or y + h <= 0:
                continue
            plein, affine = a & 0x2000, a & 0x100
            fh, fv = bool(b & 0x1000) and not affine, bool(b & 0x2000) and not affine
            n, pas = (64, 2) if plein else (32, 1)
            p = pal[512:1024] if plein else pal[512 + (t >> 12) * 32:544 + (t >> 12) * 32]
            for j in range(h // 8):
                for i in range(w // 8):
                    u = j * (w // 8 * pas if ligne1 else 32) + i * pas
                    ad = 0x10000 + (((t & 1023) + u) * 32) % 0x8000
                    d = v[ad:ad + n]
                    if len(d) == n and d.count(0) < n:
                        ou.blit(self._tuile(d, p, fh, fv), (x + (w - 8 - i * 8 if fh else i * 8), y + (h - 8 - j * 8 if fv else j * 8)))

    def interface(self, emu):
        """Le menu seul (240 x 160, transparent autour) : objets, cadres (BG0) et lignes (BG1, a moitie)."""
        reg, pal, v, oam = (emu.bloc(a) for a in (0x4000000, 0x5000000, 0x6000000, 0x7000000))
        affiche = struct.unpack_from('<H', reg, 0)[0]
        ui = pg.Surface((240, 160), pg.SRCALPHA, 32)
        if affiche & 0x200:
            self._plan(ui, reg, pal, v, 1)
            ui.fill((255, 255, 255, 144), special_flags=pg.BLEND_RGBA_MULT)
        if affiche & 0x100:
            self._plan(ui, reg, pal, v, 0)
        if affiche & 0x1000:
            self._objets(ui, reg, pal, v, oam)
        return ui

    # ------------------------------------------------------------ l'ecran
    def _adapter(self, w, h):
        self.taille = (w, h)
        self.f = pg.transform.smoothscale(self.fond, (w, h))
        k = h / 1080
        self.e = pg.transform.smoothscale(self.emerl, (round(self.emerl.get_width() * k), round(self.emerl.get_height() * k)))
        self.pos = None

    def dessiner(self, out, emu):
        if out.get_width() > 1920 or out.get_height() > 1200:      # au-dela de 1080p : compose en 1080p, puis agrandi
            W, H = out.get_size()
            f = max(W / 1920, H / 1080)
            taille = (round(W / f), round(H / f))
            if getattr(self, 'petit', None) is None or self.petit.get_size() != taille:
                self.petit = pg.Surface(taille, 0, out)
            pg.transform.scale(self.dessiner(self.petit, emu), (W, H), out)
            return out
        W, H = out.get_size()
        w, h = min(W, H * 16 // 9), min(H, W * 9 // 16)
        if (w, h) != self.taille:
            self._adapter(w, h)
        if (w, h) != (W, H):
            out.fill((0, 0, 0))
        ecran = out.subsurface(((W - w) // 2, (H - h) // 2, w, h))
        ui = self.interface(emu)
        vu = ui.get_bounding_rect()
        # la boite ne bouge que si le menu change vraiment (pas pour le curseur qui respire)
        if vu.w and (self.boite is None or max(abs(vu.left - self.boite.left), abs(vu.right - self.boite.right),
                                                abs(vu.top - self.boite.top), abs(vu.bottom - self.boite.bottom)) > 4):
            self.boite = vu
        b = self.boite or pg.Rect(0, 0, 240, 160)
        z = max(1, round(h / 240))                     # points nets : x3 en 720p, x4 en 1080p (au lieu de x4,5 et x6,75)
        k = h / 1080
        large_e, large_m = LARG_E * k, b.w * z
        ecart = (80 if large_m < 450 * h / 720 else 36) * h / 720
        gauche = (w - (large_e + ecart + large_m)) / 2
        but = (gauche, gauche + large_e + ecart - b.x * z, (h - b.h * z) / 2 - b.y * z)     # Emerl, puis le menu
        self.pos = but if self.pos is None else tuple(a + (c - a) * .22 for a, c in zip(self.pos, but))
        ex, mx, my = (round(a) for a in self.pos)
        ecran.blit(self.f, (0, 0))
        ecran.blit(self.e, (ex - round(MARGE * k), round((h - HAUT * k) / 2 - 9 * k - MARGE * k)))
        # fondu par la palette (sortie) : le fond et Emerl s'assombrissent avec le menu
        clair = max(max(c & 31, c >> 5 & 31, c >> 10 & 31) for c, in struct.iter_unpack('<H', emu.bloc(0x5000000)))
        if clair < 31:
            ecran.fill((255 * clair // 31,) * 3, special_flags=pg.BLEND_MULT)
        ecran.blit(pg.transform.scale(ui, (240 * z, 160 * z)), (mx, my))
        reg = emu.bloc(0x4000000)                      # fondus du jeu
        mode, y = struct.unpack_from('<H', reg, 0x50)[0] >> 6 & 3, min(16, reg[0x54] & 31)
        if mode == 3 and y:
            ecran.fill((255 * (16 - y) // 16,) * 3, special_flags=pg.BLEND_MULT)
        elif mode == 2 and y:
            ecran.fill((255 * y // 16,) * 3, special_flags=pg.BLEND_ADD)
        return out

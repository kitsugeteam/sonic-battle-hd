"""Carte gagnee (« ... acquis ») : memes dessins du jeu, carte un peu plus petite, panneau sur toute la largeur.
Pixel art garde (agrandissement entier). Les couches sont relues en memoire : BG3 fond du panneau, BG1 rails et
crochets (ils glissent avec la carte), BG0 texte, objets carte et fleche."""
import struct
import pygame as pg

import emerlhd

ECRAN = 0x8035259
NOIR = (0, 0, 0, 0)


class Carte(emerlhd.Menu):
    def __init__(self):
        self.tuiles, self.petit = {}, None

    def _fond(self, ou, reg, pal, v):
        """BG3 sur toute la largeur de la toile (la carte de tuiles se repete)."""
        cnt = struct.unpack_from('<H', reg, 14)[0]
        hx, vy = (a & 511 for a in struct.unpack_from('<2H', reg, 28))
        cb, sb = (cnt >> 2 & 3) * 0x4000, (cnt >> 8 & 31) * 0x800
        oy = (ou.get_height() - 160) // 2
        ox = (ou.get_width() - 240) // 2
        dx = (hx - ox) % 256
        for j in range(21):
            y = (vy // 8 + j) % 32
            for i in range(ou.get_width() // 8 + 2):
                x = (dx // 8 + i) % 32
                t = struct.unpack_from('<H', v, sb + (y * 32 + x) * 2)[0]
                a = cb + (t & 1023) * 32
                d = v[a:a + 32]
                if d.count(0) < 32:
                    p = pal[(t >> 12) * 32:(t >> 12) * 32 + 32]
                    ou.blit(self._tuile(d, p, bool(t & 0x400), bool(t & 0x800)), (i * 8 - (dx & 7), oy + j * 8 - (vy & 7)))

    def toile(self, emu, taille):
        """L'ecran redessine en points du jeu, sur une toile de la taille demandee (au moins 240 x 160)."""
        reg, pal, v, oam = (emu.bloc(a) for a in (0x4000000, 0x5000000, 0x6000000, 0x7000000))
        cw, ch = taille
        ox, oy = (cw - 240) // 2, (ch - 160) // 2
        affiche = struct.unpack_from('<H', reg, 0)[0]
        t = pg.Surface(taille, 0, 32)
        r, g, b = (((struct.unpack_from('<H', pal, 0)[0] >> s) & 31) * 255 // 31 for s in (0, 5, 10))
        t.fill((r, g, b))
        # glissement d'origine de la carte, etire pour qu'elle entre et sorte par les bords de la toile
        hx = struct.unpack_from('<H', reg, 20)[0] & 511
        glisse = 256 - (hx + 256) % 512
        dx = round(glisse * (cw / 2 + 48) / 168)
        if affiche & 0x800:
            self._fond(t, reg, pal, v)
        if affiche & 0x200:
            fixe = bytearray(reg)
            fixe[20:22] = b'\0\0'
            rails = pg.Surface((240, 160), pg.SRCALPHA, 32)
            self._plan(rails, fixe, pal, v, 1)
            bout = rails.subsurface((0, 0, 8, 160))
            for x in range(0, cw, 8):
                t.blit(bout, (x, oy))
            crochets = rails.subsurface((64, 0, 112, 160))
            t.blit(crochets, (ox + 64 + dx, oy))
        if affiche & 0x100:
            texte = pg.Surface((240, 160), pg.SRCALPHA, 32)
            self._plan(texte, reg, pal, v, 0)
            t.blit(texte, (ox, oy))
        if affiche & 0x1000:
            for num in range(127, -1, -1):
                a, b, c = struct.unpack_from('<3H', oam, num * 8)
                if a & 0x300 == 0x200 or a >> 14 == 3:
                    continue
                w, h = emerlhd.TAILLES[a >> 14][b >> 14]
                x, y = b & 511, a & 255
                carte = y < 136                       # sinon : la fleche « suite », avec le texte
                if carte:                             # la place du sprite, suivie meme hors de l'ecran d'origine
                    x = (x - glisse - 40) % 512 + 40 + dx
                elif x >= 256:
                    x -= 512
                seul = bytearray(b'\0\x02' * 4 * 128)
                seul[0:6] = struct.pack('<3H', a & 0xFF00, b & 0xFE00, c)
                s = pg.Surface((240, 160), pg.SRCALPHA, 32)
                self._objets(s, reg, pal, v, bytes(seul))
                t.blit(s, (ox + x, oy + (y - 256 if y >= 160 else y)), (0, 0, w, h))
        return t

    def dessiner(self, out, emu):
        W, H = out.get_size()
        w, h = min(W, H * 16 // 9), min(H, W * 9 // 16)
        z = max(2, round(h / 200))                    # x4 en 720p, x5 en 1080p (au lieu de x4,5 et x6,75)
        t = self.toile(emu, (max(240, -(-w // z)), max(160, -(-h // z))))
        if (w, h) != (W, H):
            out.fill((0, 0, 0))
        ecran = out.subsurface(((W - w) // 2, (H - h) // 2, w, h))
        grand = pg.transform.scale(t, (t.get_width() * z, t.get_height() * z))
        ecran.blit(grand, ((w - grand.get_width()) // 2, (h - grand.get_height()) // 2))
        return out

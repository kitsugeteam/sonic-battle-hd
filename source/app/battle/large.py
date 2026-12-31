"""Combattants, objets et ombres gardes jusqu'aux bords de la vue elargie. Le jeu ne les dessine plus des qu'ils sortent de son cadre de
240 x 160 ; les memes comparaisons sont elargies ici, dans la copie en memoire de la cartouche. A appeler apres stick.retoucher : les deux
petites fonctions prennent la place laissee libre par celle de la camera. Les murs sont deja elargis (jeu.py, collection.py)."""
import struct

LIBRE = 0x176e4 + 40                    # reste de la fonction remplacee par stick.py
MARGE = 0x60                            # de chaque cote ; le zoom du stick droit en montre 89
# (ajout x, limite x, decalage de la limite, borne basse, borne haute) : combattants, ombres, objets
SITES = ((0x7142, 0x7146, 0x7154, 0x715e, 0), (0x72a0, 0x72a4, 0x72b0, 0x72b8, 0), (0xfaf4, 0xfaf8, 0xfb14, 0xfb20, 1))


def _borne(adresse, normal, voulu):     # r0 = borne du jeu ; si c'est la valeur normale, celle de la vue elargie
    return struct.pack('<6HI', 0x4802, 0x7800, 0x2800 | normal, 0xD100, 0x2000 | voulu, 0x4770, adresse)


def _appel(rom, a, but):
    d = but - a - 4
    rom[a:a + 4] = struct.pack('<2H', 0xF000 | d >> 12 & 0x7FF, 0xF800 | d >> 1 & 0x7FF)


def retoucher(rom):
    bas, haut = LIBRE, LIBRE + 16
    rom[bas:bas + 16], rom[haut:haut + 16] = _borne(0x30017c0, 160, 197), _borne(0x30016d0, 0, 12)      # y de -52 a 197 : sans ambiguite sur 8 bits
    for x, lim, b, h, pousse in SITES:
        assert rom[x] == 0x40 and rom[lim] == 0x98 and rom[b + 1] == 0x48 and rom[h + 1] == 0x48, 'combattants de Battle introuvables'
        rom[x], rom[lim] = 0x40 + MARGE, 0x98 + MARGE
        if pousse:                      # une instruction utile entre les deux : on la passe devant
            rom[b:b + 2] = rom[b + 2:b + 4]
            b += 2
        _appel(rom, b, bas)
        _appel(rom, h, haut)
    return ville(rom)


# Passants, objets et enseignes de la carte : la vue (384 x 216) deborde du jeu de 72 points de chaque cote et de 28 en haut et en
# bas, le double contre un bord de la ville. DX et DY sont au plus ce que tiennent ces comparaisons sur 8 bits.
DX, DY = 111, 52
VILLE = ((0x41b6e, 0x18, 0xc), (0x41be4, 0x10, 8), (0x41ce2, 0x10, 8), (0x41dee, 0x18, 0xc), (0x41efa, 0x10, 8), (0x4367a, 0x10, 0), (0x439d2, 0x10, 0))


def ville(rom):
    for a, x, y in VILLE:
        lim = next(k for k in (a + 4, a + 2) if rom[k + 1] == 0x21)
        assert rom[a] == x and rom[lim] == 0x78 + x, 'passants de Battle introuvables'
        rom[a], rom[lim] = x + DX, 0x78 + x + DX
        for k in range(a + 8, a + 28, 2):
            if y and rom[k:k + 4] == bytes((y, 0x20, 0x40, 0x42)):              # -y <= haut
                rom[k] = y + DY
            elif y and rom[k] == 0xa0 + y and rom[k + 1] in (0x29, 0x2a):                 # haut <= 160 + y
                rom[k] = 0xa0 + DY + y
                break
            elif not y and rom[k:k + 2] == b'\x00\x28' and rom[k + 4:k + 6] == b'\xbf\x28':     # 0 <= pieds <= 191, elargi en une seule comparaison
                rom[k:k + 4], rom[k + 4], rom[k + 7] = bytes((DY + 2, 0x30, 0xc0, 0x46)), 0xbf + 12 + DY, 0xd8
                break
        else:
            raise AssertionError('passants de Battle introuvables')
    return rom

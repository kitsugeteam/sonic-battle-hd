"""Sonic Battle : 1 a 4 consoles reliees. La cartouche n'est retouchee que dans sa copie en memoire (vue plus large, camera commune)."""
import ctypes as c
from pathlib import Path
from commun import roms
from multi.liaison import Groupe, NOMS
from multi.battle.vue import console, stick, large
ICI = Path(__file__).resolve().parent
KO = 0x10ea48                                   # table « nombre de K.O. », premier choix


HAUTEUR, H_DESSIN, H_ORIGINE = 0x3001384, 0x3007FE8, 42     # hauteur d'un bloc : physique, dessin, valeur en combat d'origine


def retoucher(rom, ko=5):
    rom = bytearray(rom); assert rom[0x11d54:0x11d64] == bytes.fromhex('40462030000498214904884200d9c0e0') and rom[KO] == 5
    rom[0x11d56], rom[0x11d5a], rom[0x11d76] = 102, 222, 80; rom[0x11d6c:0x11d6e] = bytes.fromhex('af29'); stick.retoucher(rom); large.retoucher(rom)      # vue plus large, comme dans World
    for a, v in ((0x182f6, 0x8010), (0x18368, 0x8010), (0x1837c, 0x8010)):      # zoom et centre : la camera commune les donne
        assert int.from_bytes(rom[a:a + 2], 'little') == v; rom[a:a + 2] = b'\xc0\x46'
    # la hauteur des blocs (0x3001384) sert AUSSI aux collisions : le jeu la tire du zoom, or la camera commune le fait varier. Le dessin recoit sa
    # propre case (H_DESSIN, calculee du zoom) ; la physique garde la hauteur d'origine, ecrite a chaque image (combat.viser).
    for a in (0x11e34, 0x11f40, 0x1693c, 0x182d8):      # calcul de la hauteur, faces des murs, couche des toits
        assert int.from_bytes(rom[a:a + 4], 'little') == HAUTEUR; rom[a:a + 4] = H_DESSIN.to_bytes(4, 'little')
    rom[0x176e4:0x176e6] = b'\x70\x47'            # l'angle ne suit plus le heros
    return bytes(rom)


class Consoles(Groupe):
    def __init__(s, n):
        rom = retoucher(roms.charger('Sonic Battle')); s.n = n; s.lie = False; s.p = [console.Emu(rom, dll=ICI / 'coeurs' / f'{i + 1}.dll') for i in range(n)]
        for x in s.p: x.hz = 65536.0      # le coeur annonce 32768 puis sort le double, comme dans battle/jeu.py
        d = s.p[0].d; d.lien_creer.restype = c.c_void_p; s.lien = d.lien_creer()
        for i, x in enumerate(s.p): x.d.lien_brancher.argtypes = [c.c_void_p, c.c_int]; x.d.lien_brancher(s.lien, i)
        s.lie = True
    def ecrire(s, a, v, n=1):
        for x in s.p: x.ecrire(a, v, n)

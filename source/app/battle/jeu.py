"""Sonic Battle entier, comme sur la console, avec la HD de World par-dessus : arenes et ville en 16:9, dialogues, menu d'Emerl,
carte gagnee et pause redessines. Dialogues : B tenu accelere, START tenu une seconde passe la scene. Tire de World/battle/jeu.py."""
import functools
import os
import shutil
import sys
from pathlib import Path
import pygame as pg

ICI = Path(__file__).resolve().parent
if str(ICI) not in sys.path:
    sys.path.insert(0, str(ICI))
from emu import Emu          # noqa: E402
from rendu import Camera, est_arene, carte, CARTE, cotes, VUE  # noqa: E402
import stick  # noqa: E402
import large  # noqa: E402
from commun import roms      # noqa: E402
import hud                   # noqa: E402
import pausehd               # noqa: E402
import cartehd               # noqa: E402
import emerlhd               # noqa: E402
from dialogue import Scene, Passeur, AIDE   # noqa: E402
from aide import Aide        # noqa: E402
from accel import Accelere   # noqa: E402

PERSOS = ['sonic', 'tails', 'knuckles', 'shadow', 'rouge', 'amy', 'cream', 'gamma', 'chaos', 'emerl']      # dans l'ordre du jeu
A_SLOTS, A_SCORE_J, VIDE = 0x300524c, 0x3001647, 10
A_FICHE, PAS_FICHE, A_REGLE_EQUIPES, A_EQUIPES = 0x3001c50, 0xfc, 0x3002604, 0x3005268
A_ECRAN, A_LANGUE = 0x3002030, 0x3002187
CHOIX_COMBAT = (0x8029ba1, 0x8031155, 0x803b53d)      # combat, defi, entrainement : avant le combat
LANGUES = dict(ja=0, en=1, fr=2, de=3, es=4, it=5)
RACCORD = 10                                      # images pour passer de la carte au dialogue, et retour
FERMETURE, NOIR, OUVERTURE = 12, 45, 18          # scene passee, en images : fondu au noir, duree minimale, fondu d'ouverture
E_ARRIVEE = 0x80412dd                            # la carte se charge et sort du noir
COULEURS = 0x2001800                              # les couleurs qu'elle aura apres ce fondu
E_CARTE, E_EMERL, E_GENERIQUE, E_TITRE, E_MODES = 0x8041459, 0x8021f05, 0x803f0c9, 0x803e1b1, 0x8036889
MENUS = tuple(bytes.fromhex(h) for h in ('001f0b1e031d0b1c', '070f0b170f1f811e', '44004a04cd50031c'))


@functools.lru_cache(maxsize=1)
def _retouchee(rom):
    """Vue elargie, dans une copie en memoire. La cartouche du joueur n'est pas touchee."""
    rom = bytearray(rom)
    assert rom[0x11d54:0x11d64] == bytes.fromhex('40462030000498214904884200d9c0e0')
    rom[0x11d56], rom[0x11d5a], rom[0x11d76] = 102, 222, 80
    rom[0x11d6c:0x11d6e] = bytes.fromhex('af29')
    stick.retoucher(rom)
    large.retoucher(rom)
    return bytes(rom)


class Jeu:
    def __init__(self, dossier, langue='fr', hd=True):
        self.dossier = Path(dossier)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.sauve = self.dossier / 'battle.sav'
        self.langue, self.hd = langue, hd
        self.pcm = bytearray()
        self.hz, self.fps = 65536, 59.7275
        self.emu = self.cam = self._acc = self._passeur = None
        self.stick, self._stick = (0, 0), stick.Stick()
        self._sortie = self._d = self._voie = self._lien = None
        self._doux, self._rappel = 0, 0.0

    # ------------------------------------------------------------ demarrage
    def ouvrir(self):
        """Generateur : la cartouche s'allume."""
        self.fermer()
        yield 0.0
        rom = roms.charger()
        if self.hd:
            rom = _retouchee(rom)
        yield 0.3
        sram = self.sauve.read_bytes() if self.sauve.exists() else b''
        self.emu = Emu(rom, sram, self.pcm)
        self._sram = self._vue_sram = self.emu.sram()
        self.cam = Camera(self.emu)
        yield 0.6
        self._scene = Scene(self.emu, self.langue)
        self._scene.aide = self._aide = Aide(self.emu.rom, self.dossier)
        self._acc = Accelere(self.emu, self.pcm)      # dialogues acceleres : bips rapides, musique a sa vitesse
        self._saut = self._ouvre = 0     # passage d'une scene : images depuis le debut, puis images restantes du fondu d'ouverture
        self._fini = False
        self._passeur, self._jauge, self._recent, self._t, self._vite, self._n = None, 0.0, 99, 0, 0, 0
        self._regle = False          # langue du joueur donnee au premier ecran titre
        self._recit = None           # vrai dans l'histoire, faux dans les autres modes
        self.pcm.clear()
        self.emu.son = True
        yield 1.0

    def _reperer(self):
        """Ou en est la cartouche : ecran titre, menus, histoire."""
        ecran = self.emu.lire(A_ECRAN, 4)
        if ecran == E_TITRE and not self._regle:
            self._regle = True
            self.emu.ecrire(A_LANGUE, LANGUES.get(self.langue, 1))
        if ecran in (E_TITRE, E_MODES):
            self._recit = None
        elif ecran in (E_CARTE, E_ARRIVEE) or self._recent == 0:
            self._recit = True
        elif ecran in CHOIX_COMBAT:
            self._recit = False
        self._ecran = ecran

    def _parle(self):
        """La bulle d'un dialogue : seulement quand le jeu ecrit du texte."""
        return self._scene.boite() if self._scene.curseurs or self._recit else None

    # ------------------------------------------------------------ une image
    def trame(self, boutons, taille):
        im = self._trame(boutons, taille)
        if self._ouvre and not self._passeur:              # retour au jeu apres une scene passee : du noir a l'image
            self._ouvre -= 1
            im.fill((round(255 * (1 - self._ouvre / OUVERTURE)),) * 3, special_flags=pg.BLEND_MULT)
        return im

    def _trame(self, boutons, taille):
        if self._passeur:
            return self._passer_scene(taille)
        boutons, boite, acceleration = self._dialogue(set(boutons))
        if self._passeur:
            return self._passer_scene(taille)
        if self.hd:
            self._stick.pas(self.emu, self.stick)
            self.cam.vue = self._stick.vue(VUE)
        if acceleration and boite:     # l'image est montree sans son : musique et bips viennent d'Accelere
            son, self.emu.son = self.emu.son, False
            self.emu.trame(boutons, True)
            self.emu.son = son
            if son:
                self._acc.image(self._scene.lignes())
        else:
            if self._acc.actif:
                self._acc.rendre()
            self.emu.trame(boutons, True)
            self._acc.raccorder()
        self._n += 1
        if self._n % 45 == 0:
            self._sauver()
        self._t += 1 / 60
        self._scene.suivre()
        boite = self._parle()
        self._recent = 0 if boite else self._recent + 1
        self._reperer()
        if not self.hd:
            return self._brute(taille)
        if boite:
            return self._raccorder('dialogue', self._compose, taille, boite, acceleration)
        return self._raccorder('carte', self._image, taille)

    # ------------------------------------------------------------ dialogues de l'histoire
    def _dialogue(self, boutons):
        """Pendant un dialogue : B tenu accelere, START tenu 1 s passe la scene ; ni l'un ni l'autre ne va au jeu."""
        boite = None
        if self._recent < 40 and not est_arene(self.emu):
            boite = self._scene.boite()
            if self._scene.choix():      # OUI / NON : c'est au joueur de repondre
                self._jauge = 0.0
                return boutons - {'B', 'START'}, boite, False
            self._jauge = max(0.0, self._jauge + (1 / 60 if 'START' in boutons else -1 / 25))
            if self._jauge >= 1 and boite:
                self._jauge, self._passeur = 0.0, Passeur(self._scene, self._hors_dialogue)
                self._saut, self._fini = 0, False
                self._depart = self._sortie.copy() if self._sortie else None
                self.pcm.clear()
                return boutons, None, False
            acceleration = 'B' in boutons
            if acceleration and boite:     # 3 images de plus par image montree, avec des appuis A reguliers
                if self.emu.son:
                    self._acc.commencer()
                son, self.emu.son = self.emu.son, False
                for _ in range(3):
                    if self._scene.choix() or self._vite % 6 == 0 and (self._hors_dialogue() or self._scene.boite() is None):
                        break
                    self._vite += 1
                    self.emu.trame(('A',) if self._vite % 24 < 4 else (), False)
                self.emu.son = son
                self._vite += 1
                if self._scene.choix():
                    return boutons - {'B', 'START', 'A'}, boite, False
                return ({'A'} if self._vite % 24 < 4 else set()), boite, True
            return boutons - {'B', 'START'}, boite, False
        self._jauge = 0.0
        return boutons, None, False


    def _hors_dialogue(self):
        return est_arene(self.emu) or self.emu.bloc(0x4000000)[8:16] in MENUS


    def _raccorder(self, voie, dessiner, *a):
        """Carte et dialogue ont le meme decor, mais pas la meme finesse : l'un se fond dans l'autre en quelques images."""
        ville = self._ecran == E_CARTE and not est_arene(self.emu)
        if ville and self._voie not in (None, voie) and self._sortie:
            self._lien, self._doux = self._sortie.copy(), RACCORD
        self._voie = voie if ville else None
        im = dessiner(*a)
        if self._doux and self._lien and ville and self._lien.get_size() == im.get_size():
            self._lien.set_alpha(255 * self._doux // (RACCORD + 1))
            im.blit(self._lien, (0, 0))
            self._doux -= 1
        else:
            self._lien, self._doux = None, 0
        return im


    def _vue_large(self, caches, rects, bulle):
        """Le decor d'un dialogue ouvert sur la carte : la ville en vue large, au meme endroit. None au moindre doute."""
        v = self._ville(caches)
        if not v:
            return None
        for x in (4, CARTE[0] - 5):      # une piece plus petite que l'ecran : l'ancien decor, elargi, plutot que des bandes noires
            if not any(self._carte.get_at((x, y))[:3] != (0, 0, 0) for y in range(2, CARTE[1], 6)):
                return None
        jeu, essais, faux = self.emu.image(), 0, 0
        for y in range(5, 160, 13):
            for x in range(4, 240, 17):
                if not 0 <= x + v[0] < CARTE[0] or not 0 <= y + v[1] < CARTE[1] or bulle.inflate(4, 4).collidepoint(x, y) or any(r.collidepoint(x, y) for r in rects):
                    continue
                essais += 1
                p, q = self._carte.get_at((x + v[0], y + v[1])), jeu.get_at((x, y))
                faux += abs(p.r - q.r) + abs(p.g - q.g) + abs(p.b - q.b) > 40
        return self._carte if essais > 20 and faux <= essais // 10 else None      # le nom du lieu, centre autrement, en fausse quelques-uns


    def _compose(self, taille, boite, acceleration):
        if self._d is None:
            self._d = pg.Surface((960, 540), 0, 32)
        self._scene.composer(self._d, boite, self.emu.image(), self._t, self._jauge, acceleration,
                             self._vue_large if self._ecran == E_CARTE and not est_arene(self.emu) else None)
        return self._plein(taille)


    def _passer_scene(self, taille):
        if self._acc.actif:
            self._acc.rendre()
        self.emu.son = False
        self._voie = self._lien = None                     # apres le noir, pas de fondu depuis l'image des fleches
        self._saut += 1
        self._fini = self._fini or self._passeur.avancer()
        if self._fini and self._saut >= NOIR:              # jamais un simple clignotement, meme pour une scene tres courte
            self._passeur, self._recent, self._avant = None, 99, set()
            self._depart, self._ouvre = None, OUVERTURE
            self.pcm.clear()
            self.emu.son = True
            self.emu.trame((), True)
            self._sauver(True)
        if self._d is None:
            self._d = pg.Surface((960, 540), 0, 32)
        self._t += 1 / 60
        self._scene.attente(self._d, self._t)
        out = self._plein(taille)
        if self._saut < FERMETURE and self._depart and self._depart.get_size() == out.get_size():     # l'image s'eteint, les fleches arrivent
            v = round(255 * self._saut / FERMETURE)
            out.fill((v,) * 3, special_flags=pg.BLEND_MULT)
            self._depart.fill((round(255 * (1 - 1 / (FERMETURE - self._saut + 1))),) * 3, special_flags=pg.BLEND_MULT)
            out.blit(self._depart, (0, 0), special_flags=pg.BLEND_ADD)
        return out


    def _plein(self, taille):
        W, H = taille
        if self._sortie is None or self._sortie.get_size() != (W, H):
            self._sortie = pg.Surface((W, H), 0, 32)
        out = self._sortie
        w, h = min(W, H * 16 // 9), min(H, W * 9 // 16)
        if (w, h) != (W, H):
            out.fill((0, 0, 0))
        pg.transform.smoothscale(self._d, (w, h), out.subsurface(((W - w) // 2, (H - h) // 2, w, h)))
        return out


    # ------------------------------------------------------------ dessin
    def _toile(self, taille):
        if self._sortie is None or self._sortie.get_size() != tuple(taille):
            self._sortie = pg.Surface(taille, 0, 32)
        return self._sortie

    def _brute(self, taille):
        """HD coupee : l'image de la console, en 3:2, points nets."""
        W, H = taille
        out, f = self._toile(taille), min(W / 240, H / 160)
        w, h, k = int(240 * f), int(160 * f), max(1, int(f))
        out.fill((0, 0, 0))
        pg.transform.smoothscale(pg.transform.scale(self.emu.image(), (240 * k, 160 * k)), (w, h), out.subsurface(((W - w) // 2, (H - h) // 2, w, h)))
        return out

    def _image(self, taille):
        W, H = taille
        out = self._toile(taille)
        if self._ecran == E_EMERL:                         # menu d'Emerl : illustration et fond en HD
            if getattr(self, '_emerl', None) is None:
                self._emerl = emerlhd.Menu()
            self._emerl.dessiner(out, self.emu)
            return out
        if self._ecran == cartehd.ECRAN:                   # carte gagnee : plus petite, panneau elargi
            if getattr(self, '_gagnee', None) is None:
                self._gagnee = cartehd.Carte()
            self._gagnee.dessiner(out, self.emu)
            return out
        w16 = min(W, H * 16 // 9, 1280) & ~1
        self.cam.sans_hud = self._recit is False           # l'histoire garde l'affichage d'origine
        self.cam.pause_hd = self.emu.lire(A_LANGUE) in (LANGUES['fr'], LANGUES['en'])
        hd = self.cam.rendre((w16, w16 * 9 // 16))
        ville = False
        if hd is not None:
            src, (w, h) = hd, (min(W, H * 16 // 9), min(H, W * 9 // 16))
        elif self._sur_carte():
            src, (w, h), ville = self._carte, (min(W, H * 16 // 9), min(H, W * 9 // 16)), True
            k = max(1, h // src.get_height())              # points nets d'abord ; le lissage ne sert qu'au reste
            if k > 1:
                src = pg.transform.scale(src, (src.get_width() * k, src.get_height() * k))
        else:
            f = min(W / 240, H / 160)
            w, h, k = int(240 * f), int(160 * f), max(1, int(f))
            src = pg.transform.scale(self.emu.image(), (240 * k, 160 * k))
        if (w, h) != (W, H):
            out.fill((0, 0, 0))
        # generique de fin d'episode : l'illustration touche le bord droit de l'ecran d'origine, on la laisse au bord
        generique = hd is None and self._ecran == E_GENERIQUE
        r = (W - w if generique else (W - w) // 2, (H - h) // 2, w, h)
        if src.get_size() == (w, h):
            out.blit(src, r[:2])
        else:
            pg.transform.smoothscale(src, (w, h), out.subsurface(r))
        if hd is None and not ville and w < W and not generique:
            cotes(out, r)
        if hd is not None and self.cam.pause:
            pausehd.dessiner(out, r, self.cam.pause, self.emu.lire(A_LANGUE) == LANGUES['en'])
        if hd is not None and self.cam.hud:
            hud.dessiner(out, r, self._combattants())
        if hd is None and ville:                           # le rappel n'arrive qu'une fois la carte sortie du noir, en fondu
            self._rappel = min(1.0, self._rappel + 1 / 20) if self._ecran == E_CARTE else 0.0
            haut = pg.Rect(r).clip(out.get_rect())
            haut.height = min(haut.height, round(46 * w / 960) + 2)
            dessous = out.subsurface(haut).copy() if self._rappel < 1 else None
            if self._rappel:
                self._aide.dessiner(out, r)
            if dessous and self._rappel:
                dessous.set_alpha(round(255 * (1 - self._rappel)))
                out.blit(dessous, haut)
        else:
            self._rappel = 0.0
        return out

    def _sur_carte(self):
        """Histoire, carte de la ville : elle est dessinee en plus large dans self._carte."""
        return bool(self._ecran in (E_CARTE, E_ARRIVEE) and not est_arene(self.emu) and self._ville())

    def _ville(self, caches=None):
        if not hasattr(self, '_carte'):
            self._carte = pg.Surface(CARTE, 0, 32)
        finale = bytes(self.emu.bloc(0x2000000)[COULEURS - 0x2000000:COULEURS - 0x2000000 + 512]) if self._ecran == E_ARRIVEE else None
        return carte(self.emu, self._carte, caches, finale)

    def _combattants(self):
        """Ce que montrent les quatre blocs, lu en memoire : [(perso, vie, energie, manches, cible, camp)]."""
        e, out = self.emu, []
        camps = [e.lire(A_EQUIPES + f) for f in range(4)] if e.lire(A_REGLE_EQUIPES) else None
        for f in range(4):
            v = e.lire(A_SLOTS + f)
            if v < VIDE:
                a = A_FICHE + f * PAS_FICHE
                out.append((PERSOS[v], min(100, e.lire(a + 0xb2, 2)), e.lire(a + 0x84), e.lire(A_SCORE_J + f), None,
                            (0 if camps[f] == camps[0] else 1) if camps else f))
        return out

    def en_histoire(self):
        return self._recit is True

    def _sauver(self, tout_de_suite=False):
        """La pile de la cartouche, dans le dossier de cette version : ecrite des qu'elle ne bouge plus."""
        if not self.emu:
            return
        self._aide.sauver()
        d = self.emu.sram()
        stable, self._vue_sram = d == self._vue_sram, d
        if d and d != self._sram and (stable or tout_de_suite):
            tmp = self.sauve.with_suffix('.tmp')
            tmp.write_bytes(d)
            if self.sauve.exists():
                shutil.copyfile(self.sauve, self.sauve.with_suffix('.bak'))
            os.replace(tmp, self.sauve)
            self._sram = d

    def fermer(self):
        if self._acc:
            self._acc.fermer()
            self._acc = None
        if self.emu:
            self._sauver(True)
            self.emu.fermer()
            self.emu = self.cam = None
        self._passeur = None
        self.pcm.clear()

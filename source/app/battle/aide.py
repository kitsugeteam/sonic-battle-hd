"""Aide « ou aller » du mode histoire : une ligne en haut de la carte, qui defile comme un panneau d'information.

Le jeu range ses repliques dans une table (6 langues x 2300 messages, dans l'ordre de l'histoire). La
derniere replique lue dit donc ou l'on en est. Quand elle annonce un trajet, on affiche notre phrase ;
sinon on rappelle la replique (sans titre). La table DESTINATIONS vient des textes du jeu (numeros = rang anglais)."""
import json
import os
import struct
import time
from bisect import bisect_right
from pathlib import Path
import pygame as pg
from commun import comics as C
from dialogue import LETTRES
from commun.langue import trad

TABLE, PAR_LANGUE, ANGLAIS, LANGUES = 0xedebb8, 2300, 2300, 6

# (premiere et derniere replique du passage, phrase)
DESTINATIONS = (
    (2340, 2343, 'Va chez Tails, au nord de la ville'),
    (2368, 2368, 'Va au labo'),
    (2461, 2463, 'Va chez Knuckles, au nord, vers Holy Summit'),
    (2475, 2478, 'Va chez Knuckles'),
    (2527, 2529, "Va chercher Emerl à la plage"),
    (2550, 2552, "Va au Central Lab, à l'est, dans Central City"),
    (2599, 2600, 'Va au Central Lab avec le laissez-passer'),
    (2607, 2607, 'Va au Central Lab avec le laissez-passer'),
    (2655, 2657, "Rentre à Emerald Town par l'autoroute et Holy Summit"),
    (2691, 2697, 'Cherche Knuckles, vers Holy Summit'),
    (2817, 2820, "Va voir le docteur à l'autoroute"),
    (2883, 2884, 'Va à Emerald Beach, la plage'),
    (2937, 2939, "Va à Night Babylon, par Central City à l'est"),
    (2948, 2950, 'Va chez Rouge, à Night Babylon'),
    (2986, 2987, "Va à l'immeuble d'Emerald Town (la bijouterie)"),
    (3074, 3077, 'Va au labo de Tails'),
    (3256, 3258, 'Retourne voir Tails'),
    (3282, 3285, 'Va à la plage pour entraîner Emerl'),
    (3326, 3331, 'Poursuis Eggman à Night Babylon'),
    (3511, 3513, "Va à l'appartement, à Central City"),
    (3663, 3666, 'Retourne chez Tails'),
    (3685, 3685, 'Retourne chez Tails'),
    (3819, 3820, "Va à l'atelier chercher la clé"),
    (4044, 4044, 'Va au Club Rouge'),
    (4149, 4149, "Va au labo d'Eggman, à Night Babylon"),
)


class Aide:
    def __init__(self, rom, dossier):
        self.rom = rom
        self.debuts = []                       # (adresse du message, rang dans sa langue)
        for i in range(LANGUES * PAR_LANGUE):
            a = struct.unpack_from('<I', rom, TABLE + 4 * i)[0] - 0x8000000
            if 0 < a < len(rom):
                self.debuts.append((a, i))
        self.debuts.sort()
        self.adresses = [a for a, _ in self.debuts]
        self.fichier = Path(dossier) / 'aide.json'
        try:
            self.dernier = int(json.loads(self.fichier.read_text())['dernier'])
        except (OSError, ValueError, KeyError, TypeError):
            self.dernier = None                # aucune replique encore lue : rien a afficher
        self._ecrit, self._cle, self._bande = self.dernier, None, None
        self._vu = self._depart = 0.0

    def noter(self, curseur):
        """curseur : adresse (0x8......) ou le jeu lit le texte en cours."""
        p = curseur - 0x8000000
        k = bisect_right(self.adresses, p - 1) - 1
        if k < 0 or p - self.adresses[k] > 1200:
            return
        i = self.debuts[k][1]
        if len(self.texte(i)) > 8:             # ni messages vides ni OUI / NON
            self.dernier = i

    def sauver(self):
        if self.dernier != self._ecrit:
            tmp = self.fichier.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(dernier=self.dernier)))
            os.replace(tmp, self.fichier)
            self._ecrit = self.dernier

    def texte(self, i):
        a = struct.unpack_from('<I', self.rom, TABLE + 4 * i)[0] - 0x8000000
        s = ''
        for _ in range(300):
            v = struct.unpack_from('<H', self.rom, a)[0]
            a += 2
            if v == 0xfffe:
                break
            if v == 0xfffd:
                s += ' '
            elif v >= 0xf000:
                a += 2                         # code de couleur et son argument
            else:
                s += chr(v + 32) if v < 0x5f else LETTRES.get(v, '')
        return ' '.join(s.split())

    def phrase(self):
        """('OÙ ALLER', phrase), (None, derniere replique) ou None."""
        if self.dernier is None:               # partie reprise sans replique notee : le repere du jeu
            return trad('OÙ ALLER'), trad('Cherche le cercle blanc avec la flèche, puis appuie sur A')
        rang = self.dernier % PAR_LANGUE + ANGLAIS
        for a, b, t in DESTINATIONS:
            if a <= rang <= b:
                return trad('OÙ ALLER'), trad(t)
        t = self.texte(self.dernier)
        return (None, t) if t else None

    def dessiner(self, out, rect):
        """La ligne en haut de la zone de jeu : le titre reste, le texte coulisse lentement et revient en boucle."""
        p = self.phrase()
        if not p:
            return
        x0, y0, W, _ = rect
        k = W / 960
        if (p, W) != self._cle:
            titre, t = p
            s = pg.Surface((960, 46), pg.SRCALPHA)
            C.zone(s, (0, 0, 960, 42), ((0, 0), (1, 0), (1, .86), (.6, 1), (.3, .9), (0, 1)), 205)
            gauche = 14 + C.petit(s, titre + (' :' if titre == 'OÙ ALLER' else ':'), 14, 19, C.JAUNE) + 12 if titre else 14
            large = C._police('tahomabd.ttf', 9).size(t)[0] * 2 + 8
            ligne = pg.Surface((large, 46), pg.SRCALPHA)
            C.petit(ligne, t, 2, 19, maxi=large)
            fond = pg.transform.smoothscale(s, (W, round(46 * k)))
            ligne = pg.transform.smoothscale(ligne, (round(large * k), round(46 * k)))
            fenetre = pg.Rect(round(gauche * k), 0, W - round(gauche * k) - round(14 * k), ligne.get_height())
            self._cle, self._bande = (p, W), (fond, ligne, fenetre)
            self._depart = time.perf_counter()
        t = time.perf_counter()
        if t - self._vu > .5:                  # l'aide reapparait : on repart du debut de la phrase
            self._depart = t
        self._vu = t
        fond, ligne, fenetre = self._bande
        out.blit(fond, (x0, y0))
        boucle = max(ligne.get_width() + round(160 * k), fenetre.w)
        dx = int(max(0.0, t - self._depart - 1.2) * 55 * k) % boucle        # une pause, puis 55 points par seconde
        avant = out.get_clip()
        out.set_clip(fenetre.move(x0, y0).clip(avant))
        for x in (fenetre.x - dx, fenetre.x - dx + boucle):
            out.blit(ligne, (x0 + x, y0))
        out.set_clip(avant)

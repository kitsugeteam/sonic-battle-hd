"""Son des dialogues acceleres (B tenu) : la musique garde sa vitesse et sa hauteur, le bip du texte s'enchaine plus vite.

Le jeu tourne alors 4 fois par image montree, sans son. Un second coeur (copie du premier, core/mgba_musique.dll) reprend
son etat et ne fait qu'une image par image montree, bruitages coupes : on n'en garde que la musique. A la fin, l'etat
du moteur sonore (m4a) de ce second coeur est recopie dans le jeu : la musique continue sans saut."""
import array
import ctypes
from pathlib import Path
from emu import Emu

INFOS, TAILLE_INFOS = 0x30054a0, 0xfb0      # SoundInfo : voies et tampons de mixage
VOIES_PSG, TAILLE_PSG = 0x30064e0, 0x100
MUSIQUE = 0x3006620                         # lecteur de la musique
BRUITAGES = (0x30065e0, 0x3006660, 0x30066a0, 0x30066e0, 0x3006730, 0x30012d0)
BIP = Path(__file__).with_name('bip.pcm')   # le bip du texte, enregistre dans le jeu (65536 Hz, stereo 16 bits)
CADENCE = 3                                 # un bip toutes les 3 images montrees (le jeu : toutes les 5)


class Accelere:
    def __init__(self, emu, pcm):
        self.emu, self.pcm = emu, pcm
        self.son = bytearray()
        self.coeur = Emu(emu.rom, pcm=self.son, coeur='mgba_musique.dll')
        self.actif, self.air, self.n, self.reste, self.texte = False, None, 0, None, None
        self.dernier, self.saut = (0, 0), False
        try:
            self.bip = array.array('h', BIP.read_bytes())
        except OSError:
            self.bip = array.array('h')

    def _reprendre(self):
        self.coeur.charger_etat(self.emu.etat())
        self.air = self.emu.lire(MUSIQUE, 4)
        self.coeur.son = True

    def commencer(self):
        """A appeler avant les images accelerees : le second coeur part du meme instant que le jeu."""
        if not self.actif:
            self._reprendre()
            self.actif, self.saut, self.n = True, True, 0

    def _taire_bruitages(self):
        e = self.coeur
        for lecteur in BRUITAGES:
            n, p = e.lire(lecteur + 8), e.lire(lecteur + 0x2c, 4)
            if 0x3000000 <= p < 0x3008000 and 0 < n <= 16:
                for k in range(n):
                    t = p + k * 0x50
                    if e.lire(t + 0x13):
                        e.ecrire(t + 0x13, 0)              # volume de piste a zero
                        e.ecrire(t, e.lire(t) | 3)         # a recalculer par le moteur

    def image(self, lignes):
        """Le son d'une image montree en accelere."""
        if self.emu.lire(MUSIQUE, 4) != self.air:      # la scene a change d'air
            self._reprendre()
            self.saut = True
        self._taire_bruitages()
        self.son.clear()
        self.coeur.trame((), False)
        a = array.array('h', bytes(self.son))
        self._lisser(a)
        texte = repr(lignes)
        if texte != self.texte and lignes and self.n % CADENCE == 0:     # du texte s'ecrit : un bip
            self.reste = 0
        if texte != self.texte or self.n % CADENCE:
            self.n += 1
        self.texte = texte
        if self.reste is not None:
            bout = self.bip[self.reste:self.reste + len(a)]
            fin = CADENCE * len(a)
            for i, v in enumerate(bout):
                g = min(1.0, max(0, fin - self.reste - i) / 1024)      # pas de claquement quand le bip suivant coupe
                a[i] = max(-32768, min(32767, a[i] + int(v * g)))
            self.reste += len(a)
            if self.reste >= min(fin, len(self.bip)):
                self.reste = None
        self.pcm.extend(a.tobytes())

    def rendre(self):
        """Fin de l'acceleration : la musique du second coeur repasse dans le jeu."""
        self.actif, self.reste, self.saut = False, None, True
        e, m = self.emu, self.coeur
        if e.lire(MUSIQUE, 4) != self.air:
            return                                  # un autre air a commence dans le jeu : on le laisse
        n, pistes = e.lire(MUSIQUE + 8), e.lire(MUSIQUE + 0x2c, 4)
        zones = [(INFOS, 4), (INFOS + 5, TAILLE_INFOS - 5), (VOIES_PSG, TAILLE_PSG), (MUSIQUE, 0x40), (pistes, n * 0x50)]
        ram = m.bloc(0x3000000)
        for adresse, taille in zones:               # l'octet 4 (compteur du DMA) reste celui du jeu
            p, _ = e.blocs[0x3000000]
            ctypes_copie(p + adresse - 0x3000000, ram[adresse - 0x3000000:adresse - 0x3000000 + taille])

    def raccorder(self):
        """Apres un changement de source : efface la petite marche entre les deux flux (claquement)."""
        if self.pcm:
            a = array.array('h', bytes(self.pcm))
            if self.saut:
                self._lisser(a)
                self.pcm[:] = a.tobytes()
            else:
                self.dernier = (a[-2], a[-1])

    def _lisser(self, a):
        if not a:
            return
        if self.saut:
            d = (self.dernier[0] - a[0], self.dernier[1] - a[1])
            n = min(2048, len(a) // 2)
            for k in range(n):
                for c in (0, 1):
                    a[2 * k + c] = max(-32768, min(32767, a[2 * k + c] + int(d[c] * (1 - k / n))))
            self.saut = False
        self.dernier = (a[-2], a[-1])

    def fermer(self):
        self.coeur.fermer()


def ctypes_copie(adresse, octets):
    ctypes.memmove(adresse, octets, len(octets))

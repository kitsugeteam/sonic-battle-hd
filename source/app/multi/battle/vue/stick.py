"""Camera au stick droit (World et Collection). Le jeu ramene deja la camera derriere le heros, un huitieme de l'ecart par image ;
pendant la charge (garde tenue sans bouger), gauche et droite ajoutent 64 par image a l'angle vise. Le stick droit ajoute son propre
decalage au meme endroit : meme vitesse, meme retour automatique quand on le lache. Copie en memoire de la cartouche seulement."""
import struct

CASE = 0x03007FE0                       # octets libres, entre la pile et le pointeur du son
F, LONG = 0x176e4, 0x177ac - 0x176e4    # fonction « l'angle va vers r0 » (0x3001B08, tour complet = 0x2000)
DEBUT, FIN = bytes.fromhex('70b50004010c'), bytes.fromhex('0a8070bc01bc0047')
VITESSE = 64
# ldr r1,=CASE ; ldrh r1,[r1] ; add r0,r1 ; ldr r3,=angle ; ldrh r2,[r3] ; sub r1,r2,r0 ; lsl r1,#19 ; asr r1,#19+3 ; sub r2,r1 ; lsl r2,#19 ; lsr r2,#19 ; strh r2,[r3] ; bx lr ; nop
CODE = struct.pack('<14H2I', 0x4906, 0x8809, 0x1840, 0x4B06, 0x881A, 0x1A11, 0x04C9, 0x1589, 0x1A52, 0x04D2, 0x0CD2, 0x801A, 0x4770, 0x46C0, CASE, 0x03001B08)


def retoucher(rom):
    """rom : bytearray de la copie en memoire."""
    assert rom[F:F + 6] == DEBUT and rom[F + LONG - 8:F + LONG] == FIN, 'camera de Battle introuvable'
    rom[F:F + len(CODE)] = CODE
    return rom


def zone(v): return 0.0 if abs(v) < .25 else (abs(v) - .25) / .75 * (1 if v > 0 else -1)


class Stick:
    """x, y : stick droit de -1 a 1 (y vers le bas). Appeler avant chaque image du jeu."""
    def __init__(s): s.angle, s.k = 0.0, 0.0
    def pas(s, emu, pos, tourner=True):
        x, y = (zone(min(1, max(-1, v))) for v in (pos or (0, 0)))
        s.angle = (s.angle + x * VITESSE) % 0x2000 if x and tourner else 0.0
        try: emu.ecrire(CASE, int(s.angle), 2)
        except (KeyError, AttributeError): pass          # memoire du jeu pas encore la
        s.k += (-y - s.k) / 8                            # vers le haut : on se rapproche
    def vue(s, base): return round(base * (1 + .14 * s.k)) if abs(s.k) > .01 else base

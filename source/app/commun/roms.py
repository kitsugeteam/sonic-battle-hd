"""La cartouche du joueur : lue et verifiee, jamais modifiee ni copiee."""
import hashlib
from pathlib import Path
SHA1 = '29f19b564020bd4667c33827b39adae7ade74679'        # Sonic Battle (Europe), 16 Mo
TAILLE = 16 * 1024 * 1024
chemin = None              # donne par les options
_lue = (None, None, None)  # (chemin, date, octets)


class Refus(Exception):
    """Message en deux lignes, pour le joueur."""


def verifier(f):
    """Rend les octets de la cartouche, ou leve Refus avec une explication claire."""
    global _lue
    if not f: raise Refus('AUCUNE CARTOUCHE CHOISIE', 'CHOISIS TON FICHIER SONIC BATTLE (.GBA)')
    f = Path(f)
    try:
        q = f.stat(); cle = (str(f), q.st_mtime_ns, q.st_size)
        if _lue[:2] == (cle, True): return _lue[2]
        if not f.is_file(): raise OSError
        if f.suffix.lower() in ('.zip', '.7z', '.rar'): raise Refus('CE FICHIER EST COMPRESSÉ', 'EXTRAIS LE FICHIER .GBA, PUIS CHOISIS-LE')
        if q.st_size > 64 * 1024 * 1024: raise Refus("CE N'EST PAS UNE CARTOUCHE GAME BOY ADVANCE", f.name)
        rom = f.read_bytes()
    except OSError: raise Refus('FICHIER INTROUVABLE OU ILLISIBLE', f.name) from None
    if hashlib.sha1(rom).hexdigest() == SHA1: _lue = (cle, True, rom); return rom
    titre, code = rom[0xA0:0xAC], rom[0xAC:0xB0]
    if titre.startswith(b'SONIC BATTLE') or code[:3] == b'BSB':
        if code != b'BSBP': raise Refus("C'EST SONIC BATTLE, MAIS PAS LA BONNE RÉGION", 'IL FAUT LA VERSION EUROPÉENNE')
        raise Refus('CETTE CARTOUCHE EST MODIFIÉE OU INCOMPLÈTE', 'IL FAUT LA VERSION EUROPÉENNE, INTACTE')
    if len(rom) < 0x100 or rom[0xB2:0xB3] != b'\x96': raise Refus("CE N'EST PAS UNE CARTOUCHE GAME BOY ADVANCE", f.name)
    raise Refus("CE N'EST PAS SONIC BATTLE", f.name)


def charger(nom='Sonic Battle'): return verifier(chemin)

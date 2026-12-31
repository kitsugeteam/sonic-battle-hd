"""L'icone du jeu dans la barre des taches : Windows y montrerait sinon celle de Python. Rien d'autre ne depend de ce fichier : tout echec est ignore."""
import ctypes as c, os
from commun.dossiers import RACINE
P, U, W = c.c_void_p, c.c_uint, c.c_wchar_p
NOM, ID = 'Sonic Battle HD', 'KitsugeTeam.SonicBattleHD'


def avant():
    """Avant la fenetre : le jeu a son propre bouton, a part des autres programmes Python."""
    try: c.windll.shell32.SetCurrentProcessExplicitAppUserModelID(W(ID))
    except (OSError, AttributeError): pass


class Guid(c.Structure): _fields_ = [('a', c.c_uint32), ('b', c.c_uint16), ('c', c.c_uint16), ('d', c.c_ubyte * 8)]
class Cle(c.Structure): _fields_ = [('g', Guid), ('n', c.c_uint32)]
class Valeur(c.Structure): _fields_ = [('t', c.c_uint16), ('r', c.c_uint16 * 3), ('p', W), ('q', P)]
def _guid(t): g = Guid(); c.windll.ole32.CLSIDFromString(W(t), c.byref(g)); return g


def fenetre():
    """La fenetre du jeu, parmi celles de ce fil."""
    l = []; F = c.WINFUNCTYPE(c.c_int, P, P); u = c.WinDLL('user32'); u.GetWindowTextW.argtypes = [P, W, c.c_int]
    def f(h, _):
        t = c.create_unicode_buffer(64); u.GetWindowTextW(h, t, 64)
        if t.value == 'Sonic Battle': l.append(h)
        return 1
    u.EnumThreadWindows(c.windll.kernel32.GetCurrentThreadId(), F(f), None); return l[0] if l else None


def poser():
    try:
        h = fenetre(); f = RACINE / 'app/assets/icone.ico'
        if not h or not f.exists(): return False
        u = c.WinDLL('user32'); u.LoadImageW.restype = P; u.LoadImageW.argtypes = [P, W, U, c.c_int, c.c_int, U]; u.SendMessageW.restype = P; u.SendMessageW.argtypes = [P, U, P, P]
        for sorte, mesure in ((1, 11), (0, 49)):          # grande (barre des taches), petite (titre)
            n = u.GetSystemMetrics(mesure); i = u.LoadImageW(None, str(f), 1, n, n, 0x10)
            if i: u.SendMessageW(h, 0x80, sorte, i)
        # epingler la fenetre doit epingler « Sonic Battle.exe », pas Python
        exe = RACINE / 'Sonic Battle.exe'; m = P(); s = c.windll.shell32.SHGetPropertyStoreForWindow; s.argtypes = [P, P, P]
        if exe.exists() and s(h, c.byref(_guid('{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}')), c.byref(m)) == 0:
            v = c.cast(c.cast(m, c.POINTER(P))[0], c.POINTER(P)); mettre = c.WINFUNCTYPE(c.c_long, P, P, P)(v[6]); g = _guid('{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}')
            for n, t in ((2, f'"{exe}"'), (4, NOM), (3, f'{exe},0'), (5, ID)): mettre(m, c.byref(Cle(g, n)), c.byref(Valeur(31, (0, 0, 0), t, None)))
            c.WINFUNCTYPE(c.c_uint32, P)(v[2])(m)
        return True
    except (OSError, AttributeError, ValueError, c.ArgumentError): return False

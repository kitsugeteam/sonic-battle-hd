"""Installation : copie du jeu dans le dossier choisi, et raccourci sur le bureau. Rien n'est efface ni remplace dans les dossiers du joueur."""
import ctypes as c, json, os, shutil, subprocess
from pathlib import Path
from commun.dossiers import RACINE, SAUVEGARDE
from commun.icone import Cle, Valeur, _guid, ID, NOM
from commun.maj import GARDES
P, U, W, F = c.c_void_p, c.c_uint, c.c_wchar_p, c.WINFUNCTYPE
EXE = 'Sonic Battle.exe'


class Refus(Exception):
    """Message en deux lignes, pour le joueur."""


# ---- Windows
def _com():
    o = c.WinDLL('ole32'); o.CoInitialize(None); o.CoCreateInstance.argtypes = [P, P, U, P, P]; o.CoTaskMemFree.argtypes = [P]; return o
def _creer(classe, sorte):
    m = P(); r = _com().CoCreateInstance(c.byref(_guid(classe)), None, 1, c.byref(_guid(sorte)), c.byref(m))
    if r or not m: raise OSError(f'CoCreateInstance {r & 0xffffffff:#x}')
    return m
def _appel(m, n, types=(), *a, strict=True):
    v = c.cast(c.cast(m, c.POINTER(P))[0], c.POINTER(P)); r = F(c.c_long, P, *types)(v[n])(m, *a)
    if strict and r < 0: raise OSError(f'appel {n} : {r & 0xffffffff:#x}')
    return r


def bureau():
    """Le vrai bureau, meme deplace (OneDrive). SB_BUREAU : essais seulement."""
    if os.environ.get('SB_BUREAU'): return Path(os.environ['SB_BUREAU'])
    o = _com(); m = P(); f = c.WinDLL('shell32').SHGetKnownFolderPath; f.argtypes = [P, c.c_uint32, P, P]
    if f(c.byref(_guid('{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}')), 0, None, c.byref(m)): raise OSError('bureau introuvable')
    try: return Path(c.wstring_at(m))
    finally: o.CoTaskMemFree(m)


def raccourci(dossier):
    """« Sonic Battle HD Rematch » sur le bureau, vers ce dossier."""
    exe = Path(dossier) / EXE; f = bureau() / f'{NOM}.lnk'; m = _creer('{00021401-0000-0000-C000-000000000046}', '{000214F9-0000-0000-C000-000000000046}')
    try:
        for n, t in ((20, str(exe)), (9, str(dossier)), (7, NOM)): _appel(m, n, (W,), t)
        _appel(m, 17, (W, c.c_int), str(exe), 0)
        q = P()                                                # meme identite que la fenetre : un seul bouton dans la barre des taches
        if _appel(m, 0, (P, P), c.byref(_guid('{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}')), c.byref(q), strict=False) == 0:
            _appel(q, 6, (P, P), c.byref(Cle(_guid('{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}'), 5)), c.byref(Valeur(31, (0, 0, 0), ID, None)), strict=False); _appel(q, 7, strict=False); _appel(q, 2, strict=False)
        q = P(); _appel(m, 0, (P, P), c.byref(_guid('{0000010B-0000-0000-C000-000000000046}')), c.byref(q))
        try: _appel(q, 6, (W, c.c_int), str(f), 1)
        finally: _appel(q, 2, strict=False)
    finally: _appel(m, 2, strict=False)
    return f


def _nom_element(i):
    n = P(); _appel(i, 5, (U, P), 0x80058000, c.byref(n))
    try: return c.wstring_at(n)
    finally: _com().CoTaskMemFree(n)
def choisir_dossier(fenetre):
    """La boite « Choisir un dossier » de Windows ; rend un chemin ou ''."""
    m = _creer('{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}', '{D57C7288-D4AD-4768-BE02-9D969532D960}')
    try:
        _appel(m, 9, (U,), 0x868)                              # dossiers seulement, existants, sans changer de dossier courant
        _appel(m, 17, (W,), NOM); r = _appel(m, 3, (P,), fenetre, strict=False)
        if r & 0xffffffff == 0x800704C7: return ''             # annule
        if r < 0: raise OSError(f'choix du dossier {r & 0xffffffff:#x}')
        i = P(); _appel(m, 20, (P,), c.byref(i))
        try: return _nom_element(i)
        finally: _appel(i, 2, strict=False)
    finally: _appel(m, 2, strict=False)


# ---- le dossier
def _meme(a, b): return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
def _dans(a, b): a, b = (os.path.normcase(os.path.abspath(x)).rstrip('\\') + '\\' for x in (a, b)); return a.startswith(b)
def libre(d):
    try: return not d.exists() or d.is_dir() and not any(d.iterdir())
    except OSError: return False
def propose():
    d = Path(os.environ.get('SystemDrive', 'C:') + '\\') / 'Games'
    return next((x for n in range(1, 20) if libre(x := d / ('Sonic Battle' if n == 1 else f'Sonic Battle {n}'))), RACINE)
def vise(choix):
    """Le dossier du jeu pour l'endroit choisi : un dossier « Sonic Battle » y est cree, sauf si l'endroit porte deja ce nom et est vide."""
    d = Path(choix); s = d / 'Sonic Battle'
    if _meme(d, RACINE) or _meme(s, RACINE): return RACINE
    return d if d.name.lower().startswith('sonic battle') and libre(d) else s
def ici(d): return _meme(d, RACINE)


def verifier(d):
    d = Path(d)
    if ici(d): return
    if _dans(d, RACINE): raise Refus('CE DOSSIER EST DANS CELUI DU JEU', 'CHOISIS UN AUTRE ENDROIT')
    if not libre(d): raise Refus("CE DOSSIER N'EST PAS VIDE", 'CHOISIS UN AUTRE ENDROIT')


def copier(d, o):
    """Copie le jeu et les parties, en rendant l'avancement de 0 a 1. Tout se fait dans un dossier provisoire, renomme a la fin : jamais de jeu a moitie copie."""
    d = Path(d); verifier(d); prov = d.with_name(f'{d.name}.part{os.getpid()}'); fichiers = []
    for n in sorted(GARDES):
        r = RACINE / n; fichiers += [(f, f.relative_to(RACINE)) for f in ([r] if r.is_file() else sorted(r.rglob('*'))) if f.is_file() and '__pycache__' not in f.parts]
    if SAUVEGARDE.is_dir(): fichiers += [(f, Path('saves') / f.relative_to(SAUVEGARDE)) for f in sorted(SAUVEGARDE.rglob('*')) if f.is_file()]
    o = dict(o, installe=True, ailleurs='')
    if o['rom'] and _dans(o['rom'], RACINE) and os.path.isfile(o['rom']):      # la cartouche rangee avec le jeu le suit
        r = Path(os.path.relpath(o['rom'], RACINE)); o['rom'] = str(d / r)
        if r not in [x for _, x in fichiers]: fichiers.append((RACINE / r, r))
    total = sum(f.stat().st_size for f, _ in fichiers); fait = 0; mien = False
    try:
        d.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(d.parent).free < total + 100_000_000: raise Refus("IL N'Y A PAS ASSEZ DE PLACE", 'CHOISIS UN AUTRE ENDROIT')
        prov.mkdir(); mien = True
        for f, r in fichiers:
            v = prov / r; v.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(f, v); n = f.stat().st_size
            if v.stat().st_size != n: raise OSError(f'copie incomplete : {r}')
            fait += n; yield fait / total
        (prov / 'saves').mkdir(exist_ok=True); (prov / 'saves/options.json').write_text(json.dumps(o, ensure_ascii=False, indent=1), 'utf8')
        if d.exists(): d.rmdir()                               # vide : verifie plus haut
        prov.rename(d); mien = False
    except PermissionError as e: raise Refus("WINDOWS REFUSE D'ÉCRIRE ICI", 'CHOISIS UN AUTRE ENDROIT') from e
    finally:
        if mien: shutil.rmtree(prov, ignore_errors=True)


def lancer(d, *suite): subprocess.Popen([str(Path(d) / EXE), *suite], cwd=str(d))
def suivre(o):
    """Cet ancien dossier a ete installe ailleurs : c'est l'autre qui s'ouvre, pour ne jamais avoir deux parties differentes."""
    d = o['ailleurs']
    if not d or ici(d) or not (Path(d) / EXE).is_file(): return False
    try: lancer(d, *os.sys.argv[1:]); return True
    except OSError: return False

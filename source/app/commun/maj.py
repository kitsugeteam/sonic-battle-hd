"""Mises a jour : la derniere version publiee sur GitHub. Rien n'est telecharge sans l'accord du joueur.
Le programme telecharge et controle ; « Sonic Battle.exe » remplace les dossiers au redemarrage. Les parties (saves) ne bougent jamais."""
import hashlib, json, os, shutil, subprocess, threading, time, urllib.error, urllib.request, zipfile
from commun.dossiers import RACINE
VERSION = '1.0.9'
API = 'https://api.github.com/repos/kitsugeteam/sonic-battle-hd/releases/latest'
SOURCE = 'https://github.com/kitsugeteam/sonic-battle-hd/releases/download/'
PAQUET = 'Sonic-Battle-HD.zip'
DOSSIER = RACINE / 'update'
GARDES = {'app', 'runtime', 'README.txt', 'Sonic Battle.exe'}      # seuls noms remplaces


def nombre(v): return tuple(int(x) for x in v.strip().lstrip('v').split('.'))
def ouvrir(url, **t):
    t = {'User-Agent': 'SonicBattleHD', **t}
    try: return urllib.request.urlopen(urllib.request.Request(url, headers=t), timeout=15)
    except urllib.error.HTTPError: raise
    except OSError as e: return Curl(url, t, e)


class Curl:
    """Secours : le curl de Windows. Python ne connait que les certificats deja presents sur le PC ; Windows, lui, va chercher ceux qui manquent."""
    headers = {}
    def __init__(s, url, t, avant):
        s.avant = avant; exe = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'curl.exe')
        s.p = subprocess.Popen([exe, '-q', '-sSfL', '--proto', '=https', '--proto-redir', '=https', '--connect-timeout', '15', '--speed-limit', '100', '--speed-time', '30', *(x for k, v in t.items() for x in ('-H', f'{k}: {v}')), url], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    def read(s, n):
        b = s.p.stdout.read(n)
        if len(b) < n and s.p.wait(): raise OSError(f'{s.avant!r} ; curl {s.p.returncode}')
        return b
    def __enter__(s): return s
    def __exit__(s, *_): s.p.kill(); s.p.stdout.close(); s.p.wait()


class Maj:
    """etat : '' (rien), 'cherche', 'ajour', 'neuve', 'horsligne', 'charge', 'prete', 'ratee'."""
    def __init__(s): s.etat, s.version, s.url, s.empreinte, s.part, s.stop, s.faute, s.taille, s.quand = '', '', '', '', 0.0, False, '', 0, 0.0
    def _fil(s, f):
        def g():
            try: f()
            except Exception as e: s.faute = repr(e); s.etat = 'ratee' if s.etat == 'charge' else 'horsligne'
        threading.Thread(target=g, daemon=True).start()
    def chercher(s): s.etat = 'cherche'; s.quand = time.time(); s._fil(s._chercher)
    def rechercher(s):
        """Reseau absent au depart, sortie de veille, longue partie : on regarde de nouveau, sans rien dire."""
        if s.etat in ('ajour', 'horsligne') and time.time() - s.quand > (30 if s.etat == 'horsligne' else 600): s.chercher()
    def _chercher(s):
        with ouvrir(API, Accept='application/vnd.github+json') as r: d = json.loads(r.read(2_000_000))
        a = next(a for a in d['assets'] if a['name'] == PAQUET); s.version = d['tag_name'].lstrip('v'); s.url = a['browser_download_url']; s.empreinte = a.get('digest') or ''; s.taille = a.get('size') or 0
        s.etat = 'neuve' if nombre(s.version) > nombre(VERSION) and s.url.startswith(SOURCE) and s.empreinte.startswith('sha256:') else 'ajour'
    def charger(s): s.etat, s.part, s.stop = 'charge', 0.0, False; s._fil(s._charger)
    def _charger(s):
        shutil.rmtree(DOSSIER, ignore_errors=True); DOSSIER.mkdir(exist_ok=True); f = DOSSIER / 'paquet.zip'; h = hashlib.sha256(); n = 0
        with ouvrir(s.url) as r, f.open('wb') as o:
            total = int(r.headers.get('Content-Length') or s.taille)
            while b := r.read(1 << 18):
                if s.stop: break
                o.write(b); h.update(b); n += len(b); s.part = .9 * n / total if total else 0.0
        if s.stop: shutil.rmtree(DOSSIER, ignore_errors=True); s.etat = 'neuve'; return
        if 'sha256:' + h.hexdigest() != s.empreinte: raise ValueError('empreinte differente')
        neuf = DOSSIER / 'new'
        with zipfile.ZipFile(f) as z:
            for i in z.infolist():
                p = i.filename.split('/')
                if p[0] != 'Sonic Battle' or '..' in p or ':' in i.filename or '\\' in i.filename or len(p) > 1 and p[1] and p[1] not in GARDES: raise ValueError('contenu inattendu : ' + i.filename)
            z.extractall(neuf)
        f.unlink(); s.part = 1.0
        if {x.name for x in (neuf / 'Sonic Battle').iterdir()} != GARDES: raise ValueError('paquet incomplet')
        (DOSSIER / 'ready').write_text(s.version, 'utf8'); s.etat = 'prete'
    def relancer(s): subprocess.Popen([str(RACINE / 'Sonic Battle.exe'), '--wait', str(os.getpid())], cwd=str(RACINE))

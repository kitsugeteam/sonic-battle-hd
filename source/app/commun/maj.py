"""Mises a jour : la derniere version publiee sur GitHub. Rien n'est telecharge sans l'accord du joueur.
Le programme telecharge et controle ; « Sonic Battle.exe » remplace les dossiers au redemarrage. Les parties (saves) ne bougent jamais."""
import hashlib, json, os, shutil, subprocess, threading, urllib.request, zipfile
from commun.dossiers import RACINE
VERSION = '1.0.1'
API = 'https://api.github.com/repos/kitsugeteam/sonic-battle-hd/releases/latest'
SOURCE = 'https://github.com/kitsugeteam/sonic-battle-hd/releases/download/'
PAQUET = 'Sonic-Battle-HD.zip'
DOSSIER = RACINE / 'update'
GARDES = {'app', 'runtime', 'README.txt', 'Sonic Battle.exe'}      # seuls noms remplaces


def nombre(v): return tuple(int(x) for x in v.strip().lstrip('v').split('.'))
def ouvrir(url, **t): return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'SonicBattleHD', **t}), timeout=15)


class Maj:
    """etat : '' (rien), 'cherche', 'ajour', 'neuve', 'horsligne', 'charge', 'prete', 'ratee'."""
    def __init__(s): s.etat, s.version, s.url, s.empreinte, s.part, s.stop, s.faute = '', '', '', '', 0.0, False, ''
    def _fil(s, f):
        def g():
            try: f()
            except Exception as e: s.faute = repr(e); s.etat = 'ratee' if s.etat == 'charge' else 'horsligne'
        threading.Thread(target=g, daemon=True).start()
    def chercher(s): s.etat = 'cherche'; s._fil(s._chercher)
    def _chercher(s):
        with ouvrir(API, Accept='application/vnd.github+json') as r: d = json.loads(r.read(2_000_000))
        a = next(a for a in d['assets'] if a['name'] == PAQUET); s.version = d['tag_name'].lstrip('v'); s.url = a['browser_download_url']; s.empreinte = a.get('digest') or ''
        s.etat = 'neuve' if nombre(s.version) > nombre(VERSION) and s.url.startswith(SOURCE) and s.empreinte.startswith('sha256:') else 'ajour'
    def charger(s): s.etat, s.part, s.stop = 'charge', 0.0, False; s._fil(s._charger)
    def _charger(s):
        shutil.rmtree(DOSSIER, ignore_errors=True); DOSSIER.mkdir(exist_ok=True); f = DOSSIER / 'paquet.zip'; h = hashlib.sha256(); n = 0
        with ouvrir(s.url) as r, f.open('wb') as o:
            total = int(r.headers.get('Content-Length') or 0)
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

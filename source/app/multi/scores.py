"""Sauvegarde propre au multijoueur (sauvegarde/ de cette version)."""
import json, os
from pathlib import Path
from commun.dossiers import SAUVEGARDE
F = SAUVEGARDE / 'multijoueur.json'
def vierge(): return {'version': 1, 'reglages': {}, 'records': {}, 'victoires': {}}
def _lire(f):
    try: e = json.loads(f.read_text('utf8'))
    except (OSError, ValueError): return None
    return {k: e[k] if isinstance(e.get(k), type(v)) else v for k, v in vierge().items()} if isinstance(e, dict) else None
def charger(): return _lire(F) or _lire(F.with_suffix('.bak')) or vierge()
def ecrire(d):
    """Une ecriture ratee (disque plein, fichier tenu) ne doit jamais interrompre une partie."""
    try:
        F.parent.mkdir(exist_ok=True); t = F.with_suffix('.tmp'); t.write_text(json.dumps(d, ensure_ascii=False, indent=1), 'utf8')
        if _lire(F): os.replace(F, F.with_suffix('.bak'))
        os.replace(t, F); return True
    except OSError: return False

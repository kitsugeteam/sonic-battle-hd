"""Reglages : sauvegarde/options.json, ecrit d'un bloc."""
import json, os
from commun.dossiers import SAUVEGARDE
F = SAUVEGARDE / 'options.json'
DEFAUT = dict(rom='', hd=True, plein_ecran=True, volume=10, boutons='xbox', manette=list(range(8)), langue='en', cherche_maj=True, installe=False, ailleurs='')
CHOIX = dict(volume=range(11), boutons=('xbox', 'ps', 'switch'), langue=('fr', 'en', 'de', 'es', 'it', 'ja'))


def charger():
    o = dict(DEFAUT)
    try: lu = json.loads(F.read_text('utf8'))
    except (OSError, ValueError): return o
    for k, v in (lu.items() if isinstance(lu, dict) else ()):
        if k in o and type(v) is type(o[k]) and (k not in CHOIX or v in CHOIX[k]): o[k] = v
    return o


def ecrire(o):
    try: F.parent.mkdir(parents=True, exist_ok=True); t = F.with_suffix('.tmp'); t.write_text(json.dumps(o, ensure_ascii=False, indent=1), 'utf8'); os.replace(t, F); return True
    except OSError: return False

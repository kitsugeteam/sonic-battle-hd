"""Les dossiers de cette version. Rien n'est lu ni ecrit ailleurs (sauf la cartouche du joueur, lue seulement)."""
import os
from pathlib import Path
APP = Path(__file__).resolve().parents[1]
RACINE = APP.parent
ASSETS = APP / 'assets'
SAUVEGARDE = Path(os.environ.get('SB_SAUVEGARDE') or RACINE / 'saves')      # SB_SAUVEGARDE : essais seulement

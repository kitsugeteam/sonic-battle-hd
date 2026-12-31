"""Manette : affichage des boutons (Xbox, PlayStation, Nintendo Switch) et reaffectation.

Les noms internes ne changent pas : A = bouton du bas, B = droite, X = gauche, Y = haut (places Xbox).
L'affichage ne change que les dessins et les mots ; la reaffectation dit quel bouton physique fait quoi."""
import re
import pygame as pg

STYLES = ('xbox', 'ps', 'switch')
ACTIONS = ['A', 'B', 'X', 'Y', 'L', 'R', 'SELECT', 'START']
ORIGINE = list(range(8))
MANETTE = list(ACTIONS)          # numero du bouton physique -> nom interne ; partage par hub.py et multi/manettes.py
style = 'xbox'

_PASTILLE = {'ps': {'A': '*croix', 'B': '*rond', 'X': '*carre', 'Y': '*triangle', 'L': 'L1', 'R': 'R1', 'LB': 'L1', 'RB': 'R1', 'LT': 'L2', 'RT': 'R2', 'LT RT': 'L2 R2'},
             'switch': {'A': 'B', 'B': 'A', 'X': 'Y', 'Y': 'X', 'LB': 'L', 'RB': 'R', 'LT': 'ZL', 'RT': 'ZR', 'LT RT': 'ZL ZR', 'START': '+', 'SELECT': '-'}}
_MOTS = {'ps': {'A': 'CROIX', 'B': 'ROND', 'X': 'CARRÉ', 'Y': 'TRIANGLE', 'L': 'L1', 'R': 'R1', 'LT': 'L2', 'RT': 'R2'},
         'switch': {'A': 'B', 'B': 'A', 'X': 'Y', 'Y': 'X', 'LT': 'ZL', 'RT': 'ZR'}}
# les seules facons de nommer un bouton dans les textes du jeu
_CITE = re.compile(r"(?<![\w'’])[ABXY](?= ?:)"
                   r"|(?<=\()[ABXY](?=\))"
                   r"|(?:(?<=\bSUR )|(?<=\bPUIS )|(?<=\bPRESS ))[AB](?![\w'’])"
                   r"|(?<![\w'’])[ABXY](?= POUR\b| TO (?:START|PLAY|KEEP)\b)"
                   r"|(?<![\w'’])B(?= SUR (?:L['’]|UNE\b)| ON (?:THE|ANOTHER)\b|, L\b)"
                   # boutique, aide et Chaos Rush (passe de coherence du 30/12)
                   r"|(?<![\w'’])(?:RT|[LR])(?= ?:)"
                   r"|(?<![\w'’])[ABXY](?= en l['’]air\b| in the air\b| près d| near a\b)"
                   r"|(?:(?<=\bgarde )|(?<=\bTiens )|(?<=\bHold )|(?<=\bhold )|(?<=\bappuie sur )|(?<=\brappuie sur )|(?<=\bthen press ))[AB](?![\w'’])"
                   r"|(?<=\+ )(?:[ABXY]|R)(?![\w'’])"
                   r"|(?<![\w'’])R(?= pendant\b| après\b| after\b| CHANGES?\b| DANS LE TUNNEL\b| IN THE TUNNEL\b)"
                   r"|(?:(?<=\bTENIR )|(?<=\bHOLD )|(?<=\bTIENS ))R(?![\w'’])"
                   r"|(?<=\bpress )A(?= again\b)"
                   r"|(?<![\w'’])Y(?= EN VOL\b| IN FLIGHT\b| LANCE SON\b| USES ITS\b)"
                   r"|(?:(?<=\bAVEC )|(?<=\bWITH ))X(?= SUR\b| ON\b)"
                   r"|(?:(?<=\bRELAIS : )|(?<=\bSWAP: ))X(?![\w'’])")


def forme(a):
    """La liste enregistree est-elle utilisable : huit boutons differents."""
    return isinstance(a, list) and len(a) == 8 and len(set(a)) == 8 and all(isinstance(v, int) and 0 <= v < 64 for v in a)


def appliquer(options):
    global style
    s = options.get('boutons', 'xbox'); style = s if s in STYLES else 'xbox'
    a = options.get('manette', ORIGINE)
    if not forme(a): a = ORIGINE
    t = [''] * (max(a) + 1)
    for nom, i in zip(ACTIONS, a): t[i] = nom
    MANETTE[:] = t


def echanger(a, action, physique):
    """Donne le bouton physique a l'action ; l'action qui le tenait recupere l'ancien. Jamais deux sur un bouton."""
    a = list(a if forme(a) else ORIGINE); k = ACTIONS.index(action)
    if physique in a: j = a.index(physique); a[j] = a[k]
    a[k] = physique
    return a


def etiquette(b):
    return _PASTILLE.get(style, {}).get(b, b)


def symbole(nom, coul, n):
    """croix, rond, carre, triangle traces net dans un carre de n pixels."""
    s = pg.Surface((n, n), pg.SRCALPHA); e = max(2, n // 6); m = n - 1
    if nom == '*croix': pg.draw.line(s, coul, (1, 1), (m - 1, m - 1), e); pg.draw.line(s, coul, (m - 1, 1), (1, m - 1), e)
    elif nom == '*rond': pg.draw.circle(s, coul, (n / 2, n / 2), n / 2, e)
    elif nom == '*carre': pg.draw.rect(s, coul, (1, 1, n - 2, n - 2), e)
    else: pg.draw.polygon(s, coul, [(n // 2, 0), (m, m - 1), (0, m - 1)], e)
    return s


def dire(t):
    """Les textes qui citent un bouton, dans les mots de la manette choisie."""
    if style == 'xbox' or not t: return t
    mots = _MOTS[style]
    from commun import langue
    if style == 'ps' and langue.langue != 'fr': mots = dict(mots, A='CROSS', B='CIRCLE', X='SQUARE')
    if style == 'ps':                      # « CROIX » ne doit plus vouloir dire la croix directionnelle
        t = re.sub(r'\bCROIX(?= ?[:,])', 'FLÈCHES', t)
        t = re.sub(r'\bL O([UR]) R\b', r'L1 O\1 R1', t)
    return _CITE.sub(lambda m: mots.get(m[0], m[0]), t)

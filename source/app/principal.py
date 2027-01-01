"""Sonic Battle, version autonome : accueil, menu, options, jeu d'origine en HD et multijoueur local.

    pythonw principal.py             le jeu (F11 : plein ecran ou fenetre)
    pythonw principal.py --fenetre   en fenetre
"""
import array, math, os, sys, time, traceback, types, wave
from pathlib import Path
ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import pygame as pg
from commun import boutons, comics as C, installe, langue, options, roms
from commun.maj import VERSION, Maj
from commun.arcade import Arcade
from commun.boutons import MANETTE
from commun.comics import BLANC, JAUNE, H, L
from commun.dossiers import ASSETS, SAUVEGARDE
from commun.ecran import Screen, Sound

CLAVIER = {pg.K_UP: 'UP', pg.K_DOWN: 'DOWN', pg.K_LEFT: 'LEFT', pg.K_RIGHT: 'RIGHT', pg.K_z: 'A', pg.K_w: 'A', pg.K_x: 'B', pg.K_a: 'L', pg.K_q: 'L', pg.K_s: 'R',
           pg.K_RETURN: 'START', pg.K_BACKSPACE: 'SELECT', pg.K_c: 'X', pg.K_v: 'Y', pg.K_ESCAPE: 'PAUSE'}
DIRS = ('LEFT', 'RIGHT', 'UP', 'DOWN')
LANGUES = {'fr': 'FRANÇAIS', 'en': 'ENGLISH', 'de': 'DEUTSCH', 'es': 'ESPAÑOL', 'it': 'ITALIANO', 'ja': 'JAPANESE'}      # celles de la cartouche ; nos menus : francais, sinon anglais
OK = {'A', 'START'}; NON = {'B', 'PAUSE'}
_im = {}


def noter(texte):
    try: SAUVEGARDE.mkdir(parents=True, exist_ok=True); (SAUVEGARDE / 'errors.txt').open('a', encoding='utf8').write(time.strftime('%F %T ') + texte + '\n')
    except OSError: pass


def image(nom):
    if nom not in _im:
        try: q = pg.image.load(str(ASSETS / nom))
        except (pg.error, OSError): return None
        z = pg.Surface(q.get_size(), pg.SRCALPHA, 32); z.blit(q, (0, 0)); _im[nom] = z
    return _im[nom]


def suite(debut):
    out = []
    while (q := image(f'{debut}_{len(out):02}.png')) is not None: out.append(q)
    return out


def attendre(t):
    a = t - time.perf_counter()
    if a > .002: time.sleep(a - .0015)
    while time.perf_counter() < t: pass


def choisir_fichier(fenetre):
    """La boite « Ouvrir » de Windows ; rend un chemin ou ''."""
    import ctypes as c
    from ctypes import wintypes as w
    class Ofn(c.Structure):
        _fields_ = [('taille', w.DWORD), ('hwnd', w.HWND), ('inst', w.HINSTANCE), ('filtre', w.LPCWSTR), ('f2', w.LPWSTR), ('n2', w.DWORD), ('idx', w.DWORD), ('fichier', w.LPWSTR), ('n', w.DWORD), ('titre', w.LPWSTR), ('nt', w.DWORD),
                    ('dossier', w.LPCWSTR), ('nom', w.LPCWSTR), ('flags', w.DWORD), ('o1', w.WORD), ('o2', w.WORD), ('ext', w.LPCWSTR), ('data', w.LPARAM), ('hook', c.c_void_p), ('modele', w.LPCWSTR), ('r1', c.c_void_p), ('r2', w.DWORD), ('fx', w.DWORD)]
    t = c.create_unicode_buffer(4096); o = Ofn(taille=c.sizeof(Ofn), hwnd=fenetre, filtre='Sonic Battle (*.gba)\0*.gba\0*.*\0*.*\0', fichier=c.cast(t, w.LPWSTR), n=4096, nom='Sonic Battle', flags=0x81808)      # explorateur, fichier existant, sans changer de dossier courant
    f = c.WinDLL('comdlg32').GetOpenFileNameW; f.argtypes = [c.POINTER(Ofn)]; f.restype = w.BOOL
    return t.value if f(c.byref(o)) else ''


class Principal(Arcade):
    outils = types.SimpleNamespace(image=image, suite=suite)
    _dessins = {}
    def __init__(s, essai=False, ecran=None):
        s.essai = essai; s.o = options.charger(); s.appliquer()
        pg.display.init(); pg.font.init()
        if not essai: pg.joystick.init()                       # un essai ne touche jamais aux manettes
        s.scr = ecran or Screen(full=s.o['plein_ecran'] and '--fenetre' not in sys.argv); pg.mouse.set_visible(False)
        s.pads, s.tenu, s.neuf, s.rep, s.bruts, s.depose = {}, set(), set(), {}, [], None; s.stick = (0.0, 0.0); s.vus_droit = set()
        s.d = pg.Surface((L, H), 0, 32); s.vue = None; s.t, s.n, s.fin = 0.0, 0, False; s.noir, s.noir_but, s.noir_pas = 1.0, 0.0, 1 / 20
        s.muet = essai or not s.ouvrir_son(); s.son = Sound(); s.sons = {}; s.musique = s.voulue = None; s.ou_musique = {}; s.depart_musique = 0.0; s.cadence = 60.0
        if not s.muet:
            try: s.sons = {k: pg.mixer.Sound(str(ASSETS / f'son/{k}_sa1.wav')) for k in ('move', 'ok', 'non', 'retour')}
            except (pg.error, OSError): noter(traceback.format_exc())
        for i in range(0 if essai else pg.joystick.get_count()): q = pg.joystick.Joystick(i); s.pads[q.get_instance_id()] = q
        s.k = 0; s.message = ('', '', 0); s.ecran = s.accueil if s.o['installe'] else s.installation; s.maj = Maj(); s.maj_dite = False; s.maj_notee = ''; s.maj_auto = not essai
        if s.o['cherche_maj'] and not essai: s.maj.chercher()

    # ---- reglages, son
    def appliquer(s): langue.langue = 'fr' if s.o['langue'] == 'fr' else 'en'; boutons.appliquer(s.o); roms.chemin = s.o['rom'] or None
    def garder(s): s.appliquer(); options.ecrire(s.o)
    @staticmethod
    def ouvrir_son():
        for v in (None, 'directsound'):                        # si Windows refuse la voie normale
            if v: os.environ['SDL_AUDIODRIVER'] = v
            try:
                pg.mixer.init(48000, -16, 2, 1024, None, 0)
                if pg.mixer.get_init(): return True
            except pg.error: pass
            pg.mixer.quit()
        os.environ.pop('SDL_AUDIODRIVER', None); return False
    volume = property(lambda s: s.o['volume'] / 10)
    VOL_MUS = property(lambda s: .6 * s.volume)
    def joue(s, n):
        q = s.sons.get(n)
        if q: q.set_volume(.55 * s.volume); q.play()
    def fond_musical(s, nom): s.voulue = 'arcade_battle' if nom == 'titre' else nom; s.suivre_musique()
    def suivre_musique(s):
        if s.muet or s.voulue == s.musique: return
        try:
            if s.musique: s.ou_musique[s.musique] = s.depart_musique + max(0, pg.mixer.music.get_pos()) / 1000; pg.mixer.music.fadeout(250); s.musique = None; return      # la suite demarre quand le fondu est fini
            if pg.mixer.music.get_busy(): return
            f = str(ASSETS / f'son/{s.voulue}.wav'); ou = s.ou_musique.get(s.voulue, 0.0) if s.voulue != 'scores' else 0.0
            if ou:
                with wave.open(f) as w: ou %= w.getnframes() / w.getframerate()
            pg.mixer.music.load(f); pg.mixer.music.set_volume(s.VOL_MUS); pg.mixer.music.play(-1, start=ou, fade_ms=250); s.depart_musique = ou; s.musique = s.voulue
        except pg.error: s.musique = s.voulue
    def pousse(s, j):
        """Le son d'une image de jeu, au volume choisi."""
        if s.muet or not s.o['volume']: j.pcm.clear(); return
        if s.o['volume'] < 10: v = s.volume; a = array.array('h', bytes(j.pcm)); j.pcm[:] = array.array('h', [int(x * v) for x in a]).tobytes()
        s.son.feed(j.pcm, j.hz * s.cadence / j.fps)
    def dire(s, t, u=''): s.message = (t, u, s.t + 5)
    @staticmethod
    def persos_caches(): return ()                             # tout le monde est jouable a plusieurs
    def dessin(s, nom, f, *a):
        if nom not in s._dessins: s._dessins[nom] = f(*a)
        return s._dessins[nom]

    # ---- entrees
    def entrees(s):
        s.bruts = []
        for e in pg.event.get():
            if e.type in (pg.QUIT, pg.WINDOWCLOSE): s.fin = True
            elif s.essai: continue
            elif e.type == pg.JOYDEVICEADDED: q = pg.joystick.Joystick(e.device_index); s.pads[q.get_instance_id()] = q
            elif e.type == pg.JOYDEVICEREMOVED: s.pads.pop(e.instance_id, None)
            elif e.type == pg.JOYBUTTONDOWN: s.bruts.append(e.button)
            elif e.type == pg.DROPFILE: s.depose = e.file
            elif e.type == pg.KEYDOWN and e.key == pg.K_F11: s.basculer()
        if s.essai: t = set(s.simule)
        else:
            kb = pg.key.get_pressed(); t = {b for k, b in CLAVIER.items() if kb[k]}; droit = 0.0, 0.0
            for i, p in list(s.pads.items()):
                try:
                    from multi.manettes import d_une
                    t |= d_une(p)
                    if p.get_numaxes() >= 4:                   # stick droit ; une gachette au repos (-1) n'est jamais prise pour lui
                        d = p.get_axis(2), p.get_axis(3)
                        if max(map(abs, d)) < .2: s.vus_droit.add(i)
                        elif i in s.vus_droit: droit = d
                except pg.error: pass
            s.stick = droit
        s.neuf = t - s.tenu; s.tenu = t
        for q in DIRS:                                         # repetition douce dans les menus
            if q in s.neuf: s.rep[q] = s.t + .38
            elif q in t and s.t > s.rep.get(q, 9e9): s.neuf.add(q); s.rep[q] = s.t + .13
    simule = ()
    def basculer(s): s.scr.toggle(); s.o['plein_ecran'] = s.scr.full; options.ecrire(s.o); pg.mouse.set_visible(False)

    # ---- fondus
    def allumer(s, images=16): s.noir = 1.0; s.noir_but = 0.0; s.noir_pas = 1 / images
    def eteindre(s, im=None, images=13):
        s.noir_but = 1.0; s.noir_pas = 1 / images
        while s.noir < 1 and not s.fin: yield s.d if im is None else im
    def flou(s):
        q = s.vue or s.d; f = pg.Surface((L, H), 0, 32); pg.transform.smoothscale(pg.transform.smoothscale(q, (L // 10, H // 10)), (L, H), f); f.fill((125, 125, 125), special_flags=pg.BLEND_MULT); return f
    def attente(s, t, p=0.0, g='', perso=''):
        """Chargement du combat : le mur du jeu et le nom de l'arene."""
        d = s.d; s.mur(d, C.ROUGE); C.zone(d, (150, 190, 660, 150), force=150); C.titre(d, t, L // 2, 262, 20, JAUNE, 'c', maxi=600); return d
    def pause(s, j, titre='PAUSE', choix=('REPRENDRE', 'RECOMMENCER', 'RETOUR AU MENU'), comics=True):
        f = s.flou(); k = 0; t0 = s.t; yield f
        while not s.fin:
            a = 1 - (1 - min(1, (s.t - t0) / .25)) ** 3; s.pause_comics(s.d, f, titre, choix, k, a); yield s.d
            v = ('DOWN' in s.neuf) - ('UP' in s.neuf)
            if v: k = (k + v) % len(choix); s.joue('move')
            if s.neuf & {'B', 'START', 'PAUSE', 'SELECT'}: k = 0
            elif 'A' not in s.neuf: continue
            s.joue('ok')
            while s.tenu & {'A', 'B', 'START', 'PAUSE', 'SELECT'} and not s.fin: yield s.d
            return 'carte' if choix[k].startswith('RETOUR') else 'recommencer' if choix[k] == 'RECOMMENCER' else 'reprendre'

    # ---- accueil
    def grand(s, d, p, cx, bas, gauche=False, k=3):
        """Un combattant de l'ecran de choix du jeu, en grands pixels."""
        q = image(f'battle/grand_{p}.png'); q = s.dessin(('grand', p, k, gauche), lambda: pg.transform.flip(pg.transform.scale_by(q, k), gauche, False)); d.blit(q, (int(cx - q.get_width() // 2), bas - q.get_height()))
    SUITE = (0x8036889, 0x8039fd1, 0x8036561)                  # apres l'ecran titre : choix du mode, ou nom du joueur (partie neuve)
    def accueil(s):
        """Le vrai demarrage de la cartouche, jusqu'a START sur son ecran titre."""
        try: roms.charger()
        except roms.Refus: s.ecran = s.cartouche; s.sans_fondu = True; yield s.d; return
        from battle.jeu import Jeu
        s.fond_musical(None); noir = pg.Surface((L, H), 0, 32); j = Jeu(SAUVEGARDE / 'battle', s.o['langue'], s.o['hd'])
        try:
            for _ in j.ouvrir(): yield noir
            s.allumer(10); lache = False
            while not s.fin:
                if 'PAUSE' in s.neuf: s.ecran = s.quitter; return
                lache = lache or not s.tenu & OK; b = {'START'} if lache and s.tenu & OK else set()
                im = j.trame(b, s.taille())
                if j._ecran in s.SUITE: s.ecran = s.menu; return      # on garde la derniere image du titre pour le fondu
                s.vue = im.copy(); s.pousse(j); yield s.vue
        finally: j.fermer(); s.son.close(); s.son.hz = 0; s.vue = None
    def passer_titre(s, j):
        """Le titre a deja ete vu : la cartouche avance sans image ni son jusqu'a son choix du mode."""
        son, j.emu.son = j.emu.son, False
        for n in range(4000):
            j.emu.trame(('START',) if n % 40 < 4 else (), False); j._reperer()
            if j._ecran in s.SUITE: break
            if n % 60 == 59: yield
        j.emu.son = son; j.pcm.clear()
    def quitter(s): s.fin = True; yield s.d

    # ---- menu
    MENU = (("JEU D'ORIGINE", C.ROUGE), ('MULTIJOUEUR LOCAL', C.BLEU), ('OPTIONS', C.VIOLET), ('QUITTER', C.GRIS))
    def ligne(s, d, x, y, w, t, sel, h=57, n=14, c=C.BLEU, valeur=None):
        x += 15 * sel; C.bulle(d, (x, y, w, h), C.JAUNE if sel else c)
        if valeur is None: C.titre(d, t, x + w // 2, y + h // 2 - 2, n, BLANC, 'c', maxi=w - 60)
        else: C.petit(d, t, x + 42, y + h // 2 - 2, BLANC, n=10, maxi=w // 2 - 40); C.titre(d, valeur, x + w * 3 // 4 - 12, y + h // 2 - 3, 11, BLANC, 'c', maxi=w // 2 - 70)
        if sel: C.eclair(d, x - 6, y + h // 2, False)
    def menu(s):
        s.fond_musical('arcade_battle'); t0 = s.t
        while not s.fin:
            d = s.d; k = s.k; a = 1 - (1 - min(1, (s.t - t0) / .3)) ** 3; s.mur(d, s.MENU[k][1])
            for i, (t, _) in enumerate(s.MENU): s.ligne(d, L // 2 - 225 - 15 * (i == k) - (1 - a) * (720 + 140 * i), 111 + i * 84, 450, t, i == k, 66)
            s.avis(d); yield d
            if s.maj_auto and s.o['cherche_maj']: s.maj.rechercher()
            if s.maj.etat == 'horsligne' and s.maj.faute != s.maj_notee: s.maj_notee = s.maj.faute; noter('mise a jour : ' + s.maj.faute)
            if s.maj.etat == 'neuve' and not s.maj_dite and s.t - t0 > .5 and not s.tenu: yield from s.mettre_a_jour(); continue
            v = ('DOWN' in s.neuf) - ('UP' in s.neuf)
            if v: s.k = (k + v) % 4; s.joue('move')
            elif s.neuf & NON: s.joue('retour'); s.ecran = s.accueil; return
            elif s.neuf & OK:
                s.joue('ok'); s.ecran = (s.origine, s.multijoueur, s.options, s.quitter)[k]
                if k < 2:
                    try: roms.charger()
                    except roms.Refus: s.ecran = s.cartouche
                return
    def avis(s, d):
        t, u, fin = s.message
        if t and s.t < fin: C.zone(d, (120, 200, 720, 130), force=200); C.titre(d, t, L // 2, 246, 13, JAUNE, 'c', maxi=660); C.petit(d, u, L // 2, 292, BLANC, 'c', maxi=660)

    # ---- mises a jour
    def question(s, titre, choix, sous=''):
        """Rend le numero du choix ; B : le dernier."""
        f = s.flou(); k = 0; t0 = s.t; yield f
        while not s.fin:
            a = 1 - (1 - min(1, (s.t - t0) / .25)) ** 3; s.pause_comics(s.d, f, titre, choix, k, a); C.petit(s.d, sous, L // 2, 470, BLANC, 'c', maxi=860); yield s.d
            if s.t - t0 < .5: continue                         # arrive pendant qu'on joue des boutons : pas de reponse par erreur
            v = ('DOWN' in s.neuf) - ('UP' in s.neuf)
            if v: k = (k + v) % len(choix); s.joue('move')
            if s.neuf & NON: k = len(choix) - 1
            elif not s.neuf & OK: continue
            s.joue('ok'); return k
        return len(choix) - 1
    def mettre_a_jour(s):
        """Question, telechargement, puis le lanceur prend la suite."""
        s.maj_dite = True
        if (yield from s.question('MISE À JOUR DISPONIBLE', ('METTRE À JOUR', 'PLUS TARD'), f'VERSION {s.maj.version}')): return
        s.maj.charger()
        while s.maj.etat == 'charge' and not s.fin:
            d = s.d; s.mur(d, C.VIOLET); C.titre(d, 'TÉLÉCHARGEMENT', L // 2, 230, 16, BLANC, 'c'); pg.draw.rect(d, (30, 30, 34), (228, 280, 504, 34)); pg.draw.rect(d, JAUNE, (232, 284, int(496 * s.maj.part), 26)); C.bas(d, ('B', 'ANNULER')); yield d
            if s.neuf & NON: s.maj.stop = True
        if s.maj.etat == 'prete' and not s.fin:
            try: s.garder(); s.maj.relancer(); s.fin = True
            except OSError as e: s.maj.faute = repr(e); s.maj.etat = 'ratee'
        if s.maj.etat == 'ratee': noter('mise a jour : ' + s.maj.faute); s.dire('LA MISE À JOUR A ÉCHOUÉ', "RIEN N'A CHANGÉ. RÉESSAIE PLUS TARD.")
    def verifier_maj(s):
        """Depuis les options : cherche maintenant et repond toujours."""
        s.maj.chercher()
        while s.maj.etat == 'cherche' and not s.fin:
            s.mur(s.d, C.VIOLET); C.titre(s.d, 'RECHERCHE...', L // 2, H // 2, 16, BLANC, 'c'); yield s.d
        if s.maj.etat == 'neuve': yield from s.mettre_a_jour()
        elif s.maj.etat == 'ajour': s.dire('LE JEU EST À JOUR', f'VERSION {VERSION}')
        else: noter('mise a jour : ' + s.maj.faute); s.dire('GITHUB NE RÉPOND PAS', 'VÉRIFIE TA CONNEXION INTERNET')

    # ---- installation : le dossier et le raccourci, a la premiere ouverture puis depuis les options
    def installation(s, retour=None):
        s.fond_musical('arcade_battle'); k = 2; bur = True; faute = None; o = s.o; d2 = installe.RACINE if retour else installe.propose()
        def fini(): o['installe'] = True; s.garder(); s.ecran = retour or s.accueil
        while not s.fin:
            d = s.d; ici = installe.ici(d2); s.mur(d, C.ROUGE if faute else C.VIOLET); s.grand(d, 'tails', 800, H - 30); C.zone(d, (24, 78, 660, 176), force=160)
            C.titre(d, faute[0] if faute else 'DOSSIER DU JEU', 60, 112, 14, JAUNE, maxi=590); C.petit(d, str(d2), 60, 154, BLANC, maxi=590)
            for i, t in enumerate((faute[1],) if faute else ('LE JEU RESTE DANS CE DOSSIER.',) if ici else ('TES PARTIES ET TES RÉGLAGES SUIVENT LE JEU.', "ENSUITE, TU POURRAS EFFACER L'ANCIEN DOSSIER.")): C.petit(d, t, 60, 192 + 30 * i, BLANC, n=10, maxi=590)
            s.ligne(d, 60, 276, 560, 'CHANGER DE DOSSIER', k == 0, 57); s.ligne(d, 60, 346, 560, 'RACCOURCI SUR LE BUREAU', k == 1, 57, valeur='OUI' if bur else 'NON'); s.ligne(d, 60, 416, 560, 'VALIDER' if ici else 'INSTALLER', k == 2, 57)
            C.entete(d, 'INSTALLATION', 'SONIC BATTLE HD REMATCH'); C.bas(d, ('A', 'CHOISIR'), ('B', 'RETOUR' if retour else 'PAS MAINTENANT')); yield d
            v = ('DOWN' in s.neuf) - ('UP' in s.neuf)
            if v: k = (k + v) % 3; s.joue('move')
            elif s.neuf & NON: s.joue('retour'); fini(); return
            elif k == 1 and s.neuf & (OK | {'LEFT', 'RIGHT'}): bur = not bur; s.joue('move')
            elif not s.neuf & OK: continue
            elif k == 0:
                s.joue('ok'); f = s.demander(installe.choisir_dossier); s.tenu = {'A', 'START', 'B', 'PAUSE'}; faute = None
                if f:
                    d2 = installe.vise(f)
                    try: installe.verifier(d2)
                    except installe.Refus as e: faute = e.args; s.joue('non')
            else:
                s.joue('ok'); faute = yield from s.installer(d2, bur)
                if faute: s.joue('non'); continue
                if not s.fin: fini()
                return
    def installer(s, d2, bur):
        """Rend None si tout va bien, sinon deux lignes d'explication."""
        def lien():
            try: installe.raccourci(d2); return True
            except (OSError, ValueError): noter(traceback.format_exc()); return False
        if installe.ici(d2):
            if bur and not lien(): return "LE RACCOURCI N'A PAS PU ÊTRE CRÉÉ", ''
            if bur: s.dire('RACCOURCI CRÉÉ SUR LE BUREAU')
            return None
        try:
            n = 0
            for part in installe.copier(d2, s.o):
                n += 1
                if n % 8 == 0:
                    d = s.d; s.mur(d, C.VIOLET); C.titre(d, 'INSTALLATION EN COURS', L // 2, 230, 16, BLANC, 'c'); pg.draw.rect(d, (30, 30, 34), (228, 280, 504, 34)); pg.draw.rect(d, JAUNE, (232, 284, int(496 * part), 26)); yield d
                    if s.fin: return None                      # fenetre fermee : la copie provisoire s'efface
            if bur: lien()
            installe.lancer(d2, '--wait', str(os.getpid())); s.o['ailleurs'] = str(d2); s.garder(); s.fin = True
        except installe.Refus as e: noter(traceback.format_exc()); return e.args
        except OSError: noter(traceback.format_exc()); return "L'INSTALLATION A ÉCHOUÉ", "RIEN N'A CHANGÉ. LE JEU RESTE ICI."

    # ---- la cartouche du joueur
    def cartouche(s, retour=None):
        """Demande le fichier, le verifie, dit clairement ce qui ne va pas."""
        s.fond_musical('arcade_battle'); s.depose = None; bon = None
        def juger():
            try: roms.charger(); return None
            except roms.Refus as e: return e.args
        faute = juger(); neuf = not s.o['rom']
        while not s.fin:
            d = s.d; s.mur(d, C.VERT if not faute else C.BLEU if neuf else C.ROUGE); s.grand(d, 'tails', 800, H - 30)
            C.zone(d, (24, 84, 660, 246), force=160); C.titre(d, faute[0] if faute else 'TROUVÉE', 60, 132, 14, JAUNE, maxi=590); C.petit(d, faute[1] if faute else Path(s.o['rom']).name, 60, 178, BLANC, maxi=590)
            C.petit(d, 'IL FAUT TA COPIE DE SONIC BATTLE, VERSION EUROPÉENNE.', 60, 240, BLANC, n=10, maxi=590); C.petit(d, 'ELLE EST SEULEMENT LUE : NI COPIÉE, NI MODIFIÉE.', 60, 276, BLANC, n=10, maxi=590)
            s.ligne(d, 60, 366, 480, 'CHOISIR LE FICHIER', True, 63); C.entete(d, 'TA CARTOUCHE', 'SONIC BATTLE HD REMATCH'); C.bas(d, ('A', 'CHOISIR'), ('B', 'RETOUR')); yield d
            f = None
            if s.depose: f, s.depose = s.depose, None
            elif s.neuf & NON: s.joue('retour'); s.ecran = retour or s.menu; return
            elif s.neuf & OK: s.joue('ok'); f = s.demander(); s.tenu = {'A', 'START', 'B', 'PAUSE'}
            if f:
                avant = s.o['rom']; roms.chemin = f; faute = juger(); neuf = False
                if faute: s.joue('non'); roms.chemin = avant or None
                else:
                    s.o['rom'] = str(Path(f)); s.garder(); s.joue('ok'); t = s.t
                    while s.t - t < .1 and not s.fin: yield d
                    s.ecran = retour or s.accueil; return
    def demander(s, boite=None):
        plein = s.scr.full
        if plein: s.scr.toggle()                               # la boite de Windows passerait derriere le plein ecran
        pg.mouse.set_visible(True)
        try: return (boite or choisir_fichier)(__import__('ctypes').windll.user32.GetForegroundWindow())
        except OSError: noter(traceback.format_exc()); return ''
        finally:
            if plein: s.scr.toggle()
            pg.mouse.set_visible(False); pg.event.clear()

    # ---- options
    def options(s):
        s.fond_musical('arcade_battle'); k = 0; o = s.o; ln = list(LANGUES); st = {'xbox': 'XBOX', 'ps': 'PLAYSTATION', 'switch': 'SWITCH'}
        while not s.fin:
            try: roms.charger(); cart = 'TROUVÉE'
            except roms.Refus: cart = 'À CHOISIR'
            R = (('GRAPHISMES HD', 'OUI' if o['hd'] else 'NON'), ('PLEIN ÉCRAN', 'OUI' if s.scr.full else 'NON'), ('VOLUME', str(o['volume'])), ('LANGUE', LANGUES[o['langue']]), ('DESSIN DES BOUTONS', st[o['boutons']]), ('CHANGER LES BOUTONS', 'OUVRIR'), ('CARTOUCHE', cart), ('CHERCHER LES MISES À JOUR', 'OUI' if o['cherche_maj'] else 'NON'), ('VÉRIFIER MAINTENANT', f'VERSION {VERSION}'), ('INSTALLER, RACCOURCI', 'OUVRIR'))
            d = s.d; s.mur(d, C.VIOLET); s.grand(d, 'emerl', 800, H - 30, True)
            for i, (t, v) in enumerate(R):
                s.ligne(d, 36, 66 + i * 42, 585, t, i == k, 39, valeur=v)
                if i == k and (i < 5 or i == 7): C.eclair(d, 372, 85 + i * 42, True); C.eclair(d, 606, 85 + i * 42, False)
            C.entete(d, 'OPTIONS', 'SONIC BATTLE HD REMATCH'); C.bas(d, ('A', 'CHANGER'), ('B', 'RETOUR')); s.avis(d); yield d
            v = ('DOWN' in s.neuf) - ('UP' in s.neuf); w = ('RIGHT' in s.neuf) - ('LEFT' in s.neuf) or bool(s.neuf & OK)
            if v: k = (k + v) % len(R); s.joue('move')
            elif s.neuf & NON: s.joue('retour'); s.garder(); s.ecran = s.menu; return
            elif w and k == 5: 
                if s.neuf & OK: s.joue('ok'); s.ecran = s.touches; return
            elif w and k == 6:
                if s.neuf & OK: s.joue('ok'); s.ecran = lambda: s.cartouche(s.options); return
            elif w and k == 8:
                if s.neuf & OK: s.joue('ok'); yield from s.verifier_maj()
            elif w and k == 9:
                if s.neuf & OK: s.joue('ok'); s.ecran = lambda: s.installation(s.options); return
            elif w:
                if k == 7: o['cherche_maj'] = not o['cherche_maj']
                if k == 0: o['hd'] = not o['hd']
                elif k == 1: s.basculer()
                elif k == 2: o['volume'] = (o['volume'] + w) % 11 if s.neuf & OK else max(0, min(10, o['volume'] + w))
                elif k == 3: o['langue'] = ln[(ln.index(o['langue']) + w) % len(ln)]
                elif k == 4: q = list(st); o['boutons'] = q[(q.index(o['boutons']) + w) % 3]
                s.garder(); s.joue('move')
                if k == 2 and not s.muet: pg.mixer.music.set_volume(s.VOL_MUS)
    ACTIONS = (('A', 'SAUTER, VALIDER'), ('B', 'ATTAQUER, RETOUR'), ('X', 'ATTAQUER AUSSI'), ('Y', 'SAUTER AUSSI'), ('L', 'SE SOIGNER, GARDE'), ('R', 'POUVOIR SPÉCIAL'), ('SELECT', 'PAUSE DE CETTE VERSION'), ('START', 'PAUSE DU JEU'))
    def touches(s):
        k = 0; prend = None; o = s.o
        while not s.fin:
            d = s.d; s.mur(d, C.VIOLET); sans = not s.pads and not s.essai
            for i, (b, t) in enumerate((*s.ACTIONS, ('', "REMETTRE D'ORIGINE"))):
                sel = i == k; x, y = 36, 69 + i * 46
                if i == 8: s.ligne(d, x, y, 585, t, sel, 42, 10); continue
                s.ligne(d, x, y, 585, t, sel, 42, valeur='...' if sel and prend is not None else f'BOUTON {o["manette"][i] + 1}'); C.ecusson(d, b, x + 585 + 30, y + 21)
            C.zone(d, (706, 180, 240, 150), force=0 if not (sans or prend is not None) else 170)
            if sans: C.petit(d, 'AUCUNE MANETTE BRANCHÉE', 826, 250, JAUNE, 'c', maxi=220)
            elif prend is not None: C.petit(d, 'APPUIE SUR LE NOUVEAU BOUTON', 826, 236, JAUNE, 'c', n=10, maxi=226); C.petit(d, 'ÉCHAP : ANNULER', 826, 276, BLANC, 'c', n=10)
            C.entete(d, 'BOUTONS', 'OPTIONS'); C.bas(d, ('A', 'CHANGER'), ('B', 'RETOUR')); yield d
            if prend is not None:
                if s.bruts: o['manette'] = boutons.echanger(o['manette'], s.ACTIONS[prend][0], s.bruts[0]); prend = None; s.garder(); s.joue('ok'); s.tenu |= {b for b, _ in s.ACTIONS}
                elif 'PAUSE' in s.neuf: prend = None; s.joue('retour')
                continue
            v = ('DOWN' in s.neuf) - ('UP' in s.neuf)
            if v: k = (k + v) % 9; s.joue('move')
            elif s.neuf & NON: s.joue('retour'); s.ecran = s.options; return
            elif s.neuf & OK:
                if k == 8: o['manette'] = list(range(8)); s.garder(); s.joue('ok')
                elif sans: s.joue('non')
                else: s.joue('ok'); prend = k

    # ---- le jeu d'origine
    def taille(s):
        W, H2 = s.scr.win.size; w = min(W, H2 * 16 // 9, 1920) // 16 * 16; return max(640, w), max(360, w * 9 // 16)
    def origine(s):
        from battle.jeu import Jeu
        from multi.manettes import jeu as vers_jeu
        s.fond_musical(None); noir = pg.Surface((L, H), 0, 32); j = Jeu(SAUVEGARDE / 'battle', s.o['langue'], s.o['hd']); s.jeu = j
        try:
            while not s.fin:
                for _ in j.ouvrir(): yield noir
                for _ in s.passer_titre(j): yield noir
                s.allumer(10); lache = False; r = None
                while not s.fin:
                    if s.neuf & {'SELECT', 'PAUSE'}:
                        r = yield from s.pause(j); lache = False
                        if r != 'reprendre': break
                        continue
                    b = s.tenu; lache = lache or not b & {'A', 'B', 'X', 'Y', 'START'}      # le bouton qui a valide le menu ne compte pas dans le jeu
                    b = vers_jeu(b) | (b & {'START'}) if lache else b & set(DIRS); j.stick = s.stick; s.vue = im = j.trame(b, s.taille()); s.pousse(j); yield im
                if r == 'carte': yield from s.eteindre(s.d); break
                if r == 'recommencer': yield from s.eteindre(s.d)
        finally: s.jeu = None; j.fermer(); s.son.close(); s.son.hz = 0; s.vue = None
        s.ecran = s.menu; s.sans_fondu = True; s.allumer(14)

    # ---- multijoueur
    def multijoueur(s):
        from multi.menu import Multi
        s.fond_musical('arcade_battle'); s.multi = Multi(s); yield from s.multi.ecrans(); s.multi = None; s.vue = None; s.ecran = s.menu
    jeu = multi = None; sans_fondu = False

    # ---- boucle : ecran a 60, 120, 240 Hz : une image tous les 1, 2, 4 rafraichissements ; autres ecrans : 60 images par seconde a l'horloge
    def panne(s):
        noter(traceback.format_exc()); s.dire('UN PROBLÈME EST SURVENU', 'DÉTAIL DANS SAVES\\ERRORS.TXT'); s.vue = None; s.ecran = s.menu; s.fond_musical('arcade_battle'); s.allumer(14); s.pannes += 1
        if s.essai or s.pannes > 5: raise
    pannes = 0
    def passage(s, im): yield from s.eteindre(im, 10); s.allumer(14)
    g = None; en_passage = False; im = None
    def avancer(s):
        """Une image du programme."""
        s.n += 1; s.t = s.n / 60; s.entrees(); s.suivre_musique()
        while True:
            if s.g is None: s.g = s.ecran()
            try: s.im = next(s.g); break
            except StopIteration:
                s.g = None
                if s.fin: break
                if s.en_passage: s.en_passage = False
                elif s.sans_fondu: s.sans_fondu = False
                else: s.en_passage = True; s.g = s.passage(s.im)
            except Exception: s.g = None; s.en_passage = False; s.panne()
        a = s.noir_but - s.noir
        if a: s.noir = s.noir_but if abs(a) <= s.noir_pas else s.noir + (s.noir_pas if a > 0 else -s.noir_pas)
        return s.im
    def tourner(s):
        ratio = s.scr.rate / 60; each = max(1, round(ratio)); pas = 1 / each if abs(ratio / each - 1) < .02 else 60 / s.scr.rate
        s.cadence = s.scr.rate * pas; acc = 1.0; h = time.perf_counter(); horloge = s.scr.vsync and pas < 1 and abs(1 / pas - round(1 / pas)) > .001; cible = h; charge = .004
        while not s.fin:
            acc += pas; t1 = time.perf_counter()
            if acc >= 1: acc -= 1; s.avancer()
            s.scr.draw(s.im if s.im is not None else s.d)
            if s.noir: s.scr.voile(s.noir)
            if horloge:
                m = time.perf_counter(); charge = min(.010, max(m - t1, charge * .995))
                if m > cible + 1 / 60 or cible > m + 2 / 60: cible = m
                attendre(cible); s.scr.ren.present(); cible += 1 / 60; attendre(cible - charge - .0015); acc = 1 - pas; continue      # preparee juste avant : touches fraiches
            s.scr.ren.present(); h += 1 / s.scr.rate; m = time.perf_counter(); h = max(h, m); a = h - m - (3 / s.scr.rate if s.scr.vsync else 0)
            if a > 0: time.sleep(a)
        s.sortir()
    def sortir(s):
        """Tout se ferme et se sauve ; l'image s'eteint."""
        if s.g is not None: s.g.close(); s.g = None
        options.ecrire(s.o)
        if not s.essai:
            if s.musique: pg.mixer.music.fadeout(300)
            for k in range(1, 19): s.scr.draw(s.im if s.im is not None else s.d); s.scr.voile(max(s.noir, k / 18)); s.scr.ren.present(); time.sleep(1 / 60)
        s.son.close(); pg.quit()


if __name__ == '__main__':
    os.chdir(ICI)
    try:
        if installe.suivre(options.charger()): raise SystemExit
        Principal().tourner()
    except Exception:
        noter(traceback.format_exc())
        __import__('ctypes').windll.user32.MessageBoxW(None, "Sonic Battle HD Rematch had to stop.\nDetails are in saves\\errors.txt.", 'Sonic Battle HD Rematch', 0x10)
        raise SystemExit(1)

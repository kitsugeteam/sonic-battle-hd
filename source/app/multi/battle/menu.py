"""Sonic Battle a plusieurs : les ecrans, dans le style des menus Battle de World (commun/comics.py, commun/arcade.py)."""
import itertools, math, random, time
import pygame as pg
from commun import comics as C, hd
from commun.arcade import ARENES
from commun.comics import L, H, BLANC, JAUNE
from multi import manettes, scores
from multi.musique import Fin
from multi.battle.combat import Combat, PERSOS, CJ, GRIS
OK = {'A', 'START'}; NOMS = {'emerl': 'EMERL', 'gamma': 'GAMMA'}; FORCES = (('FACILE', 4), ('MOYEN', 2), ('DIFFICILE', 0)); KOS = (1, 3, 5, 10)
CC = ((226, 48, 64), (24, 104, 224), (0, 150, 84), (222, 142, 0)); RANG = ('1ER', '2E', '3E', '4E')
def vif(c): return tuple(min(255, z + 90) for z in c)
def nom(p): return NOMS.get(p, p.upper())


class Battle:
    def __init__(s, multi):
        s.x = multi; s.h = multi.h; s.m = multi.m; r = multi.s['reglages'].get('battle'); r = r if isinstance(r, dict) else {}
        def lu(k, l, d): return r.get(k) if r.get(k) in l else d
        s.n = 1; p = r.get('persos'); s.persos = list(p) if isinstance(p, list) and len(p) == 4 and all(q in PERSOS for q in p) else ['sonic', 'knuckles', 'tails', 'shadow']
        s.ordis = lu('ordis', range(4), 1); s.force = lu('force', range(3), 1); s.ko = lu('ko', KOS, 3); s.arene = lu('arene', range(10), 0); s.camp = 0; s.serie = {}
    fin = property(lambda s: s.h.fin); c = property(lambda s: s.x.course); nb = property(lambda s: s.n + s.ordis)
    def garder(s): s.x.s['reglages'].update({'jeu': 'battle', 'battle': dict(persos=s.persos, ordis=s.ordis, force=s.force, ko=s.ko, arene=s.arene)}); scores.ecrire(s.x.s)
    def qui(s, i): return f'J{i + 1}' if i < s.n else 'ORDI'
    def pret(s, d, j): C.titre(d, 'PRÊT !', *j, 13, JAUNE, 'c')
    def absent(s): return any(s.m.absent(j) for j in range(len(s.m.joueurs)))

    # ---- de un a quatre joueurs
    def rejoindre(s):
        h = s.h; m = s.m; m.joueurs = [None] * 4; depart = None
        while not s.fin:
            s.x.tic(); d = h.d; h.mur(d, C.ROUGE); nb = sum(a is not None for a in m.joueurs)
            for j in range(4):
                x, y = 60 + j % 2 * 435, 84 + j // 2 * 192; la = m.joueurs[j] is not None; C.bulle(d, (x, y, 405, 168), CC[j] if la else C.GRIS); C.titre(d, f'JOUEUR {j + 1}', x + 36, y + 38, 13, BLANC)
                if la: C.titre(d, 'PRÊT !', x + 36, y + 90, 16, JAUNE); C.petit(d, m.nom(j), x + 36, y + 132); h.au_repos(d, s.persos[j], x + 318, y + 150, True, 2, j * 1.3)
                elif j == nb:
                    C.petit(d, 'APPUIE SUR', x + 36, y + 90)
                    if h.t % 1 < .7: C.ecusson(d, 'A', x + 176, y + 90)
                    C.petit(d, 'OU Z AU CLAVIER', x + 36, y + 126, n=10)
            if nb: C.petit(d, f'JOUEUR 1 : A POUR COMMENCER ' + ('SEUL' if nb == 1 else f'À {nb}'), L // 2, 474, BLANC, 'c')
            C.entete(d, 'QUI JOUE ?', 'SONIC BATTLE HD REMATCH'); C.bas(d, ('A', 'REJOINDRE'), ('B', 'RETOUR')); yield d
            if s.absent(): m.joueurs = [a for a in m.joueurs if a is not None and a in m.tenus]; m.joueurs += [None] * (4 - len(m.joueurs)); depart = None
            for a, n in m.neufs.items():
                if n & OK and a not in m.joueurs and None in m.joueurs: m.joueurs[m.joueurs.index(None)] = a; h.joue('ok'); depart = h.t + .6 if None not in m.joueurs else None
                elif n & OK and a == m.joueurs[0]: h.joue('ok'); depart = h.t
                elif n & {'B', 'PAUSE'}:
                    h.joue('retour')
                    if a in m.joueurs: m.joueurs.remove(a); m.joueurs.append(None); depart = None
                    else: return s.x.choix_jeu
            if depart is not None and h.t >= depart:
                m.joueurs = [a for a in m.joueurs if a is not None]; n = len(m.joueurs)
                if s.c.n != n or s.x.n != n: s.c.fermer(); s.x.charge = None; s.x.course = Combat(n)
                s.n = s.x.n = n; s.ordis = max(s.ordis, 1) if n == 1 else s.ordis; s.ordis = min(s.ordis, 4 - n); s.camp = 0; s.serie = {}; return s.choix_persos

    # ---- combattants : tout le monde choisit en meme temps, le meme perso est permis (la cartouche change sa couleur)
    def choix_persos(s):
        h = s.h; m = s.m; J = range(s.n); ok = [False] * s.n; t0 = [h.t] * s.n; w, hh = 100, 72; X, Y = 375, 66
        s.persos = ['sonic' if q in h.persos_caches() else q for q in s.persos]
        while not s.fin:
            s.x.tic(); d = h.d; seul = s.n == 1; h.mur(d, CC[0], 0, L if seul else L // 2, -1)
            if not seul: h.mur(d, CC[1], L // 2, L)
            for j in J:
                if s.n > 2 and j > 1: x = (j - 2) * L // 2; d.set_clip((x, 270, L // 2, 270)); h.mur(d, CC[j], x, x + L // 2, 1 if j == 3 else -1); d.set_clip(None)
            C.zone(d, (357, 57, 246, 438), ((.1, 0), (.92, .02), (1, .5), (.9, 1), (.06, .98), (0, .45)), 150)
            for j in J:
                g = s.n > 2; cx = 180 if j % 2 == 0 else 780; sol = (232 if j < 2 else 440) if g else 404; a = 1 - (1 - min(1, (h.t - t0[j]) / .2)) ** 3; p = s.persos[j]
                h.au_repos(d, p, int(cx + (a - 1) * 260 * (1 if j % 2 == 0 else -1)), sol, j % 2 == 1, 2 if g else 4, j * 1.7)
                if g: C.titre(d, nom(p), cx, sol + 26, 13, BLANC, 'c')
                else: h.nom_perso(d, p, cx, 432, JAUNE)
                if ok[j]: C.titre(d, 'PRÊT !', cx, sol - (134 if g else 264), 13 if g else 18, JAUNE, 'c')
            for i, p in enumerate(PERSOS):
                x, y = X + i % 2 * (w + 9), Y + i // 2 * (hh + 9); l = [j for j in J if s.persos[j] == p]; pg.draw.rect(d, C.ENCRE, (x - 5, y - 5, w + 13, hh + 14))
                if l: pg.draw.rect(d, CJ[l[int(h.t * 6) % len(l)]], (x - 6, y - 6, w + 12, hh + 12))
                d.blit(h.case_visage(p, w, hh), (x, y))
                if not l: d.blit(h.dessin(('voile_case', w, hh), lambda: (lambda q: (q.set_alpha(80), q)[1])(pg.Surface((w, hh)))), (x, y))
            for j in J: i = PERSOS.index(s.persos[j]); x, y = X + i % 2 * (w + 9) + (j % 2) * (w - 34), Y + i // 2 * (hh + 9) + (j // 2) * (hh - 22); pg.draw.rect(d, C.ENCRE, (x - 3, y - 3, 40, 28)); pg.draw.rect(d, CJ[j], (x, y, 34, 22)); C.titre(d, f'J{j + 1}', x + 17, y + 11, 9, BLANC, 'c', k=2, ombre=0)
            C.entete(d, 'COMBATTANTS', 'CHOISIS TON COMBATTANT' if seul else 'CHACUN SON COMBATTANT'); C.bas(d, ('A', 'CHOISIR'), ('B', 'RETOUR')); yield d
            if s.absent(): return s.rejoindre
            for j in J:
                n = m.neuf(j); i = PERSOS.index(s.persos[j]); c, l = i % 2, i // 2
                if n & {'B', 'PAUSE'}:
                    h.joue('retour')
                    if ok[j]: ok[j] = False
                    else: return s.rejoindre
                elif not ok[j] and n & {'LEFT', 'RIGHT', 'UP', 'DOWN'}: c = (c + bool(n & {'LEFT', 'RIGHT'})) % 2; l = (l + ('DOWN' in n) - ('UP' in n)) % 5; s.persos[j] = PERSOS[l * 2 + c]; t0[j] = h.t; h.joue('move')
                elif n & OK and not ok[j] and s.persos[j] in h.persos_caches(): h.joue('non')
                elif n & OK and not ok[j]: ok[j] = True; h.joue('ok')
            if all(ok): return s.regles

    # ---- les regles
    def camps(s):
        """Les partages possibles : [(texte, camps ou None)]."""
        n = s.nb; l = [('CHACUN POUR SOI', None)]
        for q in itertools.product((0, 1), repeat=n - 1) if n > 2 else ():
            q = (0, *q)
            if sum(q) == 0: continue
            t = [s.camp_de([i for i in range(n) if q[i] == v]) for v in (0, 1)]
            if ' CONTRE '.join(t) not in [a for a, _ in l]: l.append((' CONTRE '.join(t), list(q)))
        return l
    def camp_de(s, l): o = sum(i >= s.n for i in l); return '+'.join([f'J{i + 1}' for i in l if i < s.n] + ['ORDI' if o == 1 else f'{o} ORDIS'] * bool(o))
    def regles(s):
        h = s.h; k = 5; t0 = h.t
        while not s.fin:
            s.x.tic(); d = h.d; h.mur(d, C.ROUGE); l = s.camps(); s.camp = min(s.camp, len(l) - 1); mini = 1 if s.n == 1 else 0
            R = (('ORDINATEURS', str(s.ordis) if s.ordis else 'AUCUN'), ('LEUR NIVEAU', FORCES[s.force][0] if s.ordis else '-'), ('K.O. POUR GAGNER', str(s.ko)), ('CAMPS', l[s.camp][0]), ('ARÈNE', ARENES[s.arene][1]))
            for i, (t, v) in enumerate(R):
                sel = i == k; x = 36 + (12 if sel else 0); y = 78 + i * 66; C.bulle(d, (x, y, 510, 54), C.JAUNE if sel else C.BLEU); C.petit(d, t, x + 27, y + 25, BLANC, n=9, maxi=160); C.petit(d, v, x + 356, y + 25, BLANC, 'c', n=10, maxi=244) if i == 3 and s.camp else C.titre(d, v, x + 356, y + 24, 11, BLANC, 'c', maxi=240)
                if sel: C.eclair(d, x + 216, y + 25, True); C.eclair(d, x + 494, y + 25, False)
            y = 78 + 5 * 66; C.bulle(d, (36 + 12 * (k == 5), y, 510, 63), C.JAUNE if k == 5 else C.VERT); C.titre(d, 'COMBATTRE !', 291, y + 28, 16, BLANC, 'c')
            if k == 5: C.eclair(d, 42, y + 30, False)
            q = h.outils.image(f'battle/vue_{s.arene}.png'); r = pg.Rect(588, 84, 336, 219); pg.draw.polygon(d, C.ENCRE, [(570, 72), (760, 66), (936, 74), (944, 320), (750, 316), (576, 322)]); pg.draw.polygon(d, BLANC, [(578, 78), (760, 72), (930, 80), (936, 312), (750, 309), (583, 315)])
            if q: d.blit(h.dessin(('arene_multi', s.arene), hd.cadrer, q, 336, 219), r)
            C.zone(d, (570, 330, 384, 156)); w = 372 // s.nb
            for i in range(s.nb):
                cx = 576 + w * i + w // 2; e = l[s.camp][1]
                if i < s.n: h.au_repos(d, s.persos[i], cx, 446, bool(e and e[i]) or not e and i >= s.nb / 2, 2, i * 1.3)
                else: C.titre(d, '?', cx, 400, 30, BLANC, 'c')
                C.petit(d, s.qui(i), cx, 466, vif(CJ[i] if not e else (CJ[1], CJ[0])[e[i]]) if e or i < s.n else BLANC, 'c')
            C.entete(d, 'LE COMBAT', 'SONIC BATTLE HD REMATCH'); C.bas(d, ('A', 'COMBATTRE'), ('B', 'RETOUR')); yield d
            if s.absent(): return s.rejoindre
            n = s.m.neuf_tous(); v = ('RIGHT' in n) - ('LEFT' in n)
            if n & {'UP', 'DOWN'}: k = (k + ('DOWN' in n) - ('UP' in n)) % 6; h.joue('move')
            elif v and k < 5:
                h.joue('move')
                if k == 0: s.ordis = mini + (s.ordis - mini + v) % (5 - s.n - mini); s.camp = 0
                elif k == 1: s.force = (s.force + v) % 3
                elif k == 2: s.ko = KOS[(KOS.index(s.ko) + v) % 4]
                elif k == 3: s.camp = (s.camp + v) % len(l)
                else: s.arene = (s.arene + v) % 10
            elif n & {'B', 'PAUSE'}: h.joue('retour'); return s.choix_persos
            elif n & OK and h.t - t0 > .2:
                if s.nb < 2: h.joue('non'); continue
                h.joue('ok'); s.garder(); return s.partie

    # ---- le combat
    def charger(s):
        """Les ordinateurs tirent un perso au hasard, jamais un deja pris."""
        h = s.h; libres = [p for p in PERSOS if p not in s.persos[:s.n] and p not in h.persos_caches()]; s.tous = s.persos[:s.n] + random.Random(s.x.graine).sample(libres, s.ordis); s.par = s.camps()[s.camp][1]; h._att = None
        def tout():
            if s.x.charge is not None: yield from s.x.charge; s.x.charge = None
            yield from s.c.preparer(s.tous, s.arene, s.ko, FORCES[s.force][1], s.par)
        g = tout(); p = 0.0; fini = False
        while not fini and not s.fin:
            t = time.perf_counter()
            while time.perf_counter() - t < .011:
                v = next(g, None)
                if v is None: fini = True; break
                p = v
            for x in s.c.p: x.pcm.clear()
            s.m.lire(); yield h.attente(ARENES[s.arene][1], p, 'battle', s.persos[0])
    TAILLE = (1280, 720)
    def partie(s):
        from multi.menu import Son
        h = s.h
        while not s.fin:
            yield from s.charger(); c = s.c; son = Son(c); r = None; h.fond_musical(None); h.allumer(14)
            if s.fin: return None
            for x in c.p: x.pcm.clear()
            im = c.image(s.TAILLE); s.m.lire(); lache = [False] * s.n                      # le A qui a lance le combat ne valide pas une attaque
            while not s.fin:
                s.m.lire(); absent = next((j for j in range(s.n) if s.m.absent(j)), None)
                if absent is not None or s.m.neuf_tous() & {'START', 'PAUSE'} and c.depuis is None:
                    h.vue = im; r = yield from (s.x.debranchee(absent) if absent is not None else h.pause(None, choix=('REPRENDRE', 'RECOMMENCER', 'RETOUR AU MENU'), comics=True)); s.m.lire(); lache = [False] * s.n
                    if r != 'reprendre': break
                    continue
                t = []
                for j in range(s.n): b = manettes.jeu(s.m.tenu(j)); lache[j] = lache[j] or not b & {'A', 'B'}; t.append(b if lache[j] else b - {'A', 'B'})
                c.pas(t); [x.pcm.clear() for x in c.p[1:]]; h.pousse(son)
                if c.depuis is not None and c.f - c.depuis > 200: r = 'fini'; break
                im = c.image(s.TAILLE); yield im
            if s.fin: return None
            fin = Fin(h, c)
            if r == 'recommencer': continue
            h.vue = im
            if r == 'carte': yield from h.eteindre(h.d); h.allumer(14); h.fond_musical('titre'); return s.rejoindre
            r = yield from s.resultats(fin); fin.quitter()
            if r != 'rejouer': h.fond_musical('titre'); return {'regles': s.regles, 'persos': s.choix_persos}.get(r, s.rejoindre)

    # ---- resultats
    def resultats(s, fin):
        h = s.h; c = s.c; g = c.gagnants; humains = [i for i in g if i < s.n]; hero = (humains or g)[0]; score = c.scores[:s.nb]; ordre = sorted(range(s.nb), key=lambda i: (i not in g, -score[i])); t0 = h.t; k = 0
        for i in g: s.serie[i] = s.serie.get(i, 0) + 1
        v = s.x.s['victoires'].setdefault('battle', [0] * 5)
        for i in humains or [4]: v[i] += 1
        s.garder(); titre = ('GAGNÉ !' if humains else 'PERDU !') if s.n == 1 else 'LES ORDINATEURS GAGNENT !' if not humains else ' ET '.join(f'J{i + 1}' for i in humains) + (' GAGNENT !' if len(humains) > 1 else ' GAGNE !')
        choix = (('REJOUER', 'rejouer'), ('AUTRES RÈGLES', 'regles'), ('AUTRE COMBATTANT', 'persos'), ('RETOUR AU MENU', 'menu')); h.allumer(10); coul = CC[hero] if hero < s.n else C.GRIS
        while not s.fin:
            s.m.lire(); fin.pas(); d = h.d; h.mur(d, coul); a = 1 - (1 - min(1, (h.t - t0) / .3)) ** 3; h.en_scene(d, s.tous[hero], int(210 - (1 - a) * 400), 404, k=4); h.nom_perso(d, s.tous[hero], 210, 432, JAUNE)
            C.titre(d, titre, 672, 88, 16, JAUNE, 'c', maxi=520); C.zone(d, (408, 114, 534, 44 + 32 * s.nb), force=150)
            for t, x in (('K.O.', 770), ('VICTOIRES', 918)): C.petit(d, t, x, 132, (200, 210, 240), 'd', n=9)
            for q, i in enumerate(ordre): y = 162 + q * 32; coul_ = vif(CJ[i]) if i < s.n else BLANC; C.petit(d, '1ER' if i in g else RANG[q], 432, y, JAUNE if i in g else BLANC); C.petit(d, f'{s.qui(i)}  {nom(s.tous[i])}', 498, y, coul_); C.petit(d, str(score[i]), 770, y, BLANC, 'd'); C.petit(d, str(s.serie.get(i, 0)), 918, y, BLANC, 'd')
            for i, (t, _) in enumerate(choix):
                sel = i == k; x = 438 + 12 * sel; y = 300 + i * 48; C.bulle(d, (x, y, 474, 45), C.JAUNE if sel else C.BLEU); C.titre(d, t, x + 237, y + 20, 11, BLANC, 'c')
                if sel: C.eclair(d, x - 6, y + 22, False)
            C.entete(d, 'RÉSULTAT', ARENES[s.arene][1]); C.bas(d, ('A', 'VALIDER')); yield d
            if h.t - t0 < .5: continue
            n = s.m.neuf_tous(); w = ('DOWN' in n) - ('UP' in n)
            if w: k = (k + w) % 4; h.joue('move')
            if n & OK: h.joue('ok'); return choix[k][1]

"""Morceaux des ecrans de Sonic Battle : combattants, noms, mur, pause."""
import pygame as pg
from commun import comics as C
from commun.hd import L, H, BLEU, BLANC
VISAGE = {'sonic': (83, 61), 'tails': (62, 50), 'knuckles': (81, 42), 'shadow': (90, 64), 'rouge': (67, 64), 'amy': (87, 58), 'cream': (57, 58), 'gamma': (71, 25), 'chaos': (31, 76), 'emerl': (76, 64)}   # milieu des yeux dans grand_<perso>.png
TEINTE = {'sonic': (40, 110, 240), 'tails': (240, 160, 30), 'knuckles': (214, 40, 40), 'shadow': (90, 90, 110), 'rouge': (170, 80, 190), 'amy': (240, 110, 160), 'cream': (240, 190, 120), 'gamma': (170, 40, 40), 'chaos': (50, 170, 210), 'emerl': (220, 170, 40)}
ARENES = [('emerald_beach', 'EMERALD BEACH'), ('tails_lab', "TAILS' LAB"), ('chao_ruins', 'CHAO RUINS'), ('battle_highway', 'BATTLE HIGHWAY'), ('club_rouge', 'CLUB ROUGE'), ('amys_room', "AMY'S ROOM"), ('library', 'LIBRARY'), ('metal_depot', 'METAL DEPOT'), ('holy_summit', 'HOLY SUMMIT'), ('colosseum', 'COLOSSEUM')]
GESTES = ((3.4, 0, 5), (4.2, 5, 10), (2.8, 0, 3), (5.0, 10, 15), (3.6, 3, 8), (4.6, 15, 20))


class Arcade:
    def case_visage(s, p, w, h):
        """Le portrait remplit toute la case, visage au centre."""
        if p in s.persos_caches():
            def cache():
                q = pg.Surface((w, h)); q.fill((44, 40, 64))
                for i in range(-1, 6): pg.draw.polygon(q, (60, 56, 84), [(i * 34 + 20, 0), (i * 34 + 36, 0), (i * 34 + 6, h), (i * 34 - 10, h)])
                C.titre(q, '?', w // 2, h // 2, 22, BLANC, 'c'); return q
            return s.dessin(('cache', w, h), cache)
        im = s.outils.image(f'battle/grand_{p}.png')
        def f():
            q = pg.Surface((w, h)); c = TEINTE.get(p, BLEU); q.fill(tuple(v // 2 for v in c))
            for i in range(-1, 6): pg.draw.polygon(q, tuple(int(v * .7) for v in c), [(i * 34 + 20, 0), (i * 34 + 36, 0), (i * 34 + 6, h), (i * 34 - 10, h)])
            if im:
                g = pg.transform.scale_by(im, 2); x, y = VISAGE.get(p, (70, 55)); lx = max(w - g.get_width(), w // 2 - x * 2); ly = min(0, max(h - g.get_height(), h // 2 - y * 2)); q.blit(g, (lx, ly))      # en gros plan, cadre sur les yeux
            return q
        return s.dessin(('visage', p, w, h), f)
    def boucle(s, p): return s.outils.suite(f'battle/action_{p}') or s.outils.suite(f'battle/attente_{p}')
    def ombre(s, d, cx, sol, k):
        """L'ombre du jeu, transparente, sous les pieds."""
        q = s.outils.image('battle/ombre_0.png')
        if q: q = s.dessin(('ombre', k), lambda: pg.transform.scale_by(q, k)); d.blit(q, (cx - 16 * k, sol - 8 * k))
    def en_scene(s, d, p, cx, sol, gauche=False, k=3, dec=0.0):
        """Le vrai sprite du combat, en action sur place."""
        fr = s.boucle(p)
        if not fr: return
        i = int((s.t + dec) * 11) % len(fr); q = s.dessin(('scene', p, i, k, gauche, len(fr)), lambda: pg.transform.flip(pg.transform.scale_by(fr[i], k), gauche, False)); w = q.get_width(); ax, ay = (56, 80) if s.outils.suite(f'battle/action_{p}') else (40, 72); px = ax * k      # pieds dans l'image
        s.ombre(d, cx, sol, k); d.blit(q, (cx - (w - px if gauche else px), sol - ay * k))
    def pose_attente(s, p, t):
        """Image au repos a l'instant t : le perso respire, et fait de temps en temps un geste."""
        calme = s.outils.suite(f'battle/attente_{p}'); geste = s.outils.suite(f'battle/action_{p}')
        if not calme: return None
        total = sum(c + (z - a) / 9 for c, a, z in GESTES); t %= total
        for c, a, z in GESTES:
            if t < c: break
            t -= c; d = (z - a) / 9
            if t < d and geste[a:z]: q = geste[a:z]; return 'g', min(len(q) - 1, int(t * 9)), q
            t -= d
        return 'c', int(s.t * 8) % len(calme), calme
    def au_repos(s, d, p, cx, sol, gauche=False, k=4, dec=0.0):
        """Perso en attente (ecrans de choix), comme dans un jeu de combat."""
        if p in s.persos_caches(): C.titre(d, '?', cx, sol - 34 * k, 15 * k, BLANC, 'c'); return
        r = s.pose_attente(p, s.t + dec)
        if not r: return
        sorte, i, fr = r; q = s.dessin(('repos', p, sorte, i, len(fr), k, gauche), lambda: pg.transform.flip(pg.transform.scale_by(fr[i], k), gauche, False)); w = q.get_width()
        s.ombre(d, cx, sol, k); d.blit(q, (cx - (w - 56 * k if gauche else 56 * k), sol - 80 * k))
    def mur(s, d, c, x0=0, x1=L, sens=1):
        """Le mur de cubes du choix des combattants, qui glisse."""
        C.mur(d, s.outils.image('battle/mur.png'), c, s.t, x0, x1, sens)
    def mur_perso(s, d, p, x0=0, x1=L, sens=1): s.mur(d, C.mele(TEINTE.get(p, C.BLEU), (30, 20, 60), .22), x0, x1, sens)
    def nom_perso(s, d, p, cx, y, coul):
        """Nom sur une bulle bleue ; y = haut de la bulle."""
        t = '???' if p in s.persos_caches() else {'gamma': 'E-102 GAMMA'}.get(p, p.upper()); w = max(249, C.lettres(t, 13).get_width() + 66); C.bulle(d, (cx - w // 2, y - 6, w, 60), C.BLEU); C.titre(d, t, cx, y + 23, 13, BLANC, 'c')

    def pause_comics(s, d, fond, titre, choix, k, a):
        """Questions et pause de Sonic Battle."""
        d.blit(fond, (0, 0)); n = len(choix); h = 75; y = (H - n * h) // 2 + 30; C.zone(d, (0, y - 111, L, n * h + 135), ((0, .06), (.3, 0), (.36, .05), (1, .02), (1, .95), (.6, 1), (.55, .94), (0, .98)), 120); C.titre(d, titre, 60 - int((1 - a) * 700), y - 57, 18, BLANC)
        for i, t in enumerate(choix):
            sel = i == k; x = 246 + int((1 - a) * (500 + 160 * i)) + (18 if sel else 0); C.bulle(d, (x, y + i * h, 480, 57), C.JAUNE if sel else C.BLEU); C.titre(d, t, x + 240, y + i * h + 27, 11, BLANC, 'c', maxi=420)
            if sel: C.eclair(d, x - 9, y + i * h + 28, False)


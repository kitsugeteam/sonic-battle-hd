"""CONTINUE et QUIT du menu pause HD, coupes dans CONTINUER et QUITTER : memes lettres, aucun nouveau dessin."""
import pygame as pg, pathlib
D = pathlib.Path(__file__).resolve().parents[1] / 'app/assets/battle/pause'
for a, b, fin, noir in (('continuer', 'continue', 779, 770), ('quitter', 'quit', 475, 468)):
    q = pg.image.load(str(D / f'pause_{a}.png')); r = q.get_bounding_rect(); m = q.subsurface((r.x, r.y, fin, r.h)).copy()
    for x in range(noir, fin):                                 # le bord de la lettre suivante devient le contour noir de la derniere
        for y in range(r.h): c = m.get_at((x, y)); m.set_at((x, y), (0, 0, 0, c.a))
    o = pg.Surface(q.get_size(), pg.SRCALPHA); o.blit(m, ((480 if a == 'continuer' else 511) - fin // 2, r.y)); pg.image.save(o, str(D / f'pause_{b}.png'))

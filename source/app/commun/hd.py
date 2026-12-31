"""Couleurs et recadrage communs."""
import pygame as pg
L, H = 960, 540
NUIT, BLEU, BLEU2, JAUNE, ORANGE, CREME, ROUGE, BLANC, GRIS, VERT = (12, 14, 40), (0, 40, 190), (0, 18, 110), (255, 204, 0), (255, 140, 0), (253, 243, 215), (226, 20, 28), (255, 255, 255), (140, 144, 170), (40, 210, 80)


def cadrer(im, w, h, centre=.5):
    """Agrandissement entier le plus petit qui couvre w x h, puis coupe."""
    k = max(1, -(-w // im.get_width()), -(-h // im.get_height())); s = pg.transform.scale_by(im, k) if k > 1 else im
    return s.subsurface(((s.get_width() - w) // 2, int((s.get_height() - h) * centre), w, h)).copy()



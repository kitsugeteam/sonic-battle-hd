"""Fenetre synchronisee avec l'ecran et son continu (repris de SAW_Advance1)."""
import ctypes as c, os, time
from pathlib import Path
os.environ.setdefault('SDL_RENDER_DRIVER', 'direct3d11')
import pygame as pg
from pygame._sdl2.video import Renderer, Texture
from commun import icone
P = c.c_void_p


class Screen:
    """Affichage par la carte graphique, synchronise avec l'ecran."""
    def __init__(self, full=False):
        icone.avant()
        self.win = pg.Window('Sonic Battle HD Rematch', (1280, 720), resizable=True)
        icone.poser()
        self.full = full
        if full:
            self.win.set_fullscreen(True)
        self.ren = Renderer(self.win, vsync=True)
        self.src = self.big = None
        self.measure()

    def measure(self):
        """Frequence reelle de l'ecran ; synchro inutilisable -> cadence a l'horloge."""
        t = []
        for _ in range(50):
            self.ren.clear(); self.ren.present(); t.append(time.perf_counter())
        self.rate = (len(t) - 9) / (t[-1] - t[8])
        self.vsync = 45 < self.rate < 400
        if not self.vsync:
            self.rate = 60.0
        # la frequence annoncee par Windows est plus precise que cette courte mesure
        near = [r for r in pg.display.get_desktop_refresh_rates() if r and abs(r / self.rate - 1) < .06]
        if near:
            self.rate = float(min(near, key=lambda r: abs(r - self.rate)))

    def toggle(self):
        self.full = not self.full
        if self.full:
            self.win.set_fullscreen(True)
        else:
            self.win.set_windowed()
        pg.mouse.set_visible(not self.full)

    def draw(self, im):
        W, H = self.win.size
        w, h = im.get_size()
        f = min(W / w, H / h)
        k = max(1, min(8, int(-(-f // 1))))   # agrandissement entier net...
        if self.src is None or (self.src.width, self.src.height) != (w, h):
            self.src = Texture(self.ren, (w, h), streaming=True, scale_quality=0)
            self.big = None
        self.src.update(im)
        self.ren.target = None
        if abs(f - round(f)) * w < 8 and f >= 1:
            f = round(f); tex = self.src
        else:
            # ...puis ajustement lisse : tous les pixels ont la meme largeur, sans scintiller
            if self.big is None or self.big.width != w * k:
                self.big = Texture(self.ren, (w * k, h * k), target=True, scale_quality=1)
            self.ren.target = self.big
            self.src.draw(dstrect=(0, 0, w * k, h * k))
            self.ren.target = None
            tex = self.big
        dw, dh = round(w * f), round(h * f)
        self.ren.draw_color = 'black'
        self.ren.clear()
        tex.draw(dstrect=((W - dw) // 2, (H - dh) // 2, dw, dh))
        self.place = ((W - dw) // 2, (H - dh) // 2, dw / w, dh / h)

    def _couche(self, im):
        """Compteurs a taille fixe qu'une image de jeu emporte (sa2/rom/hud.py) : agrandissement entier, net."""
        c = getattr(im, 'couche', None)
        if not c: return
        q, k = c; W, H = self.win.size; w, h = q.get_size(); t = Texture.from_surface(self.ren, q); t.blend_mode = 1
        t.draw(dstrect=((W - w * k) // 2, (H - h * k) // 2, w * k, h * k))

    def voile(self, a, blanc=False):
        """Noir (ou blanc) pose sur toute la fenetre (0 a 1) : les fondus."""
        v = self.__dict__.setdefault('_voiles', {})
        if blanc not in v: q = pg.Surface((8, 8)); q.fill('white' if blanc else 'black'); v[blanc] = Texture.from_surface(self.ren, q); v[blanc].blend_mode = 1
        v[blanc].alpha = max(0, min(255, int(255 * a))); v[blanc].draw(dstrect=(0, 0, *self.win.size))


class _Spec(c.Structure):
    _fields_ = [('freq', c.c_int), ('format', c.c_uint16), ('channels', c.c_uint8), ('silence', c.c_uint8),
                ('samples', c.c_uint16), ('padding', c.c_uint16), ('size', c.c_uint32), ('callback', P), ('userdata', P)]


class Sound:
    """File audio native de SDL : continue, sans raccord entre blocs ni code Python dans la boucle."""
    def __init__(self):
        d = self.d = c.CDLL(str(Path(pg.__file__).parent / 'SDL2.dll'))
        d.SDL_OpenAudioDevice.argtypes = [P, c.c_int, P, P, c.c_int]
        d.SDL_QueueAudio.argtypes = [c.c_uint32, c.c_char_p, c.c_uint32]
        d.SDL_GetQueuedAudioSize.restype = c.c_uint32
        self.dev = self.hz = self.holes = self.size = 0
        self.on = False
        self.ok = d.SDL_InitSubSystem(0x10) == 0

    def open(self, hz):
        self.close()
        self.hz, self.on = hz, False
        self.frame = round(hz / 60) * 4        # octets par image du jeu
        spec = _Spec(freq=round(hz), format=0x8010, channels=2, samples=1024 if hz > 40000 else 512)
        self.dev = self.d.SDL_OpenAudioDevice(None, 0, c.byref(spec), None, 0)
        self.ok = self.dev != 0

    def feed(self, pcm, hz):
        if self.ok and hz != self.hz:
            self.open(hz)
        if not self.ok:
            pcm.clear()
            return
        q = self.size = self.d.SDL_GetQueuedAudioSize(self.dev)
        if self.on and q == 0:
            self.on = False; self.holes += 1
            self.d.SDL_PauseAudioDevice(self.dev, 1)
        if q > 15 * self.frame:                # apres un long blocage seulement
            self.d.SDL_ClearQueuedAudio(self.dev); self.on = False
            self.d.SDL_PauseAudioDevice(self.dev, 1)
        # derive d'horloge : quelques echantillons de plus ou de moins par image, inaudible
        n = len(pcm) // 4
        if self.on and n > 64:
            for i in range(3, 0, -1):
                m = n * i // 4 * 4
                if q > 6 * self.frame: del pcm[m:m + 4]
                elif q < 3 * self.frame: pcm[m:m] = pcm[m:m + 4]
        self.d.SDL_QueueAudio(self.dev, bytes(pcm), len(pcm))
        pcm.clear()
        if not self.on and self.d.SDL_GetQueuedAudioSize(self.dev) >= 5 * self.frame:
            self.on = True
            self.d.SDL_PauseAudioDevice(self.dev, 0)

    def close(self):
        if self.dev:
            self.d.SDL_CloseAudioDevice(self.dev)
            self.dev = 0

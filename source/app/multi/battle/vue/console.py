"""Cartouches d'origine : coeur mGBA intact, ROM en memoire (jamais modifiee), SRAM et etats."""
import ctypes as c
from pathlib import Path
import pygame as pg

P, U, S, B = c.c_void_p, c.c_uint, c.c_size_t, c.c_bool
TOUCHES = dict(B=0, SELECT=2, START=3, UP=4, DOWN=5, LEFT=6, RIGHT=7, A=8, L=10, R=11)


class _Desc(c.Structure):
    _fields_ = [('flags', c.c_uint64), ('ptr', P)] + [(x, S) for x in 'offset start select disconnect size'.split()] + [('space', P)]


class _Map(c.Structure):
    _fields_ = [('blocks', c.POINTER(_Desc)), ('count', U)]


class _Var(c.Structure):
    _fields_ = [('key', c.c_char_p), ('value', c.c_char_p)]


class _Av(c.Structure):
    _fields_ = [(x, U) for x in 'bw bh mw mh'.split()] + [('ratio', c.c_float), ('fps', c.c_double), ('hz', c.c_double)]


class _Game(c.Structure):
    _fields_ = [('path', c.c_char_p), ('data', c.c_char_p), ('size', S), ('meta', P)]


class Emu:
    def __init__(self, rom, sram=b'', reglages=None, dll=None):
        self.d = d = c.CDLL(str(dll))
        self.refs, self.blocs, self.fmt, self.touches = [], {}, 0, set()
        self.pcm = bytearray(); self.reglages = dict(reglages or {}); self.change = False; self._txt = {}
        self.son = True
        self._video = None
        self.ecran = pg.Surface((240, 160), 0, 32)

        def cb(nom, types, f):
            a = c.CFUNCTYPE(*types)(f)
            self.refs.append(a)
            getattr(d, 'retro_set_' + nom)(a)

        def env(k, p):
            if k == 10:
                self.fmt = U.from_address(p).value
                return self.fmt in (1, 2)
            if k == 3:
                c.c_bool.from_address(p).value = True
                return True
            if k == 15:                                  # reglage demande par le coeur
                v = _Var.from_address(p); q = self.reglages.get((v.key or b'').decode())
                if q is None: return False
                b = self._txt.setdefault(q, q.encode()); v.value = b; return True
            if k == 17:
                c.c_bool.from_address(p).value = self.change; self.change = False; return True
            if k == 65572:
                m = _Map.from_address(p)
                for i in range(m.count):
                    x = m.blocks[i]
                    if x.ptr and x.start < 0x8000000:
                        self.blocs[x.start] = (x.ptr + x.offset, x.size)
                    elif x.ptr and x.start == 0x8000000: self.cartouche = (x.ptr + x.offset, x.size)      # la copie du coeur, pas le fichier
                return True
            return False

        def video(p, w, h, pas):
            if p and self._voir:
                self._video = (c.string_at(p, pas * h), w, h, pas)

        def audio(p, n):
            if self.son:
                self.pcm.extend(c.string_at(p, n * 4))
            return n

        cb('environment', (B, U, P), env)
        cb('video_refresh', (None, P, U, U, S), video)
        cb('audio_sample', (None, c.c_short, c.c_short), lambda *_: None)
        cb('audio_sample_batch', (S, P, S), audio)
        cb('input_poll', (None,), lambda: None)
        cb('input_state', (c.c_short, U, U, U, U), lambda a, b, e, i: int(i in self.touches))
        d.retro_init()
        self.rom = rom
        self.jeu = _Game(b'jeu.gba', rom, len(rom), None)
        if not d.retro_load_game(c.byref(self.jeu)):
            raise RuntimeError('mGBA refuse la ROM')
        d.retro_get_memory_data.restype = P
        d.retro_get_memory_size.restype = S
        d.retro_serialize_size.restype = S
        d.retro_serialize.argtypes = d.retro_unserialize.argtypes = [P, S]
        if sram:
            c.memmove(d.retro_get_memory_data(0), sram, min(len(sram), d.retro_get_memory_size(0)))
        a = _Av(); d.retro_get_system_av_info(c.byref(a)); self.hz, self.fps = a.hz, a.fps
        self._voir = True
        self.ouvert = True

    def trame(self, boutons=(), voir=True):
        self.touches = {TOUCHES[b] for b in boutons}
        self._voir = voir
        self.d.retro_run()

    def image(self):
        """Derniere image 240x160 (surface 32 bits reutilisee)."""
        if self._video:
            data, w, h, pas = self._video
            bpp = 4 if self.fmt == 1 else 2
            masques = (0xFF0000, 0xFF00, 0xFF, 0) if self.fmt == 1 else (0xF800, 0x7E0, 0x1F, 0) if self.fmt == 2 else (0x7C00, 0x3E0, 0x1F, 0)
            s = pg.Surface((pas // bpp, h), 0, bpp * 8, masques)
            s.get_buffer().write(data)
            self.ecran.blit(s, (0, 0))
        return self.ecran

    def bloc(self, base):
        return c.string_at(*self.blocs[base])

    def lire(self, adr, n=1):
        base = adr & 0xFF000000
        p, taille = self.blocs[base]
        return int.from_bytes(c.string_at(p + (adr - base), n), 'little')

    def ecrire(self, adr, valeur, n=1):
        base = adr & 0xFF000000
        p, _ = self.cartouche if base == 0x8000000 else self.blocs[base]
        c.memmove(p + (adr - base), int(valeur).to_bytes(n, 'little', signed=valeur < 0), n)

    def regler(self, **k):
        self.reglages.update(k); self.change = True

    def recommencer(self):
        self.d.retro_reset()

    def sram(self):
        return c.string_at(self.d.retro_get_memory_data(0), self.d.retro_get_memory_size(0))

    def etat(self):
        n = self.d.retro_serialize_size()
        b = c.create_string_buffer(n)
        if not self.d.retro_serialize(b, n):
            raise RuntimeError('etat impossible')
        return b.raw

    def charger_etat(self, e):
        if not self.d.retro_unserialize(e, len(e)):
            raise RuntimeError('etat refuse')

    def fermer(self):
        if self.ouvert:
            self.d.retro_unload_game()
            self.d.retro_deinit()
            self.ouvert = False

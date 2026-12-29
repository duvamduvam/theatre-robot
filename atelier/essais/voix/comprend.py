#!/usr/bin/env python3
"""Part des mots du texte que whisper `small` retrouve dans chaque WAV donné.

POURQUOI : le 26/12, des voix choisies sur leur seule différence étaient
incompréhensibles. Une voix mal notée ici est à jeter ; une bonne note ne
garantit rien dans la rue (whisper comprend mieux qu'un passant).
Usage : python comprend.py [--rue] sorties/timbres/*.wav   (avec faster-whisper)
--rue : même mesure avec une foule derrière, parole 5 dB au-dessus puis à
        égalité (0 dB). La foule est faite des WAV donnés, superposés et joués à
        l'envers : le spectre de voix humaines, sans mot reconnaissable. Sert à
        CLASSER les voix entre elles, pas à prédire la rue ni les enceintes.
"""
import re
import sys
from difflib import SequenceMatcher

import numpy as np
from faster_whisper import WhisperModel, decode_audio

from voix_marrantes import TEXTE


def mots(t):
    return re.findall(r"\w+", t.lower())


def norme(x):
    return x / np.sqrt((x ** 2).mean())


def foule(sons, n):
    """Superpose les sons à l'envers, décalés ; même foule pour toutes les voix."""
    hasard = np.random.default_rng(7)
    return norme(sum(np.roll(np.resize(norme(x)[::-1], n), hasard.integers(n)) for x in sons))


def note(m, ref, x):
    segs, _ = m.transcribe(x, language="fr", beam_size=1, condition_on_previous_text=False)
    t = " ".join(s.text for s in segs)
    ok = sum(b.size for b in SequenceMatcher(None, ref, mots(t), autojunk=False).get_matching_blocks())
    return 100 * ok // len(ref), t


if __name__ == "__main__":
    rue = "--rue" in sys.argv
    fichiers = [a for a in sys.argv[1:] if a != "--rue"]
    m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=3)
    ref = mots(TEXTE)
    sons = [decode_audio(f, sampling_rate=16000) for f in fichiers]
    if rue:
        bruit = foule(sons, max(map(len, sons)))
    for f, x in zip(fichiers, sons):
        nom = f.split("/")[-1]
        if rue:
            notes = [note(m, ref, (0.05 * (norme(x) + bruit[:len(x)] * 10 ** (-db / 20))).astype(np.float32))[0]
                     for db in (5, 0)]
            print(f"{notes[0]:3d} % à +5 dB  {notes[1]:3d} % à 0 dB  {nom}", flush=True)
        else:
            n, t = note(m, ref, x)
            print(f"{n:3d} %  {nom:32s} {t[:110]}", flush=True)

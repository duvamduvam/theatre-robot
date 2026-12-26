#!/usr/bin/env python3
"""Part des mots du texte que whisper `small` retrouve dans chaque WAV donné.

POURQUOI : le 26/12, des voix choisies sur leur seule différence étaient
incompréhensibles. Une voix mal notée ici est à jeter ; une bonne note ne
garantit rien dans la rue (whisper comprend mieux qu'un passant).
Usage : python comprend.py sorties/timbres/*.wav   (avec faster-whisper)
"""
import re
import sys
from difflib import SequenceMatcher

from faster_whisper import WhisperModel

from voix_marrantes import TEXTE


def mots(t):
    return re.findall(r"\w+", t.lower())


if __name__ == "__main__":
    m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=3)
    ref = mots(TEXTE)
    for f in sys.argv[1:]:
        segs, _ = m.transcribe(f, language="fr", beam_size=1, condition_on_previous_text=False)
        t = " ".join(s.text for s in segs)
        ok = sum(b.size for b in SequenceMatcher(None, ref, mots(t), autojunk=False).get_matching_blocks())
        print(f"{100 * ok // len(ref):3d} %  {f.split('/')[-1]:32s} {t[:110]}", flush=True)

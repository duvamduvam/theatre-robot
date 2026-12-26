#!/usr/bin/env python3
"""Banc « autres timbres » (26/12) : les voix françaises du catalogue Piper.

POURQUOI Piper : c'est le moteur déjà en service sur le Pi, donc changer de
timbre y revient à changer de fichier .onnx (et de numéro de locuteur).
QUOI : gilles, tom, upmc (jessica, pierre), et les 125 locuteurs de `mls`. Les
       125 disent une phrase courte ; on garde les N plus différents (hauteur,
       chant, brillance, débit), qui disent alors le texte entier.
Modèles : huggingface.co/rhasspy/piper-voices (.onnx + .onnx.json), dans un
       dossier hors dépôt monté sur /modeles :
    docker run --rm --cpuset-cpus 0-3 --network none -v "$PWD:/banc" -v DOSSIER:/modeles:ro \
      -w /banc --entrypoint python3 didier-sim/vision:local timbres_piper.py
Sortie : sorties/timbres/*.wav (hors git, dépôt public).
"""
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import onnxruntime as ort
from piper import PiperVoice, SynthesisConfig

from voix_marrantes import TEXTE, ecrit

SORTIE = Path("sorties/timbres")
COURT = "Bonjour, vous. Approchez."
N = 10


def charge(nom):
    """Un seul fil de calcul par voix : par défaut onnxruntime en lance un par
    cœur du PC, qui se gênent dans un conteneur bridé (3 s la phrase, mesuré)."""
    chemin = f"/modeles/fr_FR-{nom}-medium.onnx"
    voix = PiperVoice.load(chemin)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    voix.session = ort.InferenceSession(chemin, opts, providers=["CPUExecutionProvider"])
    return voix


def parle(voix, texte, locuteur=None):
    cfg = SynthesisConfig(speaker_id=locuteur)
    return np.concatenate([m.audio_float_array for m in voix.synthesize(texte, cfg)]).astype(float)


def mesures(x, sr):
    """Hauteur médiane (Hz), étendue du chant (demi-tons), brillance (Hz), durée (s)."""
    n, f0, brill = int(0.04 * sr), [], []
    seuil = 0.5 * np.sqrt((x ** 2).mean())
    freqs = np.fft.rfftfreq(n, 1 / sr)
    for i in range(0, len(x) - n, n // 2):
        t = x[i:i + n] - x[i:i + n].mean()
        if np.sqrt((t ** 2).mean()) < seuil:
            continue
        s = np.abs(np.fft.rfft(t))
        brill.append((s * freqs).sum() / s.sum())
        ac = np.correlate(t, t, "full")[n - 1:]
        lo, hi = sr // 400, sr // 60
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.5 * ac[0]:
            f0.append(sr / k)
    if len(f0) < 5:
        return None
    b, m, h = np.percentile(f0, [10, 50, 90])
    return np.array([m, 12 * np.log2(h / b), np.median(brill), len(x) / sr])


def plus_differents(tab, n):
    """Part du plus éloigné de la moyenne, puis ajoute toujours le plus loin
    de ceux déjà choisis."""
    z = (tab - tab.mean(0)) / tab.std(0)
    choix = [int(np.argmax((z ** 2).sum(1)))]
    while len(choix) < n:
        d = np.min([((z - z[c]) ** 2).sum(1) for c in choix], axis=0)
        choix.append(int(np.argmax(d)))
    return choix


def rend(nom, voix, locuteur=None):
    sr = voix.config.sample_rate
    x = parle(voix, TEXTE, locuteur)
    ecrit(SORTIE / f"{nom}.wav", x, sr)
    f, chant, brill, duree = mesures(x, sr)
    print(f"  {nom:22s} {duree:5.1f} s  hauteur {f:4.0f} Hz  chant {chant:4.1f} dt  brillance {brill:5.0f} Hz", flush=True)


def ouvre_mls():
    global MLS
    MLS = charge("mls")


def essaie_mls(i):
    return i, mesures(parle(MLS, COURT, i), MLS.config.sample_rate)


def rend_mls(i):
    rend(f"mls-{i:03d}", MLS, i)


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] != ["mls"]:  # « mls » seul : ne refait pas les quatre autres
        for n in ("gilles", "tom"):
            rend(f"piper-{n}", charge(n))
        upmc = charge("upmc")
        for i, n in enumerate(("jessica", "pierre")):
            rend(f"piper-{n}", upmc, i)
    with Pool(4, initializer=ouvre_mls) as pool:
        lignes = [l for l in pool.map(essaie_mls, range(125)) if l[1] is not None]
        print(f"mls : {len(lignes)} locuteurs mesurés", flush=True)
        choix = plus_differents(np.array([m for _, m in lignes]), N)
        pool.map(rend_mls, sorted(lignes[c][0] for c in choix), chunksize=1)


if __name__ == "__main__":
    main()

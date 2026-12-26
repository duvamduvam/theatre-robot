#!/usr/bin/env python3
"""Banc « voix marrantes » (26/12) : changer la MÉLODIE et la TAILLE du
personnage, pas ajouter un effet.

QUOI : la voix de prod (`didier.onnx`) est décomposée par le vocodeur WORLD en
       hauteur (F0), enveloppe spectrale (la « taille du corps ») et souffle ;
       chaque voix modifie ces réglages séparément, puis on recompose.
POURQUOI : les costumes du 01/11 (`costumes.py`) sont des effets de sortie, et
       leur hauteur était liée au débit. Le comique d'une voix de dessin animé
       vient surtout de l'intonation exagérée, jamais essayée jusqu'ici.

Deux temps, car piper n'est que dans l'image vision :
    docker run --rm --cpus 1 --network none -v "$PWD:/banc" -w /banc \
      --entrypoint python3 didier-sim/vision:local voix_marrantes.py source
    uv run --with pyworld --with numpy --with scipy --with 'setuptools<81' \
      python voix_marrantes.py voix
Sortie : sorties/marrantes/*.wav (hors git, dépôt public).
"""
from __future__ import annotations

import sys
import time
import wave
from pathlib import Path

import numpy as np

SORTIE = Path("sorties/marrantes")
SOURCE = SORTIE / "00-voix-actuelle.wav"
MODELE = "/home/ros2_ws/src/vision/medias/voices/didier.onnx"
# Textes déjà connus de David : la réplique retenue le 01/11 + phrases-v0 1 et 2.
TEXTE = ("Bonjour, vous. Oui, vous. Approchez, je ne mords pas. "
         "Vous croyez vraiment que c'est moi le plus bizarre, dans cette rue ? "
         "Je suis… euh… Didier. Le robot le plus… le plus intelligent. "
         "Du quartier. Non. Si ! Attendez. Je redémarre. "
         "Voilà. Tout va très bien. Enfin… presque.")
PAS_MS = 5.0  # pas d'analyse de WORLD
GAMME = np.array([0, 2, 4, 7, 9])  # pentatonique majeure : rien n'y sonne faux


def source() -> None:
    from piper import PiperVoice
    SORTIE.mkdir(parents=True, exist_ok=True)
    with wave.open(str(SOURCE), "wb") as w:
        PiperVoice.load(MODELE).synthesize_wav(TEXTE, w)


def lit(chemin: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(chemin), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        return x.astype(np.float64) / 32768, w.getframerate()


def ecrit(chemin: Path, x: np.ndarray, sr: int) -> None:
    # Même sonie pour toutes (-20 dBFS RMS), sinon l'oreille préfère la plus forte.
    x = x * 0.1 / np.sqrt((x ** 2).mean())
    x = np.where(np.abs(x) > 0.7, np.sign(x) * (0.7 + 0.2 * np.tanh((np.abs(x) - 0.7) / 0.2)), x)
    with wave.open(str(chemin), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def segments(voise: np.ndarray) -> list[tuple[int, int]]:
    """Suites de trames voisées (à peu près des syllabes ou des mots liés)."""
    bords = np.flatnonzero(np.diff(np.r_[0, voise.astype(int), 0]))
    return list(zip(bords[::2], bords[1::2]))


# Mélodies : reçoivent la hauteur en demi-tons autour de la médiane.
def droite(d, segs, t):
    return d


def chantee(d, segs, t):
    """Chaque syllabe se pose sur une note de la gamme : il parle en chantant."""
    notes = np.concatenate([GAMME + 12 * o for o in (-2, -1, 0, 1)])
    d = d.copy()
    for a, b in segs:
        for i in range(a, b, 36):  # une note dure au plus 180 ms
            j = min(i + 36, b)
            d[i:j] = notes[np.argmin(np.abs(notes - 1.6 * np.median(d[i:j])))]
    return d


def mue(d, segs, t):
    """Une syllabe sur quatre déraille vers l'aigu, comme un ado qui mue."""
    d = d.copy()
    for a, b in segs[2::4]:
        m = (a + b) // 2
        d[m:min(m + 30, b)] += 10
    return d


def tangue(d, segs, t):
    return d + 3 * np.sin(2 * np.pi * 0.7 * t) + 0.8 * np.sin(2 * np.pi * 4.5 * t)


def etonnee(d, segs, t):
    """Chaque bout de phrase finit en montant : tout l'émerveille.

    La montée ne porte que sur les 400 dernières ms avant une pause. La poser
    sur chaque segment voisé (première version) faisait onduler la voix à
    chaque syllabe : David l'a entendu tout de suite (27/12)."""
    d = d.copy()
    for k, (a, b) in enumerate(segs):
        pause = k + 1 == len(segs) or segs[k + 1][0] - b > 40  # 200 ms
        if pause:
            debut = b - 80
            i = np.arange(max(debut, 0), b)
            d[i] += 7 * ((i - debut) / 80) ** 2
    return d


# nom : (hauteur en demi-tons, ampleur de l'intonation, taille du corps,
#        débit, mélodie). Taille > 1 = petit personnage, < 1 = gros.
VOIX = {
    "01-intonation-exageree": (0, 2.0, 1.00, 1.00, droite),
    "02-petit-personnage": (5, 1.5, 1.20, 1.05, droite),
    "03-grosse-dame": (-6, 1.8, 0.84, 0.95, droite),
    "04-parle-en-chantant": (0, 1.0, 1.05, 0.90, chantee),
    "05-voix-qui-mue": (-2, 1.4, 1.00, 1.00, mue),
    "06-voix-qui-tangue": (-1, 1.4, 0.95, 0.85, tangue),
    "07-tout-l-emerveille": (3, 1.4, 1.12, 1.00, etonnee),
    "08-petit-corps-voix-grave": (-7, 1.8, 1.22, 1.00, droite),
}


def voix(source: Path = SOURCE, *noms: str) -> None:
    """Sans argument : les huit voix depuis la voix de prod. Avec un autre WAV et
    des noms de VOIX : ces mélodies appliquées à cet autre timbre."""
    import pyworld as pw
    source = Path(source)
    prefixe = "" if source == SOURCE else source.stem + "--"
    x, sr = lit(source)
    t0 = time.perf_counter()
    f0, temps = pw.harvest(x, sr, frame_period=PAS_MS)
    enveloppe = pw.cheaptrick(x, f0, temps, sr)
    souffle = pw.d4c(x, f0, temps, sr)
    duree = len(x) / sr
    print(f"analyse {time.perf_counter() - t0:.2f} s pour {duree:.1f} s de parole")
    if not prefixe:
        ecrit(SOURCE, x, sr)
    voise = f0 > 0
    mediane = np.median(f0[voise])
    segs = segments(voise)
    grille = np.arange(enveloppe.shape[1])
    for nom, (hauteur, ampleur, taille, debit, melodie) in VOIX.items():
        if noms and nom not in noms:
            continue
        t0 = time.perf_counter()
        d = np.zeros_like(f0)
        d[voise] = 12 * np.log2(f0[voise] / mediane)
        d = melodie(d * ampleur, segs, temps) + hauteur
        # Bornes : hors de 70-700 Hz, WORLD grésille au lieu de parler.
        g0 = np.where(voise, np.clip(mediane * 2 ** (d / 12), 70, 700), 0)
        env = np.array([np.interp(grille / taille, grille, l) for l in enveloppe])
        y = pw.synthesize(g0, env.copy(order="C"), souffle, sr, PAS_MS / debit)
        ecrit(SORTIE / f"{prefixe}{nom}.wav", y, sr)
        print(f"  {prefixe + nom:44s} {len(y) / sr:5.1f} s  F0 médiane {np.median(g0[voise]):4.0f} Hz"
              f"  synthèse {time.perf_counter() - t0:.2f} s")


if __name__ == "__main__":
    {"source": source, "voix": voix}[sys.argv[1]](*sys.argv[2:])

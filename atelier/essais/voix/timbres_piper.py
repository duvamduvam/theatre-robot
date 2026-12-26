#!/usr/bin/env python3
"""Banc « autres timbres » (26/12) : les voix françaises du catalogue Piper.

POURQUOI Piper : c'est le moteur déjà en service sur le Pi, donc changer de
timbre y revient à changer de fichier .onnx (et de numéro de locuteur).
`mls` (125 locuteurs) est écarté : incompréhensible à l'oreille de David, et
25 % des mots retrouvés par whisper sur les deux voix mesurées.
Modèles : huggingface.co/rhasspy/piper-voices (.onnx + .onnx.json), dans un
       dossier hors dépôt monté sur /modeles :
    docker run --rm --cpuset-cpus 0-3 --network none -v "$PWD:/banc" \
      -v DOSSIER:/modeles:ro -w /banc --entrypoint python3 \
      didier-sim/vision:local timbres_piper.py
Sortie : sorties/timbres/*.wav (hors git, dépôt public). Ensuite :
`comprend.py` pour jeter les voix ratées, puis
`voix_marrantes.py voix sorties/timbres/X.wav [mélodies]` pour les mélanges.
"""
from pathlib import Path

import numpy as np
from piper import PiperVoice, SynthesisConfig

from voix_marrantes import TEXTE, ecrit

SORTIE = Path("sorties/timbres")
# nom : (modèle, locuteur)
TIMBRES = {"gilles": ("gilles", None), "tom": ("tom", None),
           "jessica": ("upmc", 0), "pierre": ("upmc", 1)}

if __name__ == "__main__":
    SORTIE.mkdir(parents=True, exist_ok=True)
    for nom, (modele, locuteur) in TIMBRES.items():
        voix = PiperVoice.load(f"/modeles/fr_FR-{modele}-medium.onnx")
        morceaux = voix.synthesize(TEXTE, SynthesisConfig(speaker_id=locuteur))
        x = np.concatenate([m.audio_float_array for m in morceaux]).astype(float)
        ecrit(SORTIE / f"piper-{nom}.wav", x, voix.config.sample_rate)
        print(nom)

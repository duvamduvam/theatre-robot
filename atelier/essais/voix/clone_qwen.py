#!/usr/bin/env python3
"""Clone une voix réelle avec Qwen3-TTS Base (Apache 2.0) sur le texte de Didier.

POURQUOI : David a choisi un locuteur de Yaoundé (29/12). Un clonage peut perdre
l'accent ; ce second moteur se compare à `voix_kyutai.py fichiers`. Donner le
texte exact de la référence aide à garder la façon de parler, pas que le timbre.
Usage : python clone_qwen.py DOSSIER_DU_MODELE REF.wav...  (REF.txt à côté = son texte)
Sortie : sorties/gars4/qwen-<ref>.wav (hors git). Un fichier existant est gardé.
"""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from voix_marrantes import TEXTE

SORTIE = Path("sorties/gars4")

if __name__ == "__main__":
    from qwen_tts import Qwen3TTSModel
    SORTIE.mkdir(parents=True, exist_ok=True)
    m = Qwen3TTSModel.from_pretrained(sys.argv[1], device_map="cuda:0", dtype=torch.bfloat16,
                                      attn_implementation="sdpa")
    for ref in map(Path, sys.argv[2:]):
        f = SORTIE / f"qwen-{ref.stem}.wav"
        if f.exists():
            continue
        torch.manual_seed(7)  # rejouable
        sons, sr = m.generate_voice_clone(text=TEXTE, language="French", ref_audio=str(ref),
                                          ref_text=ref.with_suffix(".txt").read_text(), max_new_tokens=600)
        a = sons[0] * 0.1 / np.sqrt((sons[0] ** 2).mean())  # même sonie que les autres
        sf.write(f, np.clip(a, -0.95, 0.95), sr)
        print(f"  {f.stem:26s} {len(a) / sr:5.1f} s", flush=True)

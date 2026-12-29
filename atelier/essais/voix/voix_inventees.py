#!/usr/bin/env python3
"""Voix inventées d'après une description écrite (Qwen3-TTS VoiceDesign, Apache 2.0).

POURQUOI : David veut une voix « naturellement bizarre » et « bien
compréhensible » (27/12). Les catalogues français libres sont maigres et sans
personnages ; ici on décrit le personnage et le modèle crée la voix, sans
donneur réel. Trop lourd pour le Pi : la voix choisie servira à entraîner Piper.
Usage : python voix_inventees.py DOSSIER_DU_MODELE [noms...]   (carte graphique)
Sortie : sorties/inventees/*.wav (hors git). Les voix déjà faites sont gardées.
"""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from voix_marrantes import TEXTE

SORTIE = Path("sorties/inventees")
CLAIR = (" Extremely clear diction, every consonant crisp, projected like a street-theatre actor,"
         " clean dry recording.")
FRANCE = " Native French speaker from France, no foreign accent."
# Demande de David (29/12) : « une voix canadienne, un peu rustique, jeune ».
QUEBEC = " Native Québécois speaker, strong Quebec French accent (Canadian French, accent québécois)."
# David n'aime pas les Québécois (29/12 au soir) : « pas de voix africaine, Cameroun ou autre ? »
CAMEROUN = " Native Cameroonian French speaker from Yaoundé, strong Central African French accent (accent camerounais)."
VOIX = {
    "cameroun-gars": "A young man in his twenties, warm slightly rough voice, frank, joyful, lively musical intonation." + CAMEROUN,
    "cameroun-fille": "A young woman in her twenties, warm slightly husky voice, cheeky, joyful, lively musical intonation." + CAMEROUN,
    "cameroun-conteur": "A village storyteller, rich textured male voice, theatrical, amused, big contrasts." + CAMEROUN,
    "quebec-gars-rustique": "A young man in his twenties, rustic country lad, slightly rough grainy voice, warm, frank and cheerful." + QUEBEC,
    "quebec-fille-rustique": "A young woman in her twenties, rustic country girl, slightly husky voice, warm, frank and cheeky." + QUEBEC,
    "quebec-bucheron": "A young lumberjack from the deep woods, robust chesty male voice, a bit gruff, good-natured and naive." + QUEBEC,
    "quebec-ado-campagne": "A teenage farm boy, bright slightly cracking voice, enthusiastic, clumsy and funny." + QUEBEC,
    "quebec-conteuse": "A young female folk storyteller, earthy textured voice, lively sing-song intonation, mischievous." + QUEBEC,
    "vieux-savant": "An eccentric old inventor, cracked reedy male voice, sudden jumps in pitch, delighted by everything." + FRANCE,
    "robot-precieux": "A pompous, fussy, over-polite butler robot, nasal tenor male voice, precise and slightly offended." + FRANCE,
    "petite-creature": "A small mischievous creature, high raspy gravelly voice, playful, wide-eyed and curious." + FRANCE,
    "grosse-voix-naive": "A huge gentle giant, very deep resonant male voice, naive and childlike, slow and amazed." + FRANCE,
    "vieille-dame-malicieuse": "A mischievous very old lady, creaky husky voice, cheeky, amused, theatrical." + FRANCE,
    "bonimenteur": "A flamboyant 1930s fairground barker, bright brassy male voice, exaggerated rolling intonation." + FRANCE,
    "nasillard-anxieux": "A nervous, neurotic character, pinched nasal voice, comic, hesitant, easily startled." + FRANCE,
    "diva-dramatique": "An over-dramatic theatre diva, rich husky contralto female voice, grandiose swooping intonation." + FRANCE,
}

if __name__ == "__main__":
    from qwen_tts import Qwen3TTSModel
    SORTIE.mkdir(parents=True, exist_ok=True)
    m = Qwen3TTSModel.from_pretrained(sys.argv[1], device_map="cuda:0", dtype=torch.bfloat16,
                                      attn_implementation="sdpa")
    for nom in sys.argv[2:] or VOIX:
        f = SORTIE / f"{nom}.wav"
        if f.exists():
            continue
        torch.manual_seed(7)  # rejouable
        # 12 trames par seconde : 600 = 50 s, garde-fou si le modèle ne s'arrête pas
        sons, sr = m.generate_voice_design(text=TEXTE, language="French",
                                           instruct=VOIX[nom] + CLAIR, max_new_tokens=600)
        a = sons[0] * 0.1 / np.sqrt((sons[0] ** 2).mean())  # même sonie que les autres
        sf.write(f, np.clip(a, -0.95, 0.95), sr)
        print(f"  {nom:26s} {len(a) / sr:5.1f} s", flush=True)

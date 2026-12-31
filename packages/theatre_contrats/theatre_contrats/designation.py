"""`designate` à un AZIMUT (T241, spec-suiveur-sim.md §3 bis) : « la personne à suivre est ici », {"azimut": x}.

Écrit par person_follower (sim seulement), lu par person_tracker (vision). Azimut de l'image, comme
`vision/person_box` : [-1..1], +1 = bord DROIT. Les formes "on" et "off" du gant ne passent pas par ici.
Python PUR, stdlib seulement.
"""
import json

from theatre_contrats import stringtime


def encoder_azimut(azimut: float) -> str:
    return json.dumps({"azimut": azimut})


def lire_azimut(texte: str) -> float:
    """L'azimut demandé ; ValueError si le message est autre chose que {"azimut": nombre dans [-1, 1]}."""
    brut = stringtime.loads(texte)
    if not isinstance(brut, dict) or set(brut) != {"azimut"}:
        raise ValueError(f"{{\"azimut\": x}} attendu : {texte!r:.80}")
    azimut = brut["azimut"]
    # NaN et infinis ne passent pas la borne.
    if isinstance(azimut, bool) or not isinstance(azimut, (int, float)) or not -1 <= azimut <= 1:
        raise ValueError(f"azimut : nombre dans [-1, 1] attendu, reçu {azimut!r:.20}")
    return float(azimut)

"""Contrat de `vision/personnes` (T282) : TOUTES les personnes vues sur une image, pas seulement celle que la vision suit.

Écrit par person_tracker, lu par objets_node, qui les place au tableau des objets : « va voir les gens » devient un
« aller voir » ordinaire. Silence = personne. Une boîte = (azimut, bas, hauteur, confiance), en fraction de l'image :
azimut [-1..1], +1 = bord DROIT (comme `vision/person_box`) ; bas [0..1], 1 = bord du bas, là où sont les pieds.
`age_ms` : âge de l'image à l'envoi, pas une date (les horloges de deux machines ne se comparent pas).
`source` : la caméra (didier_vision.tracking.camera_source). Python PUR, stdlib seulement.
"""
import json
from typing import List, NamedTuple, Tuple

from theatre_contrats import objets, stringtime

BOITES_MAX = 8


class Boite(NamedTuple):
    azimut: float
    bas: float
    hauteur: float
    confiance: float


def encoder(boites, age_ms: int, source: str) -> str:
    """Les plus grandes d'abord : les plus proches, si la place manque."""
    gardees = sorted(boites, key=lambda b: -b.hauteur)[:BOITES_MAX]
    return json.dumps({"source": source, "age_ms": int(age_ms), "boites": [[round(float(v), 4) for v in b] for b in gardees]})


def lire(texte: str) -> Tuple[List[Boite], float, str]:
    """(boîtes, âge en s, source) ; ValueError si l'enveloppe est fausse, une boîte illisible est sautée."""
    brut = stringtime.loads(texte)
    if not isinstance(brut, dict) or not isinstance(brut.get("boites"), list) or not isinstance(brut.get("source"), str):
        raise ValueError(f"{{source, age_ms, boites}} attendu : {texte!r:.80}")
    age = objets.nombre_fini(brut.get("age_ms"))
    if age is None or age < 0:
        raise ValueError(f"age_ms : nombre positif attendu, reçu {brut.get('age_ms')!r:.20}")
    boites = []
    for b in brut["boites"][:BOITES_MAX]:
        n = [objets.nombre_fini(v) for v in b] if isinstance(b, list) and len(b) == 4 else [None]
        if None not in n and -1 <= n[0] <= 1 and all(0 <= v <= 1 for v in n[1:]):
            boites.append(Boite(*n))
    return boites, age / 1000.0, brut["source"]

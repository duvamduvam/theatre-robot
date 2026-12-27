"""Contrat du TOUR SPONTANÉ (`chat_prompt`) — « prends la parole, sur cette direction de jeu ».

Déménagé de didier_vision.ai.reflection_contract le 26/12 (lot B5d) : depuis, deux écrivains.

| topic         | QoS      | écrivains                                      | lecteur              |
|---------------|----------|------------------------------------------------|----------------------|
| `chat_prompt` | volatile | la réflexion (metteur en scène), le sélecteur  | la bouche (chat_node) |

Payload : {"direction", "raison"} ; plus {"bug": <id>} quand c'est la CONSIGNE D'UN BUG JOUÉ, écrite par le
sélecteur : la bouche la dit pendant la séquence de ce nom, et jamais hors d'elle. Sans `bug`, rien ne
change : c'est une direction du metteur en scène. Le décodeur vit chez le seul lecteur
(reflection_contract.decode_prompt, decode_prompt_bug).

Python PUR, stdlib seulement.
"""
import json
from typing import Optional

# Nom RELATIF (namespace par robot), jamais de « / » initial. StringTime, volatile, profondeur 10.
TOPIC = "chat_prompt"
CLE_BUG = "bug"
# Une direction = une phrase ou trois : au-delà, elle est tronquée à l'envoi comme à la lecture.
DIRECTION_MAX_CHARS = 300


def encoder(direction: str, raison: str = "", bug: Optional[str] = None) -> str:
    """Payload de `chat_prompt` ; `bug` : identifiant du bug joué dont c'est la consigne."""
    payload = {"direction": (direction or "")[:DIRECTION_MAX_CHARS], "raison": (raison or "")[:DIRECTION_MAX_CHARS]}
    if bug is not None:
        payload[CLE_BUG] = bug
    return json.dumps(payload, ensure_ascii=False)

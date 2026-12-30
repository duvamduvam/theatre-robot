"""Contrat du TOUR SPONTANÉ (`chat_prompt`) — « prends la parole, sur cette direction de jeu ».

Déménagé de didier_vision.ai.reflection_contract le 26/12 (lot B5d) : depuis, deux écrivains.

| topic         | QoS      | écrivains                                      | lecteur              |
|---------------|----------|------------------------------------------------|----------------------|
| `chat_prompt` | volatile | la réflexion (metteur en scène), le sélecteur  | la bouche (chat_node) |

Payload : {"direction", "raison"} ; plus {"bug": <id>} quand c'est la CONSIGNE D'UN BUG JOUÉ, écrite par le
sélecteur : la bouche la dit pendant la séquence de ce nom, et jamais hors d'elle. Sans `bug`, rien ne
change : c'est une direction du metteur en scène. {"due": true} (29/12) : la RÉPONSE à une demande de
Didier, promise à quelqu'un, ou la consigne d'un bug que DAVID a lancé, que STOP IMPRO ne coupe pas ; sans ce
champ, c'est une initiative. Le décodeur
vit chez le seul lecteur (reflection_contract.decode_prompt, decode_prompt_bug, decode_prompt_due).

Python PUR, stdlib seulement.
"""
import json
from typing import Optional

# Nom RELATIF (namespace par robot), jamais de « / » initial. StringTime, volatile, profondeur 10.
TOPIC = "chat_prompt"
CLE_BUG = "bug"
CLE_DUE = "due"
# Une direction = une phrase ou trois, PLUS les faits que le code y ajoute (281 caractères au plus : l'objet, ce que le
# corps vient de jouer) : à 300, la phrase perdait sa fin 2 fois sur 4 (essai en sim du 30/12). Au-delà, tronquée.
DIRECTION_MAX_CHARS = 600


def encoder(direction: str, raison: str = "", bug: Optional[str] = None, due: bool = False) -> str:
    """Payload de `chat_prompt` ; `bug` : identifiant du bug joué dont c'est la consigne ; `due` : réponse promise, ou bug lancé par David."""
    payload = {"direction": (direction or "")[:DIRECTION_MAX_CHARS], "raison": (raison or "")[:DIRECTION_MAX_CHARS]}
    if bug is not None:
        payload[CLE_BUG] = bug
    if due:
        payload[CLE_DUE] = True
    return json.dumps(payload, ensure_ascii=False)

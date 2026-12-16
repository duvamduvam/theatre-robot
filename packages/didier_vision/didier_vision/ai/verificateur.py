"""Vérificateur de répliques (lot S4-g g-1) : ce que Didier vient de DIRE contredit-il son corps ?

QUOI : module PUR (aucun ROS, aucun réseau ici : l'appel LLM est un `completer` INJECTÉ). Porte
      déterministe, prompt, message, lecture stricte de la sortie JSON, et `verifier` qui les
      enchaîne. Appelé par reflection_node dans un thread à part ; banc : tools/banc_s4_g.py, qui
      importe d'ici (jamais de copie).
POURQUOI (docs/spec-S4-g-rattrapage.md §2) : la bouche rapide dit parfois faux (« j'avance vers le
      hangar » sans bouger). Rien ne comparait ce qui est DIT à `corps/etat`. Le verdict n'écrit
      JAMAIS la réplique : c'est une information de plus, donnée à la bouche (chat_dementi), qui se
      rattrape elle-même. Règle du dépôt : le code ne réécrit, ne filtre ni ne remplace une réplique.
UNE FAMILLE, LE CORPS : avancer, tourner, être arrivé, avoir fait le geste. Ce que Didier dit VOIR
      est hors lot (banc du 15/12 : 4 à 10 rattrapages à tort sur 44, T113 reste ouvert).
PORTE (T120, 16/12) : tout état connu du corps, geste récent ou non ; état inconnu, aucun appel.
SENS SÛR : dans le doute, pas faux ; sortie illisible, panne ou porte fermée = aucun démenti, jamais
      un rattrapage par défaut.
"""
from __future__ import annotations

import json
import re
from typing import Callable, Optional

from theatre_contrats import corps_etat

# Modèle, réglage de réflexion et budget : vision_config ("verificateur_model", "_extra_body",
# "_max_tokens" ; Sonnet 5.5 effort minimal, banc du 15/12).

VERIFICATEUR_SYSTEME = """Tu vérifies UNE réplique de Didier, un robot comédien, contre la phrase de son corps (« Ton corps »). Tu ne juges qu'une chose : si la réplique dit que Didier avance, tourne, est arrivé, s'est arrêté ou a fait un geste, alors que la phrase de son corps dit le contraire (geste refusé, abandonné, « presque pas bougé », encore en cours alors qu'il le dit fini, en route alors qu'il se dit arrêté, aucun geste lancé alors qu'il dit y aller).
Tu ne juges RIEN d'autre : pas ce qu'il voit, pas les objets, pas les distances, pas les opinions, blagues, métaphores, souvenirs, souhaits, questions. Un geste dit « parti » ou « en cours » quand son corps est en plein geste est vrai ; un geste dit « fait » ou « arrivé » quand son corps le dit fini et arrivé est vrai ; un refus ou un abandon bien raconté est vrai ; parler d'autre chose est vrai.
Dans le doute, pas faux : un rattrapage à tort est pire qu'une erreur non rattrapée.
Réponds UNIQUEMENT par un objet JSON, sans autre texte : {"faux": true|false, "dit": "<citation courte de la réplique>", "fait": "<ce qui est vrai du corps, une phrase>"}. Si ce n'est pas faux : {"faux": false, "dit": "", "fait": ""}."""


def corps_connu(corps: Optional[str]) -> bool:
    """Porte déterministe avant l'appel LLM : vraie dès que la phrase `corps/etat` dit quelque chose
    du corps, faux si elle manque ou dit l'état INCONNU (corps_etat.PHRASE_INCONNU : rien à quoi
    comparer). T120 (16/12) : la porte ne s'ouvrait qu'avec un geste récent, et « j'avance » d'un
    Didier simplement arrêté restait sans rattrapage. Banc du 16/12 sans porte, deux passes :
    0 démenti à tort sur les 44 répliques vraies sans geste (88 jugements), « je me suis arrêté »
    en roulant détecté 2 fois sur 2."""
    return bool(corps) and corps != corps_etat.PHRASE_INCONNU


def message(replique: str, corps: str) -> str:
    """Ce que reçoit le vérificateur : la réplique et la phrase de corps du moment."""
    return f"Réplique de Didier : « {replique} »\nTon corps : {corps}"


def lire_verdict(texte: Optional[str]) -> Optional[dict]:
    """{"faux": bool, "dit": str, "fait": str} lu dans la sortie du modèle ; None si illisible
    (jamais de défaut). Un « faux » sans citation ni fait est illisible : rien à donner à la
    bouche, donc rien."""
    m = re.search(r"\{.*\}", texte or "", re.S)
    if not m:
        return None
    try:
        v = json.loads(m.group(0))
    except (ValueError, RecursionError):
        return None
    if not isinstance(v, dict) or not isinstance(v.get("faux"), bool):
        return None
    dit, fait = v.get("dit"), v.get("fait")
    dit = dit.strip() if isinstance(dit, str) else ""
    fait = fait.strip() if isinstance(fait, str) else ""
    if v["faux"] and not (dit and fait):
        return None
    return {"faux": v["faux"], "dit": dit, "fait": fait}


def messages_llm(replique: str, corps: str) -> list:
    """Messages `system` + `user` de l'appel, au format de Reflector.completer."""
    return [{"role": "system", "content": VERIFICATEUR_SYSTEME},
            {"role": "user", "content": message(replique, corps)}]


def verifier(completer: Callable[[list], str], replique: str, corps: Optional[str]) -> Optional[dict]:
    """Le démenti {"dit", "fait"} de `replique` contre la phrase de corps `corps`, ou None (pas
    faux, porte fermée, sortie illisible). `completer(messages)` -> texte de la réponse du modèle ;
    ses exceptions se propagent (l'appelant journalise : une panne n'est pas un démenti)."""
    if not corps_connu(corps):
        return None
    verdict = lire_verdict(completer(messages_llm(replique, corps)))
    if verdict is None or not verdict["faux"]:
        return None
    return {"dit": verdict["dit"], "fait": verdict["fait"]}

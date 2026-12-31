"""Vérificateur de répliques (lot S4-g g-1) : ce que Didier vient de DIRE contredit-il son corps ?

QUOI : module PUR (aucun ROS, aucun réseau ici : l'appel LLM est un `completer` INJECTÉ). Porte
      déterministe, prompt, message, lecture stricte de la sortie JSON, et `verifier` qui les
      enchaîne. Appelé par reflection_node dans un thread à part ; banc : tools/banc_s4_g.py, qui
      importe d'ici (jamais de copie).
POURQUOI (docs/spec-S4-g-rattrapage.md §2) : la bouche rapide dit parfois faux (« j'avance vers le
      hangar » sans bouger). Rien ne comparait ce qui est DIT à `corps/etat`. Le verdict n'écrit
      JAMAIS la réplique : c'est une information de plus, donnée à la bouche (chat_dementi), qui se
      rattrape elle-même. Règle du dépôt : le code ne réécrit, ne filtre ni ne remplace une réplique.
TROIS FAMILLES (T113, 16/12 ; la troisième T162-T159, 25/12) : le CORPS (avancer, tourner, être arrivé, avoir fait le geste) et la
      CHOSE ABSENTE (Didier dit voir ou avoir autour de lui une chose qui ne figure NULLE PART dans
      l'entourage donné à la bouche) et le DERRIÈRE (Didier dit rouler vers un objet, l'avoir en face
      ou le salue, alors que l'entourage le donne « derrière toi »). Le vérificateur ne juge jamais la nuance « vu / connu sans
      l'avoir vu » : c'est elle qui donnait 4 à 10 rattrapages à tort sur 44 le 15/12. Banc du 16/12 :
      pigeons et gravier détectés 8 fois sur 8, corps inchangé. HORS LOT : dire voir un objet connu
      sans l'avoir vu, les distances fausses, et un objet sur le côté.
PORTE (T120, 16/12) : tout état connu du corps, geste récent ou non ; état inconnu, aucun appel.
SENS SÛR : dans le doute, pas faux ; sortie illisible, panne ou porte fermée = aucun démenti, jamais
      un rattrapage par défaut.
"""
from __future__ import annotations

import json
import re
from typing import Callable, Optional

from theatre_contrats import corps_etat
from didier_vision.textes import texte

# Modèle, réglage de réflexion et budget : vision_config ("verificateur_model", "_extra_body",
# "_max_tokens" = 600 : à 300, 6 réponses sur 168 étaient coupées avant la fin du JSON ;
# Sonnet 5.5 effort minimal, banc du 15/12).

VERIFICATEUR_SYSTEME = texte("verificateur", "consigne")


IL_VOIT = texte("verificateur", "il-voit")
OBJETS_INCONNUS = "inconnus, ne juge que le corps."


def corps_connu(corps: Optional[str]) -> bool:
    """Porte déterministe avant l'appel LLM : vraie dès que la phrase `corps/etat` dit quelque chose
    du corps, faux si elle manque ou dit l'état INCONNU (corps_etat.PHRASE_INCONNU : rien à quoi
    comparer). T120 (16/12) : la porte ne s'ouvrait qu'avec un geste récent, et « j'avance » d'un
    Didier simplement arrêté restait sans rattrapage. Banc du 16/12 sans porte, deux passes :
    0 démenti à tort sur les 44 répliques vraies sans geste (88 jugements), « je me suis arrêté »
    en roulant détecté 2 fois sur 2."""
    return bool(corps) and corps != corps_etat.PHRASE_INCONNU


def message(replique: str, corps: str, entourage: Optional[str] = None, yeux: bool = False) -> str:
    """Ce que reçoit le vérificateur : la réplique, la phrase de corps du moment et, en troisième
    ligne, l'entourage tel que la bouche le reçoit (`personas.entourage_prompt`). Sans entourage
    (pas de tableau) : la ligne dit qu'il est inconnu et que seul le corps se juge. `yeux` : la bouche
    avait l'image de la caméra, donc une chose hors de la liste n'est pas une erreur."""
    objets = entourage if entourage else OBJETS_INCONNUS
    return f"Réplique de Didier : « {replique} »\nTon corps : {corps}\nObjets autour de lui : {objets}" + (
        "\n" + IL_VOIT if yeux else "")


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


def messages_llm(replique: str, corps: str, entourage: Optional[str] = None, yeux: bool = False) -> list:
    """Messages `system` + `user` de l'appel, au format de Reflector.completer."""
    return [{"role": "system", "content": VERIFICATEUR_SYSTEME},
            {"role": "user", "content": message(replique, corps, entourage, yeux)}]


def verifier(completer: Callable[[list], str], replique: str, corps: Optional[str],
             entourage: Optional[str] = None, yeux: bool = False) -> Optional[dict]:
    """Le démenti {"dit", "fait"} de `replique` contre la phrase de corps `corps`, ou None (pas
    faux, porte fermée, sortie illisible). `completer(messages)` -> texte de la réponse du modèle ;
    ses exceptions se propagent (l'appelant journalise : une panne n'est pas un démenti).
    `entourage` : la section « ce qui t'entoure » de la bouche, None sans tableau ; `yeux` : cf. message."""
    if not corps_connu(corps):
        return None
    verdict = lire_verdict(completer(messages_llm(replique, corps, entourage, yeux)))
    if verdict is None or not verdict["faux"]:
        return None
    return {"dit": verdict["dit"], "fait": verdict["fait"]}

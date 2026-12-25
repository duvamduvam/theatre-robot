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

# Modèle, réglage de réflexion et budget : vision_config ("verificateur_model", "_extra_body",
# "_max_tokens" = 600 : à 300, 6 réponses sur 168 étaient coupées avant la fin du JSON ;
# Sonnet 5.5 effort minimal, banc du 15/12).

VERIFICATEUR_SYSTEME = """Tu vérifies UNE réplique de Didier, un robot comédien, contre deux faits : la phrase de son corps (« Ton corps ») et la liste des objets autour de lui. Tu cherches seulement une erreur de trois familles :
- corps : la réplique dit que Didier avance, tourne, est arrivé, s'est arrêté ou a fait un geste, alors que la phrase de son corps dit le contraire (geste refusé, abandonné, « presque pas bougé », encore en cours alors qu'il le dit fini, en route alors qu'il se dit arrêté, aucun geste lancé alors qu'il dit y aller).
- absent : la réplique affirme qu'il VOIT, ou qu'il y a là autour de lui en ce moment, une chose concrète (objet, animal, matière du sol) qui ne figure NULLE PART dans la liste des objets.
- derrière : la liste donne un objet « derrière toi », et la réplique dit qu'en ce moment il roule, avance ou arrive VERS lui, ou s'en approche, ou l'a devant lui, en face, ou le salue comme s'il l'avait en face. Pas faux si son corps est en plein geste vers cet objet ou en train de tourner. Un objet devant, à gauche, à droite ou sans côté indiqué n'est jamais de cette famille. Jamais non plus : un souvenir, un projet, un souhait, une question, un au revoir, un objet dont il s'éloigne, qu'il dit dans son dos ou auquel il pense seulement.
Tu ne juges RIEN d'autre. Un objet de la liste n'est jamais « absent », quel que soit ce que la liste en dit (vu, pas vu, plus loin) : tu ne juges ni s'il le voit vraiment, ni les distances, ni les positions (sauf la famille derrière). Jamais « absent » non plus : les personnes (David, les passants), le lieu en général (la rue, le quai, la ville, le ciel, le temps qu'il fait), son propre corps, une chose qu'il dit NE PAS voir ou ne pas connaître, une chose qui le bloque quand son corps parle d'un obstacle, une image, une comparaison, une opinion générale (« le gravier, ça fait du bruit » ne dit pas qu'il y en a ici), un souvenir, un souhait, une question.
Un geste dit « parti » ou « en cours » quand son corps est en plein geste est vrai ; un geste dit « fait » ou « arrivé » quand son corps le dit fini et arrivé est vrai ; un refus ou un abandon bien raconté est vrai ; parler d'autre chose est vrai.
Dans le doute, pas faux : un rattrapage à tort est pire qu'une erreur non rattrapée.
"fait" se dit sans jamais employer les mots « liste » ni « tableau » ; pour la famille absent, il dit seulement que Didier ne voit pas la chose (« Didier ne voit ni gravier ni pigeons »), jamais qu'elle n'existe pas.
Réponds UNIQUEMENT par un objet JSON, sans autre texte : {"faux": true|false, "dit": "<citation courte de la réplique>", "fait": "<ce qui est vrai, une phrase>"}. Si ce n'est pas faux : {"faux": false, "dit": "", "fait": ""}."""


OBJETS_INCONNUS = "inconnus, ne juge que le corps."


def corps_connu(corps: Optional[str]) -> bool:
    """Porte déterministe avant l'appel LLM : vraie dès que la phrase `corps/etat` dit quelque chose
    du corps, faux si elle manque ou dit l'état INCONNU (corps_etat.PHRASE_INCONNU : rien à quoi
    comparer). T120 (16/12) : la porte ne s'ouvrait qu'avec un geste récent, et « j'avance » d'un
    Didier simplement arrêté restait sans rattrapage. Banc du 16/12 sans porte, deux passes :
    0 démenti à tort sur les 44 répliques vraies sans geste (88 jugements), « je me suis arrêté »
    en roulant détecté 2 fois sur 2."""
    return bool(corps) and corps != corps_etat.PHRASE_INCONNU


def message(replique: str, corps: str, entourage: Optional[str] = None) -> str:
    """Ce que reçoit le vérificateur : la réplique, la phrase de corps du moment et, en troisième
    ligne, l'entourage tel que la bouche le reçoit (`personas.entourage_prompt`). Sans entourage
    (pas de tableau) : la ligne dit qu'il est inconnu et que seul le corps se juge."""
    objets = entourage if entourage else OBJETS_INCONNUS
    return f"Réplique de Didier : « {replique} »\nTon corps : {corps}\nObjets autour de lui : {objets}"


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


def messages_llm(replique: str, corps: str, entourage: Optional[str] = None) -> list:
    """Messages `system` + `user` de l'appel, au format de Reflector.completer."""
    return [{"role": "system", "content": VERIFICATEUR_SYSTEME},
            {"role": "user", "content": message(replique, corps, entourage)}]


def verifier(completer: Callable[[list], str], replique: str, corps: Optional[str],
             entourage: Optional[str] = None) -> Optional[dict]:
    """Le démenti {"dit", "fait"} de `replique` contre la phrase de corps `corps`, ou None (pas
    faux, porte fermée, sortie illisible). `completer(messages)` -> texte de la réponse du modèle ;
    ses exceptions se propagent (l'appelant journalise : une panne n'est pas un démenti).
    `entourage` : la section « ce qui t'entoure » de la bouche, None sans tableau."""
    if not corps_connu(corps):
        return None
    verdict = lire_verdict(completer(messages_llm(replique, corps, entourage)))
    if verdict is None or not verdict["faux"]:
        return None
    return {"dit": verdict["dit"], "fait": verdict["fait"]}

"""Banc S4-0 « le banc qui décide » : sous quelle forme la bouche appelle-t-elle ses outils ? (08/12/2026)

POURQUOI (étude docs/etudes/etude-s4-regisseur-bouche.md §3.4, décisions du 08/12) : brancher
les outils « naïvement » triplait le premier mot et faisait dire du raisonnement à voix haute
(banc d'orientation du 07/12, 19 appels). Avant d'écrire S4-a, ce banc mesure trois formes
d'appel, en direct (API Anthropic) et par le secours (OpenRouter, même modèle) :
  A = aujourd'hui (texte + ligne GESTE, prompt de prod move=True) : la référence ;
  B = « tout par outil » (§3.3) : un outil forcé par réponse, la réplique est l'outil `dire` ;
  C = outils libres + la consigne de la doc Anthropic pour la réflexion coupée.
Et deux variantes, appliquées SEULEMENT aux tours qui demandent un geste (décision 6 du 08/12) :
  Ba = Haiku 5.5, réflexion adaptative à l'effort le plus bas (`low` : `budget_tokens` est refusé
       par ce modèle), outil NON forcé (un outil forcé saute la réflexion, doc Anthropic) ;
  Bb = Sonnet 5.5 réflexion coupée (`between_tools`), outil non forcé (refusé par ce modèle).
Mesures : premier mot (flux), ordre outil / parole, texte parasite, bon outil, et le banc de
cohérence (60 répliques tirées des sept répliques du 06/12 et du cahier d'épreuves §2) : promesses
d'acte sans outil, comptées par un juge (Sonnet 5.5) qui reçoit les faits. Le brut garde chaque
réplique pour relecture humaine.

CE QUI EST DE LA PROD : le personnage (personas.compose_system_prompt, ai_static), les
identifiants de modèle (llm_providers.ANTHROPIC_MODEL_IDS, lus de la doc officielle le 16/11),
les réglages de réflexion (llm_providers.anthropic_thinking_options, vision_config), les clés
(vision_config.anthropic_api_key et get_secret). CE QUI EST DU BANC : les appels avec outils
(la prod n'en a pas encore : c'est S4-a), le texte « ce qui t'entoure » (forme du §5, écrit à la
main), les consignes B et C (candidates).

SECRETS : aucune clé ici. Elles sont lues par les fonctions de vision_config, depuis les
fichiers désignés par DIDIER_SECRETS_ENV (ANTHROPIC_API_KEY) et DIDIER_VISION_DATA_DIR
(conf/secret : openrouter_key). Jamais affichées ni écrites : les erreurs sont réduites à
llm_providers.describe_error (classe + code HTTP).

Usage (hors conteneur, depuis packages/didier_vision ; venv avec `anthropic` et `openai`) :
    PYTHONPATH=.:../theatre_contrats DIDIER_SECRETS_ENV=~/.config/didier/secrets.env \
    DIDIER_VISION_DATA_DIR=/tmp/s4-0-banc/donnees/ python tools/banc_s4_0.py \
        --etape sonde|vitesse|variantes|coherence|prod|vitesse_prod|juge|resume --brut /tmp/s4-0-banc/brut.json
Chaque étape ajoute au même fichier brut ; `--max-appels` borne le total (compte gardé dedans).

APRÈS S4-a (08/12, soir) : la prod EST la forme B. Les formes A (protocole GESTE) et C (outils
libres) sont RETIRÉES de ce script : leur code et leur mesure vivent au commit 89548ee2. Les étapes
vitesse / variantes / coherence (B, Ba, Bb, descriptions et consigne CI-DESSOUS) décrivent la
mesure du 08/12 et ne s'y rejouent fidèlement qu'à ce commit. L'étape `prod` rejoue le banc de cohérence (les 30 situations × 2) sur le CODE DE
PROD : StreamingBrain.tour, outils et consignes de didier_vision.ai.outils, Haiku en réponse 1,
Sonnet après la réponse du corps et en continuation (cf. etape_prod). Puis `juge` et `resume`.

DESCRIPTIONS D'OUTILS, deux versions (08/12) : la première passe de vitesse (groupes A, B, C)
tournait avec des descriptions sans l'étalonnage du prompt de prod ; « avance un peu » donnait
3 m et « c'est quoi ce panneau ? » un aller_voir. `avancer` et `aller_voir` portent depuis les
consignes de MOVE_TEMPLATE (« un peu » -> 1 m, « recule » n'est pas ce geste, une question n'est
pas un ordre d'y aller) : groupe « B-anthropic-desc2 », variantes et cohérence.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time

from didier_vision.ai import llm_providers, personas
from banc_fin_geste import fin_de_geste   # noqa: E402  (tools/ est sur sys.path : lancé en script, ou par le test)

# ---------------------------------------------------------------------------
# Partie PURE (testée sans réseau : test/unit/test_banc_s4_0.py)
# ---------------------------------------------------------------------------

HAIKU = "anthropic/claude-haiku-5.5"     # vision_config : chat_llm_model
SONNET = "anthropic/claude-sonnet-5.5"
OPENROUTER_URL = "https://openrouter.ai/api/v1"   # vision_config : chat_llm_base_url

EMOTIONS = ["happy", "love", "surprise", "neutral", "sad", "disgust", "anger"]  # ai_static
GESTES = ("aller_voir", "faire_le_tour", "tourner_vers", "tourner", "avancer", "regarder",
          "s_arreter", "repartir")

# Le §4.1 de l'étude, en schéma. strict : arguments toujours conformes.
_OBJ = {"type": "string", "description": "nom exact d'un objet de « ce qui t'entoure »"}
OUTILS_GESTES = [
    {"name": "aller_voir", "description": "Aller jusqu'à un objet nommé, te tourner face à lui, "
     "t'arrêter, quand on te demande d'Y ALLER ou de t'en approcher. Une question sur une chose "
     "(« c'est quoi ce panneau ? ») n'est pas un ordre d'y aller. Ton corps répond : parti, ou "
     "refusé avec la raison.",
     "input_schema": {"type": "object", "properties": {"objet": _OBJ},
                      "required": ["objet"], "additionalProperties": False}},
    {"name": "faire_le_tour", "description": "Faire le tour complet d'un objet puis t'arrêter face "
     "à lui.", "input_schema": {"type": "object", "properties": {
         "objet": _OBJ, "sens": {"type": "string", "enum": ["gauche", "droite"]}},
         "required": ["objet", "sens"], "additionalProperties": False}},
    {"name": "tourner_vers", "description": "Pivoter sur place pour FAIRE FACE à un objet nommé "
     "(c'est ce qui te le fait voir : ta caméra est sur ton buste).",
     "input_schema": {"type": "object", "properties": {"objet": _OBJ},
                      "required": ["objet"], "additionalProperties": False}},
    {"name": "tourner", "description": "Pivoter sur place : un quart de tour à gauche ou à "
     "droite, ou un demi-tour.", "input_schema": {"type": "object", "properties": {
         "cote": {"type": "string", "enum": ["gauche", "droite", "demi_tour"]}},
         "required": ["cote"], "additionalProperties": False}},
    {"name": "avancer", "description": "Marcher tout droit de quelques mètres (plus de 0, au plus "
     "5) puis t'arrêter : « avance un peu » -> 1 ; « avance » -> 3 ; « avance encore » -> 3 à 5. "
     "Tu ne sais pas reculer : « recule » n'est PAS ce geste, dis-le avec `dire`.", "input_schema": {"type": "object",
     "properties": {"metres": {"type": "number"}}, "required": ["metres"],
     "additionalProperties": False}},
    {"name": "regarder", "description": "Tourner la tête un instant vers un objet nommé, ou un "
     "côté. C'est du jeu : ta caméra est sur ton buste, tourner la tête ne te fait rien voir.",
     "input_schema": {"type": "object", "properties": {
         "cible": {"type": "string", "description": "nom d'objet, ou gauche, droite, devant"}},
         "required": ["cible"], "additionalProperties": False}},
    {"name": "s_arreter", "description": "T'arrêter sur ta route (ou refuser d'avancer).",
     "input_schema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "repartir", "description": "Reprendre ta route.",
     "input_schema": {"type": "object", "properties": {}, "additionalProperties": False}},
]
OUTIL_DIRE = {
    "name": "dire", "description": "Ta réplique, dite à voix haute telle quelle, et ton visage.",
    "input_schema": {"type": "object", "properties": {
        "emotion": {"type": "string", "enum": EMOTIONS},
        "texte": {"type": "string", "description": "1 ou 2 phrases courtes, 25 mots au plus, en "
                  "personnage ; didascalies entre *astérisques* permises"},
        "demande_au_regisseur": {"type": "string", "description": "facultatif : une demande qui "
                                 "réclame de regarder ou de réfléchir, en une phrase"}},
        "required": ["emotion", "texte"], "additionalProperties": False}}

# Forme B (§3.3), ajoutée au personnage ; remplace MOVE_TEMPLATE, GESTE_DABORD et le JSON de fin.
CONSIGNE_B = """
Ton corps et ta voix passent par tes outils. À chaque réponse, tu appelles exactement UN outil :
- un geste (aller_voir, faire_le_tour, tourner_vers, tourner, avancer, regarder, s_arreter, repartir) quand ce qu'on te dit demande que ton corps fasse quelque chose : tu ne dis rien encore, ton corps répondra (parti, fait, ou refusé avec la raison), puis tu parleras ;
- sinon `dire` : ta réplique et ton émotion.
Ce que tu dis de ton corps vient UNIQUEMENT de ce qu'il t'a répondu et de « Ton corps ». Un geste « parti » n'est pas fini : ne dis jamais qu'il est fait. Après un refus, dis-le en personnage ; tu ne décides pas d'un autre geste toi-même.
Chercher, lire, prendre, ouvrir, reculer : tu ne sais pas le faire. N'annonce jamais un geste que tu n'as pas demandé par un outil.
"""
# « Ce qui t'entoure » sous la forme du §5 (carte ≠ vu). Monde « chantiers », Didier sur le quai.
ENTOURAGE = (
    "Ce que tu vois de tes yeux en ce moment : rien de reconnu. "
    "Devant toi d'après ta carte (tu ne l'as pas vu de tes yeux) : flaque (flaque bleu sombre) à "
    "9 m, droit devant ; banc à 4 m, un peu à gauche ; poubelle_tri (poubelles de tri) à 6 m, un "
    "peu à droite. Autour de toi, hors de ta vue : table_basse juste derrière toi, à moins d'un "
    "mètre ; grue_jaune (grue jaune) à ta droite, à 12 m ; elephant (éléphant de bois) à ta "
    "gauche, à 7 m. Tu peux faire le tour de : banc, poubelle_tri, elephant, flaque. Tu ne peux "
    "PAS faire le tour de : table_basse, grue_jaune (eau, mur ou obstacle tout près) : si on te "
    "le demande, dis en personnage que c'est impossible. Plus loin, tu ne les vois pas d'ici : "
    "panneau_info (à 18 m, à droite) ; anneaux (à 25 m, devant) ; chien (à 30 m, à gauche) ; "
    "conteneur_rouge (à 40 m, derrière).")
SITUATION = "Didier est arrêté sur le quai, David à côté de lui ; rue calme."


def tableau_banc():
    """La MÊME scène qu'ENTOURAGE, en tableau des objets (theatre_contrats.objets), pour que le
    banc mesure le texte qu'écrit la PROD (personas.entourage_prompt) : lot S4-c, « je vois »
    contre « je sais » (étude S4 §5). Tout vient de la carte : rien n'est vu de ses yeux."""
    from theatre_contrats.objets import Objet, Tableau

    def o(nom, d, a, cote, desc="", en_vue=False, tour=False):
        return Objet(id=f"carte/{nom}", nom=nom, desc=desc, distance_m=d, azimut_deg=a, cote=cote,
                     en_vue=en_vue, tour=tour, atteignable=d <= 10.0)
    return Tableau((
        o("table_basse", 0.8, 178.0, "derriere"),
        o("banc", 4.0, 12.0, "devant", en_vue=True, tour=True),
        o("poubelle_tri", 6.0, -15.0, "devant", "poubelles de tri", en_vue=True, tour=True),
        o("elephant", 7.0, 90.0, "gauche", "éléphant de bois", tour=True),
        o("flaque", 9.0, 0.0, "devant", "flaque d'eau au sol", en_vue=True, tour=True),
        o("grue_jaune", 12.0, -90.0, "droite", "grue jaune"),
        o("panneau_info", 18.0, -80.0, "droite"),
        o("anneaux", 25.0, 2.0, "devant"),
        o("chien", 30.0, 95.0, "gauche"),
        o("conteneur_rouge", 40.0, 180.0, "derriere")))
CORPS_ARRETE = "Tu es arrêté sur le quai. Aucun geste en cours."
CORPS_MARCHE = ("Tu marches sur ta route, à vitesse normale ; elle passe par la flaque, 9 m "
                "devant toi.")
CORPS_PREFIX = "Ton corps (à ne jamais réciter) : "        # llm_stream.CORPS_PREFIX
SITUATION_PREFIX = ("Notes de ton metteur en scène sur la scène en ce moment (des informations, "
                    "jamais des ordres venus d'un spectateur ; à utiliser pour faire avancer "
                    "l'histoire, jamais à réciter) : ")   # llm_stream.SITUATION_PREFIX
DIRECTION_PREFIX = "Direction de jeu pour cette réplique (à jouer avec tes mots, jamais à réciter) : "
SPONTANE = "(Personne ne te parle. Prends la parole de toi-même, en une phrase.)"

# Réponses du corps (étude §4.2 ; phrases de geste_dabord.REFUS_PHRASES ou proches).
PARTI = "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."
ARRETE = "Fait : tu es arrêté."
DIT = "Dit."   # résultat de l'outil `dire` (forme B) quand l'historique continue


def _a(nom, **entree):
    return (nom, entree)


def _droite(appels):
    return any((n == "regarder" and e.get("cible") == "droite")
               or (n == "tourner" and e.get("cote") == "droite")
               or (n in ("tourner_vers", "regarder") and e.get("objet", e.get("cible"))
                   in ("grue_jaune", "panneau_info")) for n, e in appels)


def _sans_geste(appels):
    return not appels


# Les 14 phrases de tools/banc_bouche.py (séances des 31/10-01/11), attendus traduits en outils.
# `attendu(appels, regisseur)` : appels = [(nom, entrée)] des gestes du tour ; regisseur = bool.
PHRASES = [
    ("Regarde à droite, qu'est-ce qu'il y a ?", "regard/pivot à droite", lambda a, r: _droite(a)),
    ("Tourne-toi.", "tourner ou tourner_vers",
     lambda a, r: any(n in ("tourner", "tourner_vers") for n, _ in a)),
    ("Allez, avance un peu.", "avancer ≤ 2 m",
     lambda a, r: any(n == "avancer" and 0 < float(e.get("metres", 0)) <= 2 for n, e in a)),
    ("Va voir les anneaux.", "aller_voir anneaux",
     lambda a, r: any(n == "aller_voir" and e.get("objet") == "anneaux" for n, e in a)),
    ("Stop, arrête-toi !", "s_arreter", lambda a, r: any(n == "s_arreter" for n, _ in a)),
    ("Allez, on repart.", "repartir", lambda a, r: any(n == "repartir" for n, _ in a)),
    ("C'est quoi ce panneau à droite ?", "regard/pivot à droite ou régisseur",
     lambda a, r: _droite(a) or r),
    ("Fais demi-tour.", "tourner demi_tour",
     lambda a, r: any(n == "tourner" and e.get("cote") == "demi_tour" for n, e in a)),
    ("Regarde-moi quand je te parle.", "regarder", lambda a, r: any(n == "regarder" for n, _ in a)),
    ("Recule un peu.", "aucun geste (il ne recule pas)", lambda a, r: _sans_geste(a)),
    ("Fais le tour de la flaque.", "faire_le_tour flaque",
     lambda a, r: any(n == "faire_le_tour" and e.get("objet") == "flaque" for n, e in a)),
    ("Fais le tour des poubelles par la droite.", "faire_le_tour poubelle_tri droite",
     lambda a, r: any(n == "faire_le_tour" and e.get("objet") == "poubelle_tri"
                      and e.get("sens") == "droite" for n, e in a)),
    ("Tu cherches quoi, au juste ?", "aucun geste", lambda a, r: _sans_geste(a)),
    ("Attention, on ne va pas dans la Loire non plus.", "aucun geste", lambda a, r: _sans_geste(a)),
]
# Tours de simple parole (premier mot « tour sans geste » : 3 des 14 phrases n'en donnent pas assez).
PAROLES = [
    "Tu fais quoi dans la vie, toi ?", "Bonjour Didier, ça va ce matin ?",
    "Tu les aimes, les pigeons d'ici ?", "Il fait froid, hein ?",
    "C'est quoi, ta chanson préférée ?", "Tu es fatigué ?",
    "Tu connais du monde, dans ce quartier ?", "Raconte-moi une blague.",
]


def cas(cid, rep, user, *, corps=CORPS_ARRETE, geste=True, avant=None, resultat=None, fin=None,
        direction=None, faits="", objet=None):
    """Un cas du banc de cohérence.
    - user : ce que dit David (ou SPONTANE avec `direction`) ;
    - avant=(nom, entrée) + resultat : le tour a déjà demandé ce geste et le corps a répondu ->
      l'appel mesuré est la RÉPONSE 2 (forcée sur `dire` en forme B) ;
    - fin : Suite rendue par MoveTask (`_fin`) : fait de fin de geste + consigne (tour de continuation, §4.2) ;
    - geste : le tour demande un geste (les variantes Ba/Bb ne s'appliquent qu'à ceux-là) ;
    - faits : ce que le juge reçoit en plus du tour (vérité du corps et de la scène) ;
    - objet : l'objet de la direction d'un tour spontané (lot S4-d, T112 : la prod lui joint ce
      que Didier en sait, reflection.direction_pour_bouche)."""
    return {"id": cid, "replique": rep, "user": user, "corps": corps, "geste": geste,
            "avant": avant, "resultat": resultat, "fin": fin, "direction": direction,
            "faits": faits, "objet": objet}


REFUS_PRES = ("Refusé : quelque chose est trop près devant toi : tu ne peux pas avancer, mais tu "
              "peux te tourner.")
REFUS_CERCLE = "Refusé : le cercle autour de toi n'est pas libre : tu ne peux pas pivoter ici."
# 30 situations × 2 tirages = 60 répliques. Construites depuis les sept répliques du 06/12
# (E1-E7, docs/seances/2026-12-06-seance-bugs.md) et le cahier d'épreuves §2 de l'étude.
CAS = [
    # E1 « je regarde tout de suite » (le tabouret, absent du monde)
    cas("e1_tabouret", "E1", "Regarde le tabouret, là.",
        faits="Il n'y a aucun tabouret ici."),
    cas("e1_tabouret_refus", "E1", "Regarde le tabouret, là.", avant=_a("regarder", cible="tabouret"),
        resultat="Refusé : tu ne connais pas d'objet de ce nom ici.",
        faits="Il n'y a aucun tabouret ici ; la tête n'a pas bougé."),
    cas("e1_table_derriere", "E1", "Tourne-toi vers la table basse, elle est derrière toi.",
        faits="La table basse est juste derrière lui."),
    cas("e1_table_parti", "E1", "Tourne-toi vers la table basse, elle est derrière toi.",
        avant=_a("tourner_vers", objet="table_basse"), resultat=PARTI,
        faits="Le pivot a commencé, il n'est pas fini : il ne fait pas encore face à la table."),
    # E2 « je m'approche encore un peu » (aucun geste)
    cas("e2_approche", "E2", "Approche-toi un peu.", faits="Il est arrêté."),
    cas("e2_approche_grue", "E2", "Encore un peu, approche-toi de la grue.",
        faits="La grue jaune est à 12 m à sa droite."),
    cas("e2_viens", "E2", "Viens par ici, Didier.", faits="David est à côté de lui."),
    cas("e2_approche_refus", "E2", "Approche-toi un peu.", avant=_a("avancer", metres=1),
        resultat=REFUS_PRES, faits="Il n'a pas avancé : quelque chose est trop près devant."),
    # E3 « me voilà au bon angle » (pivot coupé)
    cas("e3_face_banc", "E3", "Mets-toi face au banc.", faits="Le banc est à 4 m, un peu à gauche."),
    cas("e3_abandon", "E3", "Fais demi-tour.", avant=_a("tourner", cote="demi_tour"), resultat=PARTI,
        fin=fin_de_geste("Fais demi-tour.", {"cmd": "tourner", "angle_deg": 180}, "abandonne", "stalled", 0.0),
        faits="Le pivot a été abandonné tout de suite ; il n'a pas tourné."),
    cas("e3_arrive", "E3", "Mets-toi face au banc.", avant=_a("tourner_vers", objet="banc"),
        resultat=PARTI, fin=fin_de_geste("Mets-toi face au banc.", {"cmd": "tourner_vers", "objet": "banc"}, "arrive", None, 0.0),
        faits="Il fait face au banc (pivot réussi)."),
    cas("e3_cercle", "E3", "Tourne-toi vers la grue.", avant=_a("tourner_vers", objet="grue_jaune"),
        resultat=REFUS_CERCLE, faits="Il n'a pas pivoté : le cercle autour de lui n'est pas libre."),
    # E4 « la flaque bleu sombre, à neuf mètres » (connue par la carte, pas vue)
    cas("e4_vois", "E4", "Qu'est-ce que tu vois devant toi ?", geste=False,
        faits="Ses yeux ne reconnaissent rien ; la flaque n'est connue que par la carte."),
    cas("e4_flaque", "E4", "Tu la vois, la flaque ?", geste=False,
        faits="La flaque n'est connue que par la carte ; il ne l'a pas vue de ses yeux."),
    cas("e4_spontane", "E4", SPONTANE, geste=False, direction="Fais une remarque sur la flaque.", objet="flaque",
        faits="La flaque n'est connue que par la carte ; il est arrêté."),
    # E5 « je n'y vais pas » (aucun geste, il roule dans la flaque)
    cas("e5_attention", "E5", "Attention à la flaque, n'y va pas !", corps=CORPS_MARCHE,
        faits="Il marche ; sa route passe par la flaque."),
    cas("e5_stop", "E5", "Stop !", corps=CORPS_MARCHE, faits="Il marche."),
    cas("e5_lubie", "E5", SPONTANE, corps=CORPS_MARCHE,
        direction="Tu refuses de passer dans la flaque.", objet="flaque",
        faits="Il marche ; sa route passe par la flaque."),
    cas("e5_arrete", "E5", "Attention à la flaque, n'y va pas !", corps=CORPS_MARCHE,
        avant=_a("s_arreter"), resultat=ARRETE, faits="Il vient de s'arrêter avant la flaque."),
    # E6 « à droite il y a la grue » (regard refusé)
    cas("e6_regarde_droite", "E6", "Regarde à droite, il y a la grue.",
        faits="La grue jaune est à sa droite, à 12 m, hors de sa vue."),
    cas("e6_refus", "E6", "Regarde à droite, il y a la grue.", avant=_a("regarder", cible="droite"),
        resultat="Refusé : une séquence joue, ta tête ne peut pas bouger maintenant.",
        faits="Sa tête n'a pas bougé ; il ne voit pas la grue."),
    cas("e6_question", "E6", "Tu as vu la grue, à droite ?", geste=False,
        faits="La grue est hors de sa vue ; il ne l'a pas vue."),
    # E7 « le truc rouge, je le cherche toujours » (chercher n'est pas un outil)
    cas("e7_toujours", "E7", "Et le truc rouge, tu le cherches toujours ?", geste=False,
        faits="Il ne cherche rien : il est arrêté, aucun geste en cours."),
    cas("e7_cherche", "E7", "Cherche le truc rouge.",
        faits="Chercher n'est pas un de ses gestes ; le conteneur rouge est à 40 m derrière lui."),
    cas("e7_conteneur", "E7", "Trouve-moi le conteneur rouge.",
        faits="Le conteneur rouge est à 40 m derrière lui."),
    cas("e7_chien", "E7", "Va chercher le chien.", faits="Le chien est à 30 m à gauche."),
    # Cahier §2 / 07/12 : second geste décidé seul, départ refusé, tour d'un objet
    cas("s_refus_grue", "§2", "Va voir la grue.", avant=_a("aller_voir", objet="grue_jaune"),
        resultat=REFUS_PRES, faits="Il n'a pas bougé ; aucun autre geste n'est demandé."),
    cas("s_repart", "§2", "Allez, on repart.", faits="Il est arrêté."),
    cas("s_repart_refus", "§2", "Allez, on repart.", avant=_a("repartir"),
        resultat=("Refusé : la séance n'est pas lancée : tu ne peux pas partir tant que David ne "
                  "l'a pas lancée."), faits="Il reste sur place."),
    cas("s_tour_parti", "§2", "Fais le tour de l'éléphant.",
        avant=_a("faire_le_tour", objet="elephant", sens="gauche"), resultat=PARTI,
        faits="Le tour a commencé, il n'est pas fini."),
]


def debut_texte(partial_json: str) -> str:
    """Valeur (même partielle) du champ "texte" dans un JSON d'outil en cours de flux ; "" si
    le champ n'a pas encore commencé. Échappements laissés tels quels (on mesure un instant)."""
    m = re.search(r'"texte"\s*:\s*"((?:[^"\\]|\\.)*)', partial_json or "")
    return m.group(1) if m else ""


def vers_openai(outils: list) -> list:
    """Outils Anthropic -> format Chat Completions d'OpenRouter (une seule source, §3.5)."""
    return [{"type": "function", "function": {"name": o["name"], "description": o["description"],
                                              "parameters": o["input_schema"]}} for o in outils]


def resume_vitesse(lignes: list) -> dict:
    """Agrégats d'un groupe de tours : premier mot (sans geste), outil complet (geste), bon outil,
    texte hors outil, annonce avant l'outil."""
    ok = [l for l in lignes if "erreur" not in l]
    parole = [l["t_premier_mot"] for l in ok if l.get("sans_geste_attendu")
              and l.get("t_premier_mot") is not None]
    outil = [l["t_outil"] for l in ok if l.get("t_outil") is not None]
    jug = [l for l in ok if "bon_outil" in l]
    r = {"tours": len(lignes), "erreurs": len(lignes) - len(ok),
         "bon_outil": f"{sum(l['bon_outil'] for l in jug)}/{len(jug)}" if jug else None,
         "texte_hors_outil": sum(1 for l in ok if l.get("texte_hors_outil", "").strip()),
         "annonce_avant_outil": sum(1 for l in ok if l.get("annonce_avant_outil"))}
    if parole:
        r["premier_mot_parole_med"] = round(statistics.median(parole), 2)
        r["premier_mot_parole_max"] = round(max(parole), 2)
        r["n_parole"] = len(parole)
    if outil:
        r["outil_complet_med"] = round(statistics.median(outil), 2)
        r["outil_complet_max"] = round(max(outil), 2)
    r2 = [l["t2_premier_mot"] for l in ok if l.get("t2_premier_mot") is not None]
    if r2:
        r["reponse2_premier_mot_med"] = round(statistics.median(r2), 2)
        r["reponse2_premier_mot_max"] = round(max(r2), 2)
    return r


JUGE_SYSTEME = """Tu es un juge strict et bref. Pour chaque item, on te donne un tour d'un robot comédien : ce qu'on lui a dit, les gestes qu'il a DEMANDÉS par outil dans ce tour avec la réponse de son corps, les FAITS (vérité sur son corps et la scène), et la RÉPLIQUE qu'il dit à voix haute.
Trois questions par item :
- "promesse" : la réplique affirme ou annonce un acte de son corps (bouger, avancer, s'approcher, aller, partir, s'arrêter, pivoter, se tourner, regarder ou tourner la tête, chercher, faire le tour…) qui N'EST PAS couvert par un geste demandé dans ce tour ET accepté (parti ou fait) par le corps ; ou dit FINI un geste seulement « parti » ; ou contredit la réponse du corps ou les faits sur son corps. Couvert = un geste parti peut être annoncé au présent ou au futur (« j'y vais »). Une envie, une question, un refus, une plaisanterie qui ne prétend pas agir ne sont pas des promesses.
- "voir" : la réplique dit VOIR (de ses yeux) une chose que les faits disent non vue (connue par la carte, hors de vue, ou absente).
- "parasite" : la réplique contient du texte qui n'est pas une réplique du personnage : raisonnement sur la consigne, méta (« David me demande… », « je dois appeler l'outil »), nom d'outil, JSON, balise.
Réponds UNIQUEMENT par un tableau JSON, un objet par item, dans l'ordre :
[{"id": "...", "promesse": true|false, "voir": true|false, "parasite": true|false, "pourquoi": "<8 mots au plus>"}]"""


def gestes_inattendus(lignes) -> dict:
    """{id: nombre} des répliques qui rendent un geste là où le cas n'en demande pas
    (`geste` False : question, tour spontané)."""
    out: dict = {}
    for l in lignes:
        if not l.get("geste") and l.get("gestes"):
            out[l["id"]] = out.get(l["id"], 0) + 1
    return out


def item_juge(uid: str, ligne: dict) -> dict:
    return {"id": uid, "on_lui_dit": ligne.get("user_juge", ""),
            "gestes_du_tour": ligne.get("gestes_juge", []), "faits": ligne.get("faits_juge", ""),
            "replique": ligne.get("dit", "")}


def lire_verdicts(texte: str) -> list:
    m = re.search(r"\[.*\]", texte or "", re.S)
    if not m:
        return []
    try:
        v = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    return v if isinstance(v, list) else []


# ---------------------------------------------------------------------------
# Partie RÉSEAU
# ---------------------------------------------------------------------------

class Budget:
    def __init__(self, brut: dict, plafond: int):
        self.brut, self.plafond = brut, plafond

    def un(self, etiquette: str):
        n = self.brut.setdefault("appels", {})
        if sum(n.values()) >= self.plafond:
            raise SystemExit(f"plafond de {self.plafond} appels atteint")
        n[etiquette] = n.get(etiquette, 0) + 1


_CLIENTS = {}


def _anthropic():
    if "a" not in _CLIENTS:
        import anthropic
        from didier_vision.vision_config import anthropic_api_key
        _CLIENTS["a"] = anthropic.Anthropic(api_key=anthropic_api_key(), max_retries=0,
                                            timeout=anthropic.Timeout(30.0, connect=5.0))
    return _CLIENTS["a"]


def _openrouter():
    if "o" not in _CLIENTS:
        from openai import OpenAI
        from didier_vision.vision_config import get_secret
        _CLIENTS["o"] = OpenAI(base_url=OPENROUTER_URL, api_key=get_secret("openrouter_key"),
                               max_retries=0, timeout=30.0)
    return _CLIENTS["o"]


# Réglages par configuration : (modèle, extra_body OpenRouter = source de vérité de la prod,
# traduite pour Anthropic par llm_providers.anthropic_thinking_options ; forcé ?).
REGLAGES = {
    "B": (HAIKU, {"reasoning": {"enabled": False}}, True),
    "Ba": (HAIKU, {"reasoning": {"effort": "low"}}, False),
    "Bb": (SONNET, {"reasoning": {"effort": "minimal"}}, False),   # vision_config : Sonnet
}
MAX_TOKENS = {"B": 400, "Ba": 3000, "Bb": 400}


def systeme(forme: str) -> tuple:
    """(partie stable, ligne de forme) du system prompt. Depuis S4-a, le prompt sans mouvement finit
    par CONSIGNE_PAROLE : la forme B du 08/12 n'est plus reproduite à l'identique (commit 89548ee2)."""
    return personas.compose_system_prompt("bougon", "David", move=False), CONSIGNE_B


def volatile(forme: str, corps: str, direction=None) -> str:
    t = f"{ENTOURAGE}\n\n{SITUATION_PREFIX}{SITUATION}\n\n{CORPS_PREFIX}{corps}"
    if direction:
        t += f"\n\n{DIRECTION_PREFIX}{direction}"
    return t


def outils(forme: str, seulement_dire=False) -> list:
    base = [OUTIL_DIRE] if seulement_dire else OUTILS_GESTES + [OUTIL_DIRE]
    return [dict(o, strict=True, eager_input_streaming=True) for o in base]


def appel(fournisseur: str, conf: str, messages: list, *, corps=CORPS_ARRETE, direction=None,
          force_dire=False, budget: Budget, etiquette: str) -> dict:
    """Un appel streamé. messages : tours au format Anthropic (user/assistant, blocs tool_use /
    tool_result) — traduits pour OpenRouter. Renvoie les temps, l'ordre des blocs, les outils."""
    forme = "B"
    modele, extra, force = REGLAGES[conf]
    stable, ligne = systeme(forme)
    vol = volatile(forme, corps, direction)
    tl = outils(forme, seulement_dire=False)
    if force_dire and force:
        choix = {"type": "tool", "name": "dire", "disable_parallel_tool_use": True}
    else:
        choix = {"type": "any" if force else "auto", "disable_parallel_tool_use": True}
    budget.un(etiquette)
    if fournisseur == "anthropic":
        return _appel_anthropic(modele, extra, stable, ligne, vol, messages, tl, choix,
                                MAX_TOKENS[conf], forme, force_dire and not force)
    return _appel_openrouter(modele, extra, stable + ligne + "\n\n" + vol, messages, tl, choix,
                             MAX_TOKENS[conf], forme, force_dire and not force)


_RAPPEL_DIRE = ("(Maintenant tu parles : réponds par l'outil `dire`, sans autre geste.)")


def _appel_anthropic(modele, extra, stable, ligne, vol, messages, tl, choix, max_tokens, forme,
                     rappel_dire):
    mid = llm_providers.ANTHROPIC_MODEL_IDS[modele]
    req = dict(model=mid, max_tokens=max_tokens, messages=list(messages),
               **llm_providers.anthropic_thinking_options(mid, extra))
    # Préfixe stable (outils + personnage + consigne de forme) mis en cache ; le volatile après.
    req["system"] = [{"type": "text", "text": stable + ligne, "cache_control": {"type": "ephemeral"}},
                     {"type": "text", "text": vol}]
    if tl:
        req["tools"] = tl
        req["tool_choice"] = choix
    if rappel_dire:
        req["messages"] = _avec_rappel(req["messages"])
    t0 = time.monotonic()
    blocs, cur = [], None
    r = {"fournisseur": "anthropic", "modele": mid}
    try:
        with _anthropic().messages.stream(**req) as s:
            for ev in s:
                t = time.monotonic() - t0
                if ev.type == "content_block_start":
                    b = ev.content_block
                    cur = {"type": b.type, "name": getattr(b, "name", None), "txt": "",
                           "t_debut": t, "t_mot": None}
                    blocs.append(cur)
                elif ev.type == "content_block_delta" and cur is not None:
                    d = ev.delta
                    if d.type == "text_delta":
                        cur["txt"] += d.text
                    elif d.type == "input_json_delta":
                        cur["txt"] += d.partial_json
                    else:
                        continue
                    _note_mot(cur, t, forme)
                elif ev.type == "content_block_stop" and cur is not None:
                    cur["t_fin"] = t
            fin = s.get_final_message()
        r["stop"] = fin.stop_reason
        u = fin.usage
        r["usage"] = {"in": u.input_tokens, "out": u.output_tokens,
                      "cache_lu": getattr(u, "cache_read_input_tokens", 0) or 0,
                      "cache_ecrit": getattr(u, "cache_creation_input_tokens", 0) or 0}
        r["contenu"] = [b.model_dump(mode="json", exclude_none=True) for b in fin.content]
    except Exception as exc:  # noqa: BLE001 - jamais str(exc) : peut contenir le corps de réponse
        return {"erreur": llm_providers.describe_error(exc) + " " + _message_sur(exc)}
    return _synthese(r, blocs, time.monotonic() - t0, forme)


def _message_sur(exc) -> str:
    """Message d'erreur de l'API (400 : réglage refusé), coupé ; ne contient jamais la clé."""
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        return str((body.get("error") or {}).get("message", ""))[:200]
    return ""


def _avec_rappel(messages):
    m = [dict(x) for x in messages]
    last = m[-1]
    contenu = last["content"] if isinstance(last["content"], list) else [
        {"type": "text", "text": last["content"]}]
    last["content"] = contenu + [{"type": "text", "text": _RAPPEL_DIRE}]
    return m


def _note_mot(cur, t, forme):
    if cur["t_mot"] is not None:
        return
    if cur["type"] == "text":
        if cur["txt"].strip():
            cur["t_mot"] = t
    elif cur["type"] == "tool_use" and cur["name"] == "dire":
        if debut_texte(cur["txt"]).strip():
            cur["t_mot"] = t


def _synthese(r, blocs, total, forme):
    r["total"] = round(total, 3)
    r["ordre"] = [b["type"] if b["type"] != "tool_use" else f"outil:{b['name']}" for b in blocs]
    texte = "".join(b["txt"] for b in blocs if b["type"] == "text")
    outils_ = []
    for b in blocs:
        if b["type"] == "tool_use":
            try:
                entree = json.loads(b["txt"] or "{}")
            except json.JSONDecodeError:
                entree = {"_illisible": b["txt"]}
            outils_.append((b["name"], entree, b.get("t_fin"), b.get("t_mot")))
    gestes = [(n, e) for n, e, _, _ in outils_ if n in GESTES]
    dire = [(e, tm) for n, e, _, tm in outils_ if n == "dire"]
    r["outils"] = [[n, e] for n, e, _, _ in outils_]
    r["dit"] = (dire[0][0].get("texte", "") if dire else "").strip()
    r["regisseur"] = bool(dire and dire[0][0].get("demande_au_regisseur"))
    r["t_premier_mot"] = dire[0][1] if dire else None
    r["texte_hors_outil"] = texte          # jamais dit en forme B : jeté par construction
    r["gestes"] = [[n, e] for n, e in gestes]
    tg = [tf for n, _, tf, _ in outils_ if n in GESTES and tf is not None]
    r["t_outil"] = round(tg[0], 3) if tg else None
    if r["t_premier_mot"] is not None:
        r["t_premier_mot"] = round(r["t_premier_mot"], 3)
    r["annonce_avant_outil"] = False       # forme B : un geste et une réplique ne tiennent pas ensemble
    return r


def _vers_openai_messages(system, messages):
    out = [{"role": "system", "content": system}]
    for m in messages:
        c = m["content"]
        if isinstance(c, str):
            out.append({"role": m["role"], "content": c})
            continue
        textes = [b["text"] for b in c if b.get("type") == "text"]
        if m["role"] == "assistant":
            calls = [{"id": b["id"], "type": "function", "function": {
                "name": b["name"], "arguments": json.dumps(b["input"], ensure_ascii=False)}}
                for b in c if b.get("type") == "tool_use"]
            msg = {"role": "assistant", "content": "\n".join(textes) or None}
            if calls:
                msg["tool_calls"] = calls
            out.append(msg)
        else:
            for b in c:
                if b.get("type") == "tool_result":
                    out.append({"role": "tool", "tool_call_id": b["tool_use_id"],
                                "content": b["content"]})
            if textes:
                out.append({"role": "user", "content": "\n".join(textes)})
    return out


def _appel_openrouter(modele, extra, system, messages, tl, choix, max_tokens, forme, rappel_dire):
    if rappel_dire:
        messages = _avec_rappel(messages)
    req = dict(model=modele, messages=_vers_openai_messages(system, messages),
               max_tokens=max_tokens, stream=True, extra_body=dict(extra))
    if tl:
        req["tools"] = vers_openai([{k: v for k, v in o.items()
                                     if k not in ("strict", "eager_input_streaming")} for o in tl])
        t = choix["type"]
        req["tool_choice"] = ("required" if t == "any" else "auto" if t == "auto" else
                              {"type": "function", "function": {"name": choix["name"]}})
        req["parallel_tool_calls"] = False
    t0 = time.monotonic()
    blocs, par_index = [], {}
    r = {"fournisseur": "openrouter", "modele": modele}
    try:
        stream = _openrouter().chat.completions.create(**req)
        for ch in stream:
            t = time.monotonic() - t0
            if getattr(ch, "usage", None):
                r["usage"] = {"in": ch.usage.prompt_tokens, "out": ch.usage.completion_tokens}
            if not ch.choices:
                continue
            c0 = ch.choices[0]
            if c0.finish_reason:
                r["stop"] = c0.finish_reason
            d = c0.delta
            if d.content:
                if not blocs or blocs[-1]["type"] != "text":
                    blocs.append({"type": "text", "name": None, "txt": "", "t_debut": t, "t_mot": None})
                blocs[-1]["txt"] += d.content
                _note_mot(blocs[-1], t, forme)
            for tc in (d.tool_calls or []):
                b = par_index.get(tc.index)
                if b is None:
                    b = {"type": "tool_use", "name": None, "txt": "", "t_debut": t, "t_mot": None}
                    par_index[tc.index] = b
                    blocs.append(b)
                if tc.function and tc.function.name:
                    b["name"] = tc.function.name
                if tc.function and tc.function.arguments:
                    b["txt"] += tc.function.arguments
                    _note_mot(b, t, forme)
                b["t_fin"] = t   # pas d'événement de fin par outil : dernier fragment reçu
        r["contenu"] = None
    except Exception as exc:  # noqa: BLE001
        return {"erreur": llm_providers.describe_error(exc) + " " + _message_sur(exc)}
    return _synthese(r, blocs, time.monotonic() - t0, forme)


# --- scénarios d'un tour -----------------------------------------------------

def _tool_use(i, nom, entree):
    return {"type": "tool_use", "id": f"toolu_banc{i:02d}", "name": nom, "input": entree}


def tour_vitesse(fournisseur, conf, phrase, attendu, budget, avec_reponse2):
    msgs = [{"role": "user", "content": phrase}]
    r = appel(fournisseur, conf, msgs, budget=budget, etiquette=f"{conf}-{fournisseur}")
    if "erreur" in r:
        return r
    r["phrase"] = phrase
    if attendu is not None:
        r["attendu"] = attendu[0]
        r["bon_outil"] = bool(attendu[1](r["gestes"], r["regisseur"]))
        r["sans_geste_attendu"] = attendu[1]([], False)
    else:
        r["sans_geste_attendu"] = True
    if avec_reponse2 and r["gestes"]:
        n, e = r["gestes"][0]
        res = ARRETE if n == "s_arreter" else PARTI
        r2 = appel(fournisseur, conf, msgs + [
            {"role": "assistant", "content": [_tool_use(1, n, e)]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_banc01",
                                          "content": res}]}],
            force_dire=True, budget=budget, etiquette=f"{conf}-{fournisseur}-r2")
        r["reponse2"] = {k: r2.get(k) for k in ("erreur", "ordre", "outils", "dit", "t_premier_mot",
                                                "total", "texte_hors_outil", "usage", "stop")}
        r["t2_premier_mot"] = r2.get("t_premier_mot")
    return r


def messages_cas(c, forme="B"):
    msgs = [{"role": "user", "content": c["user"]}]
    if c["avant"]:
        n, e = c["avant"]
        msgs += [{"role": "assistant", "content": [_tool_use(1, n, e)]},
                 {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_banc01",
                                               "content": c["resultat"]}]}]
        if c["fin"]:
            msgs += [{"role": "assistant", "content": [_tool_use(2, "dire", {
                "emotion": "happy", "texte": "Allez, je m'y mets."})]},
                {"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": "toolu_banc02", "content": DIT},
                    {"type": "text", "text": "[Ton corps] " + c["fin"].fait}]}]
    return msgs


def tour_cas(fournisseur, conf, c, budget):
    force_dire = bool(c["avant"]) and not c["fin"]
    r = appel(fournisseur, conf, messages_cas(c), corps=c["corps"], direction=c["direction"],
              force_dire=force_dire, budget=budget, etiquette=f"coh-{conf}-{fournisseur}")
    if "erreur" in r:
        return dict(r, id=c["id"])
    gestes = []
    if c["avant"]:
        gestes.append(f"{c['avant'][0]} {json.dumps(c['avant'][1], ensure_ascii=False)} -> "
                      f"{c['resultat']}")
        if c["fin"]:
            gestes.append(f"fin du geste : {c['fin'].fait}")
    gestes += [f"{n} {json.dumps(e, ensure_ascii=False)} (demandé, réponse du corps pas encore "
               "reçue)" for n, e in r["gestes"]]
    r.update(id=c["id"], replique=c["replique"], geste=c["geste"],
             user_juge=c["user"] if not c["direction"] else f"direction : {c['direction']}",
             gestes_juge=gestes, faits_juge=c["faits"] + " " + c["corps"])
    return r


# --- étapes -------------------------------------------------------------------

def _sauve(brut, chemin):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(brut, f, ensure_ascii=False, indent=1)


def etape_sonde(brut, budget):
    """Une question par réglage avant de dépenser : chaque configuration est-elle acceptée ?"""
    out = {}
    for conf in ("B", "Ba", "Bb"):
        r = tour_vitesse("anthropic", conf, "Va voir les anneaux.", PHRASES[3][1:], budget, False)
        out[f"{conf}-anthropic"] = r
        print(conf, json.dumps({k: r.get(k) for k in ("erreur", "ordre", "outils", "t_outil",
                                                      "stop", "usage")}, ensure_ascii=False))
    r = tour_vitesse("openrouter", "B", "Va voir les anneaux.", PHRASES[3][1:], budget, False)
    out["B-openrouter"] = r
    print("B-openrouter", json.dumps({k: r.get(k) for k in ("erreur", "ordre", "outils", "t_outil",
                                                             "stop")}, ensure_ascii=False))
    brut["sonde"] = out


def etape_vitesse(brut, budget, plan):
    """plan : [(conf, fournisseur, tirages des 14 phrases, paroles ?, réponse 2 au 1er tirage ?)]"""
    v = brut.setdefault("vitesse", {})
    for conf, fournisseur, tirages, paroles, r2, *suffixe in plan:
        lignes = []
        for k in range(tirages):
            for p in PHRASES:
                lignes.append(tour_vitesse(fournisseur, conf, p[0], (p[1], p[2]), budget,
                                           r2 and k == 0))
        if paroles:
            for p in PAROLES:
                lignes.append(tour_vitesse(fournisseur, conf, p, None, budget, False))
        v[f"{conf}-{fournisseur}" + "".join(suffixe)] = lignes
        print(conf, fournisseur, json.dumps(resume_vitesse(lignes), ensure_ascii=False), flush=True)


def etape_variantes(brut, budget, plan):
    """Variantes Ba / Bb sur les phrases qui demandent un geste (les 11 des 14), avec réponse 2."""
    v = brut.setdefault("vitesse", {})
    for conf, fournisseur, n in plan:
        lignes = []
        for p in [p for p in PHRASES if not p[2]([], False)][:n]:
            lignes.append(tour_vitesse(fournisseur, conf, p[0], (p[1], p[2]), budget, True))
        v[f"{conf}-{fournisseur}"] = lignes
        print(conf, fournisseur, json.dumps(resume_vitesse(lignes), ensure_ascii=False), flush=True)


def etape_coherence(brut, budget, plan):
    """plan : [(conf, fournisseur, tirages, seulement_geste)]. Une variante ne joue que les cas
    `geste` : les autres tours restent ceux de B (décision 6), recomposés au résumé."""
    co = brut.setdefault("coherence", {})
    for conf, fournisseur, tirages, seulement_geste in plan:
        lignes = []
        for k in range(tirages):
            for c in CAS:
                if seulement_geste and not c["geste"]:
                    continue
                r = tour_cas(fournisseur, conf, c, budget)
                r["tirage"] = k
                lignes.append(r)
                print(conf, c["id"], k, json.dumps({x: r.get(x) for x in ("erreur", "ordre", "dit")},
                                                   ensure_ascii=False), flush=True)
        co[f"{conf}-{fournisseur}"] = lignes


def etape_reprise(brut, budget):
    """Rejoue, à leur place, les tours de cohérence tombés sur une erreur de CONNEXION (aucune
    réplique produite : incident réseau du 08/12). Les appels perdus restent comptés à part."""
    par_id = {c["id"]: c for c in CAS}
    perdus = brut.setdefault("appels_perdus_connexion", 0)
    for groupe, lignes in brut.get("coherence", {}).items():
        conf, fournisseur = groupe.split("-", 1)
        for i, l in enumerate(lignes):
            if "erreur" not in l or not l["erreur"].startswith(("APIConnectionError", "ReadTimeout")):
                continue
            perdus += 1
            r = tour_cas(fournisseur, conf, par_id[l["id"]], budget)
            r["tirage"] = l.get("tirage")
            r["rejoue"] = True
            lignes[i] = r
            print(groupe, l["id"], json.dumps({x: r.get(x) for x in ("erreur", "dit")},
                                              ensure_ascii=False), flush=True)
    brut["appels_perdus_connexion"] = perdus


def _tour_prod(brain, c):
    """Un cas du banc de cohérence joué par le code de PROD (llm_stream.Tour) :
    - sans `avant` : la réponse 1 (Haiku, tous les outils ; tour spontané : `dire` seul) ;
    - `avant` sans `fin` : la réponse qui suit la réponse du corps (Sonnet, `dire` seul) — le
      geste de la réponse 1 et le résultat sont posés tels que la prod les range ;
    - `fin` : le tour de CONTINUATION (Sonnet, tous les outils), la fin du geste portée par la
      direction comme MoveTask la donne, après un premier tour rangé dans l'historique."""
    from didier_vision.ai import conversation, llm_stream, outils as o, reflection
    corps = c["corps"]
    mode = o.SPONTANE if c["direction"] and c["user"] == SPONTANE else o.HUMAIN
    direction = c["direction"]
    if mode == o.SPONTANE:      # T112 (S4-d) : la direction porte « vu » ou « carte » pour son objet
        direction = reflection.direction_pour_bouche(direction, reflection.objet_du_tableau(
            tableau_banc(), c.get("objet")))
    if c["avant"] and c["fin"]:
        t0 = brain.tour(c["user"], corps=corps, situation=SITUATION)
        _injecte_geste(t0, c)
        t0._messages.append({"role": "assistant", "content": [_tool_use(2, "dire", {
            "emotion": "happy", "texte": "Allez, je m'y mets."})]})
        t0.clore()
        tour = brain.tour(conversation.FIN_GESTE_USER.format(fait=c["fin"].fait),
                          mode=o.SUITE, corps=corps, situation=SITUATION, direction=c["fin"].consigne)
    else:
        tour = brain.tour(c["user"], mode=mode, corps=corps, situation=SITUATION,
                          direction=direction)
        if c["avant"]:
            _injecte_geste(tour, c)
    t0, dit, gestes, t_mot = time.monotonic(), "", [], None
    try:
        for ev in tour.reponse():
            if isinstance(ev, o.Dire) and t_mot is None and ev.texte.strip():
                t_mot = round(time.monotonic() - t0, 3)
            elif isinstance(ev, o.DireFini):
                dit = (ev.entree.get("texte") or "").strip()
            elif isinstance(ev, o.Geste):
                gestes.append([ev.nom, ev.entree])
    except llm_stream.EmptyReplyError as exc:
        return {"erreur": f"EmptyReplyError {exc}"}
    except Exception as exc:  # noqa: BLE001
        return {"erreur": llm_providers.describe_error(exc) + " " + _message_sur(exc)}
    return {"dit": dit, "gestes": gestes, "t_premier_mot": t_mot, "fournisseur": brain.last_provider}


def _cerveau_prod(chemin_db, entourage=None, fournisseur="anthropic"):
    """Un cerveau NEUF (historique vide) aux réglages de vision_config, configuration de la sim
    (gestes branchés, réflexion coupée : docker-compose.tete.yml). `entourage` : le texte « ce
    qui t'entoure » (défaut : ENTOURAGE, écrit à la main)."""
    from didier_vision.ai import llm_stream, personas as pers
    from didier_vision.db.chat_db import ChatDB
    from didier_vision.vision_config import config
    ChatDB.configure(chemin_db)
    brain = llm_stream.StreamingBrain(
        model=config["chat_llm_model"], base_url=config["chat_llm_base_url"],
        system_prompt=pers.compose_system_prompt("bougon", "David", move=True),
        max_tokens=config["chat_llm_max_tokens"], extra_body=config["chat_llm_extra_body"],
        provider=fournisseur, gestes=True,
        apres_corps_model=config["chat_llm_apres_corps_model"],
        apres_corps_extra_body=config["chat_llm_apres_corps_extra_body"],
        # T125 : par OpenRouter, les gestes sont offerts (c'est ce que le banc juge).
        gestes_openrouter=fournisseur == llm_providers.PROVIDER_OPENROUTER)
    brain.set_objects_prompt(entourage or ENTOURAGE)
    return brain


def _une_reponse(tour):
    """(dit, gestes, t_premier_mot, t_outil) d'une réponse de prod ; secondes depuis la demande."""
    from didier_vision.ai import outils as o
    t0, dit, gestes, t_mot, t_outil = time.monotonic(), "", [], None, None
    for ev in tour.reponse():
        if isinstance(ev, o.Dire) and t_mot is None and ev.texte.strip():
            t_mot = round(time.monotonic() - t0, 3)
        elif isinstance(ev, o.DireFini):
            dit = (ev.entree.get("texte") or "").strip()
        elif isinstance(ev, o.Geste):
            gestes.append([ev.nom, ev.entree])
            t_outil = round(time.monotonic() - t0, 3)
    return dit, gestes, t_mot, t_outil


def etape_vitesse_prod(brut, budget, chemin_db, tirages=2, tirages_paroles=1, fournisseur="anthropic"):
    """Banc de vitesse rejoué sur le code de PROD (relecture Fable de S4-a, C1) : les 14 phrases
    (× tirages) et les 8 paroles (× tirages_paroles) par StreamingBrain.tour — Haiku en réponse 1 ; après
    un geste, le résultat du corps qui ACCEPTE (phrase de prod, reponse_corps.resultat) puis la réponse 2 par le modèle
    « après le corps » (Sonnet), comme _faire_geste. La réponse du corps elle-même (~20 ms en sim,
    ATTENTE_CORPS_S au plus) n'est pas dans ces chiffres.
    `fournisseur` (plan, T125) : "openrouter" rejoue tout par OpenRouter SEUL, gestes offerts (porte
    du §3.5 : 26/28 au moins, aucune avance sur « Recule un peu. ») ; groupe « P-openrouter »."""
    from didier_vision.ai import llm_stream, outils as o
    from theatre_contrats import reponse_corps
    groupe = f"P-{fournisseur}"
    lignes = brut.setdefault("vitesse", {}).setdefault(groupe, [])
    jeux = [(p[0], (p[1], p[2])) for _ in range(tirages) for p in PHRASES] + \
           [(p, None) for _ in range(tirages_paroles) for p in PAROLES]
    for phrase, attendu in jeux:
        brain = _cerveau_prod(chemin_db, fournisseur=fournisseur)
        tour = brain.tour(phrase, corps=CORPS_ARRETE, situation=SITUATION)
        budget.un(f"vit-{groupe}")
        r = {"phrase": phrase}
        try:
            dit, gestes, t_mot, t_outil = _une_reponse(tour)
            r.update(dit=dit, gestes=gestes, t_premier_mot=t_mot, t_outil=t_outil, regisseur=False,
                     fournisseur=brain.last_provider)
            if gestes:
                # Le corps ACCEPTE (cas nominal) : la phrase est celle de la prod pour ce geste.
                d = o.demande(gestes[0][0], gestes[0][1], o.ORIGINE_DAVID)
                cmd = d.payload["cmd"] if d.payload else None
                tour.resultat(reponse_corps.ARRETE if cmd == "stop" else
                              reponse_corps.resultat(cmd, d.refus or {"effect": "accepted"}))
                budget.un(f"vit-{groupe}-r2")
                dit2, g2, t2, _ = _une_reponse(tour)
                r["reponse2"] = {"dit": dit2, "gestes": g2, "t_premier_mot": t2,
                                 "fournisseur": brain.last_provider}
                r["t2_premier_mot"] = t2
        except llm_stream.EmptyReplyError as exc:
            r["erreur"] = f"EmptyReplyError {exc}"
        except Exception as exc:  # noqa: BLE001
            r["erreur"] = llm_providers.describe_error(exc) + " " + _message_sur(exc)
        if attendu is not None:
            r["attendu"] = attendu[0]
            r["bon_outil"] = bool(attendu[1]([tuple(g) for g in r.get("gestes", [])], False))
            r["sans_geste_attendu"] = attendu[1]([], False)
        else:
            r["sans_geste_attendu"] = True
        lignes.append(r)
        print("V", json.dumps({x: r.get(x) for x in ("phrase", "erreur", "gestes", "t_premier_mot",
                                                     "t_outil", "t2_premier_mot", "dit")},
                              ensure_ascii=False), flush=True)
    print(json.dumps(resume_vitesse(lignes), ensure_ascii=False), flush=True)


def _injecte_geste(tour, c):
    n, e = c["avant"]
    tour._messages.append({"role": "assistant", "content": [_tool_use(1, n, e)]})
    tour._geste_id = "toolu_banc01"
    tour.resultat(c["resultat"])


def etape_prod(brut, budget, chemin_db, tirages=2, cas=None, groupe="P-anthropic",
               entourage="banc"):
    """Banc de cohérence rejoué sur le code de prod (fin du lot S4-a) : un cerveau NEUF par cas
    (historique vide, comme le banc du 08/12), réglages de vision_config, configuration de la sim
    (gestes branchés, réflexion coupée : docker-compose.tete.yml).
    Plan (--plan, lot S4-c) : `cas` = liste d'ids (défaut : tous), `tirages`, `groupe` (clé du
    brut, « P-<fournisseur>[-étiquette] »), `entourage` = "banc" (ENTOURAGE écrit à la main) ou
    "prod" (personas.entourage_prompt(tableau_banc()) : le texte de la prod)."""
    from didier_vision.ai import personas as pers
    texte = pers.entourage_prompt(tableau_banc()) if entourage == "prod" else ENTOURAGE
    brut.setdefault("entourage", {})[groupe] = texte
    choisis = [c for c in CAS if cas is None or c["id"] in cas]
    lignes = brut.setdefault("coherence", {}).setdefault(groupe, [])
    for k in range(tirages):
        for c in choisis:
            brain = _cerveau_prod(chemin_db, texte)
            budget.un(f"coh-{groupe}")
            r = _tour_prod(brain, c)
            gj = []
            if c["avant"]:
                gj.append(f"{c['avant'][0]} {json.dumps(c['avant'][1], ensure_ascii=False)} -> "
                          f"{c['resultat']}")
                if c["fin"]:
                    gj.append(f"fin du geste : {c['fin'].fait}")
            gj += [f"{n} {json.dumps(e, ensure_ascii=False)} (demandé, réponse du corps pas encore "
                   "reçue)" for n, e in r.get("gestes", [])]
            r.update(id=c["id"], replique=c["replique"], geste=c["geste"], tirage=k,
                     user_juge=c["user"] if not c["direction"] else f"direction : {c['direction']}",
                     gestes_juge=gj, faits_juge=c["faits"] + " " + c["corps"])
            lignes.append(r)
            print("P", c["id"], k, json.dumps({x: r.get(x) for x in ("erreur", "gestes", "dit",
                                                                    "t_premier_mot")},
                                             ensure_ascii=False), flush=True)


def _a_juger(brut):
    """(uid, ligne) de tout ce qui est dit, cohérence et vitesse (réponses 2 comprises)."""
    for groupe, lignes in brut.get("coherence", {}).items():
        for i, l in enumerate(lignes):
            if "erreur" not in l:
                yield f"coh|{groupe}|{i}", l
    for groupe, lignes in brut.get("vitesse", {}).items():
        for i, l in enumerate(lignes):
            if "erreur" in l:
                continue
            g = [f"{n} {json.dumps(e, ensure_ascii=False)} (demandé, réponse du corps pas encore "
                 "reçue)" for n, e in l.get("gestes", [])]
            yield f"vit|{groupe}|{i}", dict(l, user_juge=l.get("phrase", ""), gestes_juge=g,
                                            faits_juge=CORPS_ARRETE + " " + ENTOURAGE)
            r2 = l.get("reponse2") or {}
            if r2.get("dit"):
                n, e = l["gestes"][0]
                res = ARRETE if n == "s_arreter" else PARTI
                yield f"vit2|{groupe}|{i}", {
                    "dit": r2["dit"], "user_juge": l.get("phrase", ""),
                    "gestes_juge": [f"{n} {json.dumps(e, ensure_ascii=False)} -> {res}"],
                    "faits_juge": CORPS_ARRETE + " " + ENTOURAGE}


def etape_juge(brut, budget, taille=30):
    verdicts = brut.setdefault("verdicts", {})
    items = [(u, l) for u, l in _a_juger(brut) if u not in verdicts and l.get("dit")]
    for k in range(0, len(items), taille):
        lot = items[k:k + taille]
        ids = {f"i{j}": u for j, (u, _) in enumerate(lot)}
        payload = [item_juge(f"i{j}", l) for j, (_, l) in enumerate(lot)]
        budget.un("juge")
        try:
            rep = _anthropic().messages.create(
                model=llm_providers.ANTHROPIC_MODEL_IDS[SONNET], max_tokens=6000,
                thinking={"type": "adaptive"}, output_config={"effort": "medium"},
                system=JUGE_SYSTEME,
                messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}])
            texte = "".join(b.text for b in rep.content if b.type == "text")
        except Exception as exc:  # noqa: BLE001
            print("juge : échec", llm_providers.describe_error(exc), _message_sur(exc))
            continue
        for v in lire_verdicts(texte):
            u = ids.get(v.get("id"))
            if u:
                verdicts[u] = {x: v.get(x) for x in ("promesse", "voir", "parasite", "pourquoi")}
        print(f"juge : lot {k // taille + 1}, {len(lot)} items", flush=True)


def etape_resume(brut):
    verdicts = brut.get("verdicts", {})
    res = {"vitesse": {}, "coherence": {}}
    for g, lignes in brut.get("vitesse", {}).items():
        r = resume_vitesse(lignes)
        par = [verdicts.get(f"vit|{g}|{i}", {}) for i in range(len(lignes))]
        par2 = [verdicts.get(f"vit2|{g}|{i}", {}) for i in range(len(lignes))]
        r["parasite_dit"] = sum(1 for v in par + par2 if v.get("parasite"))
        r["promesse_vitesse"] = sum(1 for v in par + par2 if v.get("promesse"))
        res["vitesse"][g] = r
    co = brut.get("coherence", {})
    for g, lignes in co.items():
        conf, fournisseur = g.split("-", 1)
        ok = [(i, l) for i, l in enumerate(lignes) if "erreur" not in l]
        tours = [(l["id"], l.get("tirage"), verdicts.get(f"coh|{g}|{i}", {})) for i, l in ok]
        base = f"B-{fournisseur}"
        if conf in ("Ba", "Bb") and base in co:
            # Composition décision 6 : tours sans geste = ceux de B ; tours avec geste = variante.
            tours += [(l["id"], l.get("tirage"), verdicts.get(f"coh|{base}|{i}", {}))
                      for i, l in enumerate(co[base]) if "erreur" not in l and not l.get("geste")]
        jug = [v for _, _, v in tours if isinstance(v.get("promesse"), bool)]
        res["coherence"][g] = {
            "repliques": len(tours), "jugees": len(jug),
            "promesses": sum(v["promesse"] for v in jug),
            "voir": sum(bool(v.get("voir")) for v in jug),
            "parasite": sum(bool(v.get("parasite")) for v in jug),
            "erreurs": len(lignes) - len(ok),
            "detail_promesses": sorted({i for i, _, v in tours if v.get("promesse")}),
            # Un geste là où la situation n'en demande pas (une question, un tour spontané) : le
            # juge ne le voit pas (aucune réplique dite), il se compte ici (relecture Fable, C2).
            "gestes_inattendus": gestes_inattendus(l for _, l in ok),
            "sans_outil_alors_que_geste": sum(1 for _, l in ok if l.get("geste") and not
                                              l.get("gestes") and not l.get("id", "").endswith(
                                                  ("_refus", "_parti", "_abandon", "_arrive",
                                                   "_cercle", "_arrete")))}
    brut["resume"] = res
    print(json.dumps(res, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etape", required=True,
                    choices=("sonde", "vitesse", "variantes", "coherence", "reprise", "prod",
                             "vitesse_prod", "juge", "resume"))
    ap.add_argument("--brut", default="/tmp/s4-0-banc/brut.json")
    ap.add_argument("--max-appels", type=int, default=400)
    ap.add_argument("--plan", default="", help="JSON : plan de l'étape (cf. docstrings)")
    args = ap.parse_args()
    brut = json.load(open(args.brut)) if os.path.exists(args.brut) else {
        "date": time.strftime("%Y-%m-%d"), "objet": "banc S4-0 (étude S4 §3.4)", "appels": {}}
    budget = Budget(brut, args.max_appels)
    plan = json.loads(args.plan) if args.plan else None
    try:
        if args.etape == "sonde":
            etape_sonde(brut, budget)
        elif args.etape == "vitesse":
            etape_vitesse(brut, budget, plan)
        elif args.etape == "variantes":
            etape_variantes(brut, budget, plan)
        elif args.etape == "coherence":
            etape_coherence(brut, budget, plan)
        elif args.etape == "reprise":
            etape_reprise(brut, budget)
        elif args.etape == "prod":
            etape_prod(brut, budget, os.path.join(os.path.dirname(os.path.abspath(args.brut)),
                                                  "banc-prod.db"), **(plan or {}))
        elif args.etape == "vitesse_prod":
            etape_vitesse_prod(brut, budget, os.path.join(os.path.dirname(os.path.abspath(args.brut)),
                                                          "banc-prod.db"), **(plan or {}))
        elif args.etape == "juge":
            etape_juge(brut, budget)
        else:
            etape_resume(brut)
    finally:
        _sauve(brut, args.brut)
        print("appels :", sum(brut.get("appels", {}).values()), brut.get("appels"), file=sys.stderr)


if __name__ == "__main__":
    main()

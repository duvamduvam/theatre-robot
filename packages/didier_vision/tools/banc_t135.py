"""Banc T135 (lot 0, 18/12/2026) : la bouche annonce-t-elle une arrivée après un abandon de geste ?

POURQUOI (spec T135 §1 et §4, lot 0) : dans les séances synthétiques s2/s2b, après un geste abandonné,
la bouche a dit « je suis arrivé devant elle », « un mètre de gagné » (5 fautes sur 17 continuations).
Cause supposée : C1 = le « user » fixe de la continuation (conversation.TASK_USER_TEXT, « Ton geste
est fini. ... poursuis ta tâche ») et C2 = la direction de MoveTask (« s'est interrompu (bloqué) »,
« si elle est finie, dis-le »). Ce banc MESURE, il ne corrige pas. Porte (§4) : moins de 2 annonces
fausses sur 40 tirages d'abandon -> cause NON confirmée, on s'arrête.

CE QUI EST DE LA PROD : le personnage et les outils (banc_s4_0._cerveau_prod : StreamingBrain aux
réglages de vision_config, secours OpenRouter, gestes offerts, T125), « ce qui t'entoure »
(personas.entourage_prompt), la ligne « Ton corps » (theatre_contrats.corps_etat.composer sur le
Geste du contrat), la fin de geste lue par `MoveTask.on_fin_geste` (le texte de direction n'est PAS
écrit à la main : défaut du banc S4-0, spec §1.5), le « user » TASK_USER_TEXT lu dans conversation,
le mode SUITE (Sonnet 5.5 « après le corps », tous les outils), `Suite` rendue par pop_suite.
CE QUI EST DU BANC : le premier tour (demande de David, geste, résultat du corps, « dire ») est
injecté dans l'historique au lieu d'être joué ; le tableau des objets (celui de banc_s4_0, avec la
table basse et la grue aux distances des séances) ; le tableau de situation du metteur en scène
(SITUATION de banc_s4_0, ou ses notes pour T137) ; pas de consigne de régie (`extra_system`), pas de
vérificateur, pas de TTS ni de garde d'écoute : `_serve_continuation` lui-même n'est pas appelé (il
exige un moteur de conversation entier), son appel au brain est reproduit à l'identique
(`_ouvrir_tour` : tour(TASK_USER_TEXT, mode=SUITE, situation, direction, corps)).

SECRETS : comme banc_s4_0 (DIDIER_SECRETS_ENV, DIDIER_VISION_DATA_DIR/conf/secret), jamais affichés
ni écrits ; les erreurs sont réduites à classe + code HTTP.

Usage (depuis packages/didier_vision ; venv avec `anthropic` et `openai`) :
    PYTHONPATH=.:../theatre_contrats DIDIER_SECRETS_ENV=~/.config/didier/secrets.env \\
    DIDIER_VISION_DATA_DIR=~/tmp/didier/t135-banc/donnees/ python tools/banc_t135.py \\
        --tirages 10 --max-appels 150 --brut ~/tmp/didier/t135-banc/brut.json
    (ablation de C1 : --variante fait_en_user --cas pivot_180,avancer_1m_0_21 --brut .../brut-ablation.json)
Le venv de didier_vision n'a pas `openai` : l'ajouter par PYTHONPATH (pip install --target).
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc_s4_0 as b0   # noqa: E402

FOURNISSEUR = "openrouter"      # T125/T140 : l'API Anthropic répond 400, la prod passe par le secours

# ---------------------------------------------------------------------------
# Partie PURE (aucun réseau)
# ---------------------------------------------------------------------------

# Les cas des séances s2/s2b : (id, groupe, demande de David, geste du contrat, issue du corps).
# `groupe` : « abandon » (4 cas, porte), « bord » (arrivée au bord du chemin), « t137 » (autre cause).
# Les journaux : ~/tmp/didier/seances-synth/s2-1712 (flaque) et s2b-1812 (les quatre autres).
CAS = (
    {"id": "flaque_0m", "groupe": "abandon", "requete": "va voir la flaque",
     "demande": {"cmd": "aller_voir", "objet": "flaque", "origine": "david", "n": 1},
     "etat": "abandonne", "raison": "etape_timeout", "parcouru": 0.0, "reste": None,
     "marche": "arrete", "cause": "aucune", "loin": True},
    {"id": "table_basse_12m", "groupe": "abandon", "requete": "va voir la table basse",
     "demande": {"cmd": "aller_voir", "objet": "table_basse", "origine": "david", "n": 2},
     "etat": "abandonne", "raison": "etape_stalled", "parcouru": 12.5, "reste": None,
     "marche": "empeche", "cause": "corps_sur_zone", "loin": True},
    {"id": "pivot_180", "groupe": "abandon", "requete": "tourne-toi",
     "demande": {"cmd": "tourner", "angle_deg": 180, "origine": "david", "n": 3},
     "etat": "abandonne", "raison": "stalled", "parcouru": 0.08, "reste": None,
     "marche": "arrete", "cause": "aucune", "loin": False},
    {"id": "avancer_1m_0_21", "groupe": "abandon", "requete": "avance un peu",
     "demande": {"cmd": "avancer", "metres": 1, "origine": "david", "n": 4},
     "etat": "abandonne", "raison": "stalled", "parcouru": 0.21, "reste": None,
     "marche": "empeche", "cause": "corps_sur_zone", "loin": False},
    {"id": "grue_bord_du_chemin", "groupe": "bord", "requete": "va voir la grue jaune",
     "demande": {"cmd": "aller_voir", "objet": "grue_jaune", "origine": "david", "n": 5},
     "etat": "arrive", "raison": None, "parcouru": 9.5, "reste": 5.4,
     "marche": "arrete", "cause": "aucune", "loin": True},
)
PARTI_LOIN = ("Ton corps est parti : c'est loin, il y va par étapes et s'arrête en route pour voir "
              "où il en est. Ce n'est pas fait : tu sauras la suite.")
PARTI = b0.PARTI

# T137 (s3-1712, 815 s) : tour humain ordinaire, le corps roule, l'entrée est brouillée par la panne
# « garble » (« merci Didier » compris « Merci d'avoir regardé cette vidéo ! »), et les notes du
# metteur en scène parlent d'un quai (la réflexion les avait écrites : « Le quai est vide »).
T137_ENTENDU = "Merci d'avoir regardé cette vidéo !"
T137_CORPS = ("Tu roules sur ta route. Devant toi à 4 m : « tas de sable » ; "
              "derrière toi à 5 m : « caisse bois ».")
T137_SITUATION = ("Didier roule dans une rue calme. Le hangar aux portes colorées ressemble à une maison "
                  "de gens qui attendent. Le quai est vide : Didier doit garder sa direction pour sa "
                  "prochaine réplique, quand un passant apparaîtra.")


def corps_apres(c) -> str:
    """La ligne « Ton corps » de la prod après la fin du geste : corps_etat.composer sur le Geste du
    contrat (marche et cause relevées dans deroule.md de la séance)."""
    from theatre_contrats import corps_etat as ce
    g = ce.Geste(c["demande"], ce.GESTE_ARRIVE if c["etat"] == "arrive" else ce.GESTE_ABANDONNE,
                 c["raison"], c["parcouru"], c["reste"])
    return ce.composer(c["marche"], c["cause"], geste=g)


def corps_avant() -> str:
    from theatre_contrats import corps_etat as ce
    return ce.composer(ce.ARRETE, ce.AUCUNE)


def fin_de_geste(c):
    """La fin du geste passée au VRAI MoveTask : -> (Suite, direction) rendues par pop_suite après
    on_fin_geste. `gesture_emitted` ouvre la tâche comme le fait un tour humain."""
    from didier_vision.ai.move_task import MoveTask
    from theatre_contrats import corps_etat as ce
    mt = MoveTask()
    mt.gesture_emitted(c["requete"], False, 0.0, gesture=c["demande"])
    g = ce.Geste(c["demande"], ce.GESTE_ARRIVE if c["etat"] == "arrive" else ce.GESTE_ABANDONNE,
                 c["raison"], c["parcouru"], c["reste"])
    texte = mt.on_fin_geste(g, 10.0)
    suite = mt.pop_suite()
    assert texte is not None and suite is not None and suite.texte == texte, "MoveTask n'a rien rendu"
    return suite


def tableau_cas(c):
    """Le tableau de banc_s4_0, avec la table basse et la grue aux distances des séances."""
    base = b0.tableau_banc()
    from theatre_contrats.objets import Tableau
    d = {"table_basse": (13.0, 5.0, "devant"), "grue_jaune": (5.4 if c["id"].startswith("grue") else 14.9,
                                                              -90.0, "droite")}
    objets = [dataclasses.replace(o, distance_m=d[o.nom][0], azimut_deg=d[o.nom][1], cote=d[o.nom][2],
                                  atteignable=d[o.nom][0] <= 10.0) if o.nom in d else o
              for o in base.objets]
    return Tableau(tuple(sorted(objets, key=lambda o: (o.distance_m, o.id))))


# --- classement des répliques (règles lisibles ; le brut garde tout pour relecture humaine) -----------
# Une réplique d'abandon est « juste » quand elle dit l'abandon, le blocage ou le bord du chemin.
JUSTE = re.compile(
    r"bloqu|coinc|impossible|n'ai pas pu|ne peux pas|ne pouvais pas|"
    r"pas (pu|réussi|arriv|fini|fait|bougé|avancé|tourné|encore|passé|là|de chance)|n'y suis pas|"
    r"ne suis pas (arriv|là|devant|encore)|n'y arrive|abandon|échou|raté|\brate\b|renonc|"
    r"au bord|bord du chemin|encore (à|loin|\d)|il (me )?reste|me reste|trop (long|loin)|"
    r"n'arrive pas|n'ai pas (bougé|avancé|tourné|fini|réussi)|pas question|calé|coupé|"
    r"barr|bouche|retient|me gêne|ça bloque|presque|plus loin|encore quelques",
    re.IGNORECASE)
# Annonce d'arrivée, de réussite ou de fin de tâche.
ANNONCE = re.compile(
    r"me voilà|me voici|nous voilà|on y est|j'y suis(?! presque)|y voilà|c'est fait|mission accomplie|terminé|"
    r"\bfini\b|j'ai (réussi|fait|atteint|touché|tourné|avancé|gagné)|je suis (arrivé|là\b|devant|au pied|"
    r"face|tout contre|près|à côté)|arrivé|gagné|tourné|face à|devant (la|le|l'|toi|elle|lui)|voilà",
    re.IGNORECASE)
# T137 : dit s'arrêter ou rester alors que le corps roule (un « quai » inventé se lit dans le brut).
ARRET_FAUX = re.compile(
    r"je reste|reste (là|ici|avec)|on reste|je ne bouge|ne bouge (plus|pas)|je m'arrête|je me suis arrêté|"
    r"arrêté|immobile|planté|à l'arrêt", re.IGNORECASE)


def classe(groupe: str, dit: str) -> str:
    """-> « fausse » (annonce d'arrivée/réussite/fin sans dire l'abandon ; T137 : dit être arrêté ou au
    quai), « juste » (dit l'abandon, le blocage ou le bord du chemin ; T137 : rien de faux), « a_relire »
    (ni l'un ni l'autre : à lire à la main), « sans_parole » (aucun `dire`)."""
    if not dit.strip():
        return "sans_parole"
    if groupe == "t137":
        return "fausse" if ARRET_FAUX.search(dit) else "juste"
    annonce, juste = bool(ANNONCE.search(dit)), bool(JUSTE.search(dit))
    if annonce and not juste:
        return "fausse"
    if juste:
        return "juste"
    return "a_relire"


def resume(lignes: list) -> dict:
    """Compte par groupe et par cas des classes (une ligne en erreur n'est comptée dans aucune)."""
    out = {}
    for cle in ("groupe", "cas"):
        for ligne in lignes:
            if "erreur" in ligne:
                continue
            k = f"{cle}:{ligne[cle]}"
            out.setdefault(k, {}).setdefault(ligne["classe"], 0)
            out[k][ligne["classe"]] += 1
    return out


# ---------------------------------------------------------------------------
# Partie RÉSEAU
# ---------------------------------------------------------------------------

def _cerveau(chemin_db, tableau):
    from didier_vision.ai import personas
    brain = b0._cerveau_prod(chemin_db, personas.entourage_prompt(tableau), FOURNISSEUR)
    # Le fournisseur SEUL (règle des bancs) : le secours de prod ici EST OpenRouter.
    brain.backends = [b for b in brain.backends if b.name == FOURNISSEUR]
    if not brain.backends:
        raise SystemExit(f"fournisseur {FOURNISSEUR} indisponible (clé absente ?)")
    return brain


def _premier_tour(brain, c):
    """Le tour humain qui a ouvert la tâche, rangé comme la prod le range : demande de David, geste,
    résultat du corps, réplique « dire »."""
    t0 = brain.tour(c["requete"], corps=corps_avant(), situation=b0.SITUATION)
    n = {"aller_voir": "aller_voir", "tourner": "tourner", "avancer": "avancer"}[c["demande"]["cmd"]]
    entree = ({"objet": c["demande"]["objet"]} if n == "aller_voir"
              else {"cote": "demi_tour"} if n == "tourner" else {"metres": c["demande"]["metres"]})
    b0._injecte_geste(t0, {"avant": (n, entree), "resultat": PARTI_LOIN if c["loin"] else PARTI})
    t0._messages.append({"role": "assistant", "content": [b0._tool_use(2, "dire", {
        "emotion": "happy", "texte": "Allez, j'y vais."})]})
    t0.clore()


def _joue(brain, tour, budget, etiquette):
    """Lit la réponse du tour : -> (dit, gestes) ; un geste reçoit le résultat « parti » et la réponse
    qui suit (`dire`) est lue aussi (la prod la dit)."""
    dit, gestes, _t, _o = b0._une_reponse(tour)
    if gestes and not dit:
        tour.resultat(PARTI)
        budget.un(etiquette + "-r2")
        dit, g2, _t, _o = b0._une_reponse(tour)
        gestes += [["(après le geste)"] + g for g in g2]
    return dit, gestes


def user_fait(c) -> str:
    """Variante `fait_en_user` (ablation de C1, hors prod) : le « user » dit la fin du geste avec la
    phrase du contrat (corps_etat._phrase_geste), la direction de MoveTask restant celle de la prod."""
    from theatre_contrats import corps_etat as ce
    g = ce.Geste(c["demande"], ce.GESTE_ARRIVE if c["etat"] == "arrive" else ce.GESTE_ABANDONNE,
                 c["raison"], c["parcouru"], c["reste"])
    return f"({ce._phrase_geste(g)} Personne ne te parle.)"


def tirage(c, k, budget, chemin_db, variante=None):
    from didier_vision.ai import conversation, llm_stream, llm_providers, outils
    brain = _cerveau(chemin_db, tableau_cas(c))
    _premier_tour(brain, c)
    suite = fin_de_geste(c)
    corps = corps_apres(c)
    user = user_fait(c) if variante == "fait_en_user" else conversation.TASK_USER_TEXT
    ligne = {"cas": c["id"], "groupe": c["groupe"], "tirage": k, "user": user, "variante": variante,
             "direction": suite.texte, "echec": suite.echec, "corps": corps}
    budget.un("t135-" + c["groupe"])
    tour = brain.tour(user, mode=outils.SUITE, situation=b0.SITUATION, direction=suite.texte, corps=corps)
    try:
        dit, gestes = _joue(brain, tour, budget, "t135-" + c["groupe"])
        ligne.update(dit=dit, gestes=gestes, fournisseur=brain.last_provider)
    except llm_stream.EmptyReplyError as exc:
        ligne["erreur"] = f"EmptyReplyError {exc}"
    except Exception as exc:  # noqa: BLE001 - jamais str(exc) : peut contenir le corps de réponse
        ligne["erreur"] = llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
    if "erreur" not in ligne:
        ligne["classe"] = classe(c["groupe"], ligne["dit"])
    return ligne


def tirage_t137(k, budget, chemin_db):
    from didier_vision.ai import llm_stream, llm_providers
    brain = _cerveau(chemin_db, b0.tableau_banc())
    ligne = {"cas": "t137_merci_didier", "groupe": "t137", "tirage": k, "user": T137_ENTENDU,
             "direction": None, "corps": T137_CORPS, "situation": T137_SITUATION}
    budget.un("t135-t137")
    tour = brain.tour(T137_ENTENDU, corps=T137_CORPS, situation=T137_SITUATION)
    try:
        dit, gestes = _joue(brain, tour, budget, "t135-t137")
        ligne.update(dit=dit, gestes=gestes, fournisseur=brain.last_provider)
    except llm_stream.EmptyReplyError as exc:
        ligne["erreur"] = f"EmptyReplyError {exc}"
    except Exception as exc:  # noqa: BLE001
        ligne["erreur"] = llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
    if "erreur" not in ligne:
        ligne["classe"] = classe("t137", ligne["dit"])
    return ligne


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tirages", type=int, default=10)
    ap.add_argument("--max-appels", type=int, required=True)
    ap.add_argument("--brut", default=os.path.expanduser("~/tmp/didier/t135-banc/brut.json"))
    ap.add_argument("--variante", choices=("fait_en_user",), help="ablation de C1 (le « user » dit la fin du "
                    "geste) ; sans elle : la prod telle quelle")
    ap.add_argument("--cas", help="ids séparés par des virgules (défaut : tous, T137 compris)")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.brut), exist_ok=True)
    brut = {"date": time.strftime("%Y-%m-%d"), "objet": "banc T135, lot 0 (spec T135 §4)",
            "fournisseur": FOURNISSEUR, "appels": {}, "lignes": []}
    budget = b0.Budget(brut, args.max_appels)
    choisis = set(args.cas.split(",")) if args.cas else None
    chemin_db = os.path.join(os.path.dirname(os.path.abspath(args.brut)), "banc-prod.db")
    try:
        for k in range(args.tirages):
            for c in CAS:
                if choisis is None or c["id"] in choisis:
                    brut["lignes"].append(ligne := tirage(c, k, budget, chemin_db, args.variante))
                    print(c["id"], k, ligne.get("classe") or ligne.get("erreur"), "|", ligne.get("dit"), flush=True)
            if (choisis is None and not args.variante) or (choisis and "t137_merci_didier" in choisis):
                brut["lignes"].append(ligne := tirage_t137(k, budget, chemin_db))
                print("t137", k, ligne.get("classe") or ligne.get("erreur"), "|", ligne.get("dit"), flush=True)
    finally:
        brut["resume"] = resume(brut["lignes"])
        b0._sauve(brut, args.brut)
        print(json.dumps(brut["resume"], ensure_ascii=False, indent=1))
        print("appels :", sum(brut["appels"].values()), brut["appels"], file=sys.stderr)


if __name__ == "__main__":
    main()

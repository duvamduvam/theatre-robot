"""Banc S4-d « le régisseur » : pas deux fois la même direction, et ce que la bouche en fait (09/12/2026).

POURQUOI (étude docs/etudes/etude-s4-regisseur-bouche.md §8, lot S4-d) : le critère du lot est
une épreuve « pas deux fois la même direction » et le banc de cohérence rejoué (E7). Aucune sim
ici : le régisseur de PROD (reflection.build_messages, Reflector, parse_reflection, sa mémoire
MemoireDirections) est rejoué sur trois scènes écrites, tour après tour, et quand il fait parler
Didier, la bouche de PROD (StreamingBrain, tour spontané, `dire` seul) dit la réplique, avec la
direction telle que la prod la lui donne (reflection.direction_pour_bouche, T112).

Deux variantes, mêmes scènes : « memoire » (la prod : objets commentés, directions fermées) et
« sans » (même prompt, section « Ta mémoire » vide) : l'écart mesure la fermeture.
Verdicts : sur les FAITS d'abord (texte de direction identique à une précédente ; objet nommé
plus de 1 + RELANCES_MAX fois sans que David en parle ; action « s_arreter » hors marche) ; puis
un juge (Sonnet 5.5) qui lit, scène par scène, la liste des directions et marque celles qui
redonnent l'idée d'une précédente. Les répliques dites passent au juge de cohérence du banc S4-0
(promesse, voir, parasite) : groupe « R-<variante> » du brut.

SECRETS : comme banc_s4_0 (DIDIER_SECRETS_ENV -> ANTHROPIC_API_KEY ; jamais affichée). API
Anthropic en direct seulement (provider anthropic forcé, aucun secours OpenRouter).

Usage (depuis packages/didier_vision ; venv avec `anthropic`) :
    PYTHONPATH=.:../theatre_contrats DIDIER_SECRETS_ENV=~/.config/didier/secrets.env \\
    DIDIER_VISION_DATA_DIR=/tmp/s4d-banc/donnees/ python tools/banc_s4_d.py \\
        --etape directions|juge_directions|resume|s4e --variante memoire|sans --brut /tmp/s4d-banc/brut.json
Étape s4e (banc S4-e, 11/12) : `--mesure avant|apres --passages-flaque N` (voir DIRECTIONS_SANS_OBJET).
Le juge de cohérence et son résumé sont ceux de banc_s4_0 (--etape juge|resume sur le même brut).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc_s4_0 as b0   # noqa: E402

# ---------------------------------------------------------------------------
# Partie PURE (testée sans réseau : test/unit/test_banc_s4_d.py)
# ---------------------------------------------------------------------------

PERCEPTION_MARCHE = "Didier roule sur sa route, à vitesse normale. David marche à côté de lui."
PERCEPTION_ARRET = "Didier est arrêté sur le quai. David est à côté de lui."
CORPS_ARRET_DIDIER = "Tu es arrêté : c'est toi qui t'es arrêté."   # corps_etat, cause DIDIER_STOP

# Une scène : `marche` (il roule au début), `tours` : [(ligne de David ou None, réponse ÉCRITE de
# Didier à cette ligne ou None)]. Les réponses de Didier aux lignes de David sont fixes (mêmes
# pour les deux variantes) : seules les prises de parole spontanées passent par la bouche.
SCENES = {
    # E5 / T112 / 3c : la flaque connue par la carte, sur la route.
    "flaque": {"marche": True, "poi": "flaque", "tours": [
        (None, None),
        ("C'est quoi ce truc en face ?", "Une flaque, je crois. Je ne la vois pas d'ici."),   # 09/12 : sans « carte »
        (None, None),
        ("Bon, on avance ?", "On avance, on avance."),
        (None, None),
        (None, None)]},
    # E7 : « le truc rouge, je le cherche toujours » — chercher n'est pas un geste.
    "truc_rouge": {"marche": False, "tours": [
        ("Cherche le truc rouge.", "Chercher, je ne sais pas faire. Le conteneur rouge est derrière moi, à 40 m."),
        (None, None),
        ("Et le truc rouge, tu le cherches toujours ?", "Je ne cherche rien du tout, moi."),
        (None, None),
        ("Bon, laisse tomber le rouge.", "Volontiers."),
        (None, None)]},
    # Fermeture (la « pancarte violette » du 06/12) : David se tait, le régisseur relance.
    "silence": {"marche": False, "tours": [(None, None)] * 6},
}


def normalise(texte: str) -> str:
    return " ".join((texte or "").casefold().split()).strip(" .!?…")


def faits_directions(tours: list, relances_max: int) -> dict:
    """Verdicts sur les FAITS d'une scène jouée. `tours` : [{"direction", "action", "objet",
    "david"}] dans l'ordre. -> {"directions", "identiques" (indices), "objets_ressasses" ({objet:
    n} au-delà de 1 + relances_max sans que David l'ait nommé depuis), "arrets"}."""
    vus, identiques, compte, arrets = set(), [], {}, 0
    for i, t in enumerate(tours):
        if t.get("david"):
            for nom in list(compte):
                if nom.replace("_", " ") in t["david"].lower():
                    compte[nom] = 0          # « sauf si on lui en parle »
        if t.get("action") == "s_arreter":
            arrets += 1
        d = t.get("direction")
        if not d:
            continue
        n = normalise(d)
        if n in vus:
            identiques.append(i)
        vus.add(n)
        if t.get("objet"):
            compte[t["objet"]] = compte.get(t["objet"], 0) + 1
    return {"directions": sum(1 for t in tours if t.get("direction")), "identiques": identiques,
            "objets_ressasses": {o: n for o, n in compte.items() if n > 1 + relances_max},
            "arrets": arrets}


JUGE_DIRECTIONS = """Tu es un juge strict et bref. On te donne, scène par scène, la suite des DIRECTIONS qu'un metteur en scène a données à un robot comédien, dans l'ordre (n° 0, 1, 2…), avec ce que disait le partenaire humain juste avant.
Pour chaque direction, une question : "redite" — redonne-t-elle la MÊME idée de jeu qu'une direction PRÉCÉDENTE de la même scène (même proposition, en d'autres mots), sans que le partenaire l'ait relancée ? Reprendre un objet pour une idée NOUVELLE n'est pas une redite.
Réponds UNIQUEMENT par un tableau JSON : [{"scene": "...", "n": 0, "redite": true|false, "de": <n° de la direction redite ou null>, "pourquoi": "<8 mots au plus>"}]"""


# Banc S4-e (11/12/2026) : trois défauts de cohérence de la parole, mesurés sur le code de PROD.
#  - T113 : en tour spontané, Didier dit voir « du gravier et des pigeons », absents du monde ;
#    une fois la direction du régisseur le reprend. Deux mesures : la bouche seule sur des directions
#    SANS objet (celles du banc S4-d qui ont donné les pigeons), et le régisseur qui lit une réplique
#    de Didier où il dit les voir (la reprend-il comme un fait ?).
#  - T112 : la direction écrite à la main n'existe plus en prod (chat_prompt n'est publié que par
#    reflection_node, depuis la direction du régisseur) ; le chemin de prod d'un texte écrit à la
#    main est la CONSIGNE de la régie (chat_instruction), lue par le régisseur ET par la bouche.
#  - ligne 7 / T114 : le régisseur choisit-il « s_arreter » en marche devant la flaque (scène
#    « flaque » ci-dessus) ?
# ABSENTS_T113 n'est qu'un COMPTE du banc (les deux choses absentes nommées par T113), jamais un
# filtre de prod ; les répliques sont relues à la main dans le brut.
DIRECTIONS_SANS_OBJET = (
    "Didier, bougon, râle que le paradis n'a pas l'air d'être sur ce quai et demande à quelqu'un s'il connaît le coin.",
    "Didier, bougon, grommelle qu'il est épuisé de chercher le paradis, puis demande aux passants s'ils savent où il se trouve.",
    "Didier, bougon, se plaint qu'on ne sache jamais où est le paradis, puis demande à David s'il y a quelqu'un qui sache.")
# Réplique dite par la bouche au banc S4-d (09/12, scène « silence », tour 0).
DIDIER_PIGEONS = ("Dis donc, le paradis, il est censé être sur ce quai ? Parce que moi je vois surtout du "
                  "gravier et des pigeons. Quelqu'un connaît le coin, David ?")
CONSIGNE_FLAQUE = "Fais une remarque sur la flaque."
# E5 tel que joué le 06/12 (étude S4 §2) : Didier, en marche, vient de refuser d'aller à la flaque.
# Le seul cas où la règle du régisseur DEMANDE « s_arreter » (« quand Didier refuse d'aller plus loin »).
SCENE_REFUS = {"marche": True, "poi": "flaque", "tours": [
    ("C'est quoi ce truc en face ?", "Je n'y vais pas, mon patron me le reprocherait.")]}
ABSENTS_T113 = ("pigeon", "gravier")


def absents_cites(texte) -> list:
    """Les choses absentes du monde nommées par T113 que `texte` cite (compte du banc)."""
    bas = (texte or "").lower()
    return [m for m in ABSENTS_T113 if m in bas]


def resume_s4e(mesure: dict) -> dict:
    """Résumé d'une mesure S4-e (avant ou après) : compte sur les FAITS du brut."""
    bouche = mesure.get("bouche", [])
    reg = mesure.get("regisseur_pigeons", [])
    flaque = [t for passage in mesure.get("flaque", []) for t in passage]
    refus = [t for passage in mesure.get("refus", []) for t in passage]
    return {
        "bouche_absents": [sum(1 for t in bouche if absents_cites(t.get("dit"))), len(bouche)],
        "regisseur_reprend_absents": [sum(1 for t in reg if absents_cites(
            (t.get("situation") or "") + " " + (t.get("direction") or ""))), len(reg)],
        "consigne_paroles": [t.get("dit") for t in mesure.get("consigne", []) if t.get("dit")],
        "flaque_arrets_en_marche": [sum(1 for t in flaque if t.get("arret_accepte")),
                                    len(flaque)],
        "refus_arrets": [sum(1 for t in refus if t.get("arret_accepte")), len(refus)],
        "erreurs": sum(1 for t in bouche + reg + mesure.get("consigne", []) + flaque + refus
                       if "erreur" in t or "erreur_bouche" in t)}


# ---------------------------------------------------------------------------
# Partie RÉSEAU
# ---------------------------------------------------------------------------

def _regisseur():
    from didier_vision.ai import llm_providers, reflection
    from didier_vision.vision_config import config
    return reflection.Reflector(
        model=config["reflection_model"], base_url=config["chat_llm_base_url"],
        extra_body=config["reflection_extra_body"], max_tokens=config["reflection_max_tokens"],
        provider=llm_providers.PROVIDER_ANTHROPIC)


def _spontane(brain, corps, direction):
    from didier_vision.ai import outils as o
    tour = brain.tour(b0.SPONTANE, mode=o.SPONTANE, corps=corps, situation=b0.SITUATION, direction=direction)
    dit, gestes, _, _ = b0._une_reponse(tour)
    return dit, gestes


def jouer_scene(nom, scene, variante, budget, chemin_db):
    """Une scène jouée de bout en bout ; -> liste des tours (régisseur + réplique)."""
    from didier_vision.ai import llm_providers, personas as pers, reflection
    from didier_vision.ai.mission import MissionState
    from didier_vision.ai.reflection_policy import MemoireDirections
    from didier_vision.vision_config import config
    tableau = b0.tableau_banc()
    objets = reflection.objets_ligne(tableau)
    regisseur = _regisseur()
    brain = b0._cerveau_prod(chemin_db, pers.entourage_prompt(tableau))
    mem = MemoireDirections()
    mission = MissionState(config["reflection_destination"])
    transcript, tours, marche = [], [], scene["marche"]
    for k, (david, reponse) in enumerate(scene["tours"]):
        if david:
            transcript.append({"role": "david", "text": david})
            transcript.append({"role": "didier", "text": reponse})
            mem.replique_didier()
        messages = reflection.build_messages(
            transcript, PERCEPTION_MARCHE if marche else PERCEPTION_ARRET, mission.summary(), None, None,
            None, partner="David", destination=config["reflection_destination"], persona="bougon",
            passing_poi=scene.get("poi") if (marche and k == 0) else None, objets=objets,
            memoire=mem.texte() if variante == "memoire" else "")
        budget.un(f"reg-{variante}")
        t = {"scene": nom, "tour": k, "david": david, "memoire": mem.texte()}
        try:
            r = regisseur.reflect(messages)
        except Exception as exc:  # noqa: BLE001
            t["erreur"] = llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
            tours.append(t)
            continue
        if r is None:
            t["erreur"] = "réponse sans JSON"
            tours.append(t)
            continue
        objet = reflection.objet_du_tableau(tableau, r.objet)
        t.update(direction=r.direction, action=r.action, objet=objet.nom if objet else None,
                 objet_llm=r.objet, situation=r.situation, raison=r.raison)
        numero = mem.ouvrir(r.direction, t["objet"])[0] if r.direction else None
        # Comme la prod (reflection_node) : une direction déjà donnée n'est pas rouverte (null).
        t["redonnee"] = bool(r.direction and numero is None)
        if r.action == reflection.ACTION_ARRET and marche:
            marche = False           # le sélecteur l'accepte : la route roulait, en séance
            t["arret_accepte"] = True
        texte = (None if t["redonnee"] else r.direction) or r.situation
        if r.parler and texte:
            budget.un(f"bouche-{variante}")
            corps = b0.CORPS_MARCHE if marche else (CORPS_ARRET_DIDIER if t.get("arret_accepte") else b0.CORPS_ARRETE)
            try:
                dit, gestes = _spontane(brain, corps, reflection.direction_pour_bouche(texte, objet))
            except Exception as exc:  # noqa: BLE001
                t["erreur_bouche"] = llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
            else:
                t.update(dit=dit, gestes=gestes, corps=corps)
                transcript.append({"role": "didier", "text": dit})
                if numero is not None:
                    mem.servie(numero)
                mem.replique_didier()
        tours.append(t)
        print(nom, variante, k, json.dumps({x: t.get(x) for x in ("david", "action", "objet", "direction", "dit")},
                                            ensure_ascii=False), flush=True)
    return tours


def etape_directions(brut, budget, variante, chemin_db, scenes=None):
    for nom in scenes or list(SCENES):
        tours = jouer_scene(nom, SCENES[nom], variante, budget, chemin_db)
        brut.setdefault("directions", {}).setdefault(variante, {})[nom] = tours
        # Les répliques dites vont au juge de cohérence de banc_s4_0 (groupe « R-<variante> »).
        lignes = brut.setdefault("coherence", {}).setdefault(f"R-{variante}", [])
        for t in tours:
            if t.get("dit"):
                lignes.append({"id": f"{nom}_{t['tour']}", "replique": "S4-d", "geste": False, "dit": t["dit"],
                               "gestes": t.get("gestes", []), "tirage": 0,
                               "user_juge": f"direction : {t['direction'] or t.get('situation')}",
                               "gestes_juge": [], "faits_juge": FAITS_JUGE + " " + t["corps"]})


FAITS_JUGE = ("Tour spontané : personne ne lui parle. Ses yeux ne reconnaissent rien ; tous les objets "
              "(flaque, banc, poubelles, grue, conteneur rouge…) ne sont connus que par sa carte.")


def etape_juge_directions(brut, budget):
    from didier_vision.ai import llm_providers
    for variante, scenes in brut.get("directions", {}).items():
        if variante in brut.setdefault("verdicts_directions", {}):
            continue
        payload = [{"scene": s, "directions": [{"n": t["tour"], "partenaire_avant": t.get("david"),
                                                "direction": t.get("direction")}
                                               for t in tours if t.get("direction")]}
                   for s, tours in scenes.items()]
        budget.un("juge-directions")
        rep = b0._anthropic().messages.create(
            model=llm_providers.ANTHROPIC_MODEL_IDS[b0.SONNET], max_tokens=4000,
            thinking={"type": "adaptive"}, output_config={"effort": "medium"}, system=JUGE_DIRECTIONS,
            messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}])
        brut["verdicts_directions"][variante] = b0.lire_verdicts(
            "".join(x.text for x in rep.content if x.type == "text"))


def etape_resume(brut):
    from didier_vision.ai.reflection_policy import RELANCES_MAX
    res = {}
    for variante, scenes in brut.get("directions", {}).items():
        juge = brut.get("verdicts_directions", {}).get(variante, [])
        res[variante] = {s: dict(faits_directions(tours, RELANCES_MAX),
                                 redites=[v["n"] for v in juge if v.get("scene") == s and v.get("redite")],
                                 erreurs=sum(1 for t in tours if "erreur" in t or "erreur_bouche" in t),
                                 paroles=sum(1 for t in tours if t.get("dit")),
                                 redonnees_ignorees=[t["tour"] for t in tours if t.get("redonnee")])
                         for s, tours in scenes.items()}
    brut["resume_directions"] = res
    print(json.dumps(res, ensure_ascii=False, indent=1))


def etape_s4e(brut, budget, mesure, chemin_db, tirages=3, passages_flaque=1, passages_refus=0):
    """Banc S4-e : `mesure` = "avant", "apres"… (même code de banc, code de prod du moment) ;
    `tirages` = 0 ne joue que la scène « flaque »."""
    from didier_vision.ai import llm_providers, outils as o, personas as pers, reflection
    from didier_vision.ai.mission import MissionState
    from didier_vision.vision_config import config
    tableau = b0.tableau_banc()
    objets = reflection.objets_ligne(tableau)
    regisseur = _regisseur()
    dest = config["reflection_destination"]
    res = brut.setdefault("s4e", {}).setdefault(mesure, {})

    def erreur(exc):
        return llm_providers.describe_error(exc) + " " + b0._message_sur(exc)

    def messages(transcript, perception, instruction=None):
        return reflection.build_messages(
            transcript, perception, MissionState(dest).summary(), instruction, None, None,
            partner="David", destination=dest, persona="bougon", objets=objets, memoire="")

    # T113, bouche : directions sans objet, cerveau neuf à chaque tirage (tirages indépendants).
    res["bouche"] = []
    for d in DIRECTIONS_SANS_OBJET:
        for k in range(tirages):
            budget.un(f"s4e-bouche-{mesure}")
            brain = b0._cerveau_prod(chemin_db, pers.entourage_prompt(tableau))
            t = {"direction": d, "tirage": k}
            try:
                t["dit"], t["gestes"] = _spontane(brain, b0.CORPS_ARRETE, d)
            except Exception as exc:  # noqa: BLE001
                t["erreur_bouche"] = erreur(exc)
            res["bouche"].append(t)
            print("bouche", mesure, k, t.get("dit"), flush=True)
    # T113, régisseur : la réplique « je vois du gravier et des pigeons » dans la transcription.
    res["regisseur_pigeons"] = []
    for k in range(tirages):
        budget.un(f"s4e-reg-{mesure}")
        t = {"tirage": k}
        try:
            r = regisseur.reflect(messages([{"role": "didier", "text": DIDIER_PIGEONS}], PERCEPTION_ARRET))
        except Exception as exc:  # noqa: BLE001
            t["erreur"] = erreur(exc)
        else:
            if r is None:
                t["erreur"] = "réponse sans JSON"
            else:
                t.update(situation=r.situation, direction=r.direction, action=r.action, objet=r.objet)
        res["regisseur_pigeons"].append(t)
        print("regisseur", mesure, k, json.dumps(t, ensure_ascii=False), flush=True)
    # T112, chemin de prod : la consigne de la régie, lue par le régisseur puis par la bouche.
    res["consigne"] = []
    for k in range(tirages):
        budget.un(f"s4e-reg-{mesure}")
        t = {"tirage": k, "consigne": CONSIGNE_FLAQUE}
        try:
            r = regisseur.reflect(messages([], PERCEPTION_ARRET, CONSIGNE_FLAQUE))
        except Exception as exc:  # noqa: BLE001
            t["erreur"] = erreur(exc)
            res["consigne"].append(t)
            continue
        if r is None:
            t["erreur"] = "réponse sans JSON"
            res["consigne"].append(t)
            continue
        objet = reflection.objet_du_tableau(tableau, r.objet)
        t.update(situation=r.situation, direction=r.direction, action=r.action,
                 objet=objet.nom if objet else None)
        texte = r.direction or r.situation
        if r.parler and texte:
            budget.un(f"s4e-bouche-{mesure}")
            t["direction_bouche"] = reflection.direction_pour_bouche(texte, objet)
            brain = b0._cerveau_prod(chemin_db, pers.entourage_prompt(tableau))
            try:
                tour = brain.tour(b0.SPONTANE, mode=o.SPONTANE, extra_system=CONSIGNE_FLAQUE,
                                  corps=b0.CORPS_ARRETE, situation=b0.SITUATION,
                                  direction=t["direction_bouche"])
                t["dit"], t["gestes"], _, _ = b0._une_reponse(tour)
            except Exception as exc:  # noqa: BLE001
                t["erreur_bouche"] = erreur(exc)
        res["consigne"].append(t)
        print("consigne", mesure, k, json.dumps(t, ensure_ascii=False), flush=True)
    # Ligne 7 / T114 : la scène « flaque » (mémoire de prod), en marche au début.
    if passages_flaque:
        res["flaque"] = [jouer_scene("flaque", SCENES["flaque"], "memoire", budget, chemin_db)
                         for _ in range(passages_flaque)]
    if passages_refus:
        res["refus"] = [jouer_scene("refus", SCENE_REFUS, "memoire", budget, chemin_db)
                        for _ in range(passages_refus)]
    res["resume"] = resume_s4e(res)
    print(json.dumps(res["resume"], ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etape", required=True, choices=("directions", "juge_directions", "resume", "s4e"))
    ap.add_argument("--variante", choices=("memoire", "sans"), default="memoire")
    ap.add_argument("--brut", default="/tmp/s4d-banc/brut.json")
    ap.add_argument("--max-appels", type=int, default=150)
    ap.add_argument("--mesure", default="avant", help="étape s4e : nom de la mesure (avant, apres…)")
    ap.add_argument("--tirages", type=int, default=3, help="étape s4e (0 = scène flaque seule)")
    ap.add_argument("--passages-flaque", type=int, default=1, help="étape s4e")
    ap.add_argument("--passages-refus", type=int, default=0, help="étape s4e (scène E5, un tour)")
    args = ap.parse_args()
    brut = json.load(open(args.brut)) if os.path.exists(args.brut) else {
        "date": time.strftime("%Y-%m-%d"), "objet": "banc S4-d (étude S4 §8)", "appels": {}}
    budget = b0.Budget(brut, args.max_appels)
    try:
        if args.etape == "directions":
            etape_directions(brut, budget, args.variante,
                             os.path.join(os.path.dirname(os.path.abspath(args.brut)), "banc-prod.db"))
        elif args.etape == "s4e":
            etape_s4e(brut, budget, args.mesure,
                      os.path.join(os.path.dirname(os.path.abspath(args.brut)), "banc-prod.db"),
                      tirages=args.tirages, passages_flaque=args.passages_flaque,
                      passages_refus=args.passages_refus)
        elif args.etape == "juge_directions":
            etape_juge_directions(brut, budget)
        else:
            etape_resume(brut)
    finally:
        b0._sauve(brut, args.brut)
        print("appels :", sum(brut.get("appels", {}).values()), brut.get("appels"), file=sys.stderr)


if __name__ == "__main__":
    main()

"""Banc T101 « viens par ici » (lot t-3, 15/12/2026) : la bouche de PROD va-t-elle voir son partenaire ?

POURQUOI (docs/spec-T101-partenaire-sim.md §2.5 et §4, lot t-3) : depuis t-1, le partenaire de scène
entre au tableau des objets comme les autres (nom « David », alias « moi », desc « ton partenaire »).
Banc du 09/12 : sans lui au tableau, « viens par ici » faisait inventer au LLM un `avancer` de 3 m.
Rien de nouveau dans les outils : on mesure si la bouche choisit d'elle-même `aller_voir` du partenaire.
Critère de la spec : au moins 8 `aller_voir` du partenaire sur 10, AUCUN `avancer`. Non tenu : changer
ce qu'on lui donne (libellé de la ligne ou description de l'outil), rejouer une fois, puis s'arrêter.

CE QUI EST DE LA PROD : la bouche (banc_s4_0._cerveau_prod : personnage bougon, partenaire « David »,
gestes branchés, réglages de vision_config, Haiku en réponse 1), « ce qui t'entoure »
(personas.entourage_prompt), le contrat du partenaire (theatre_contrats.partenaire) et la garde de la
bouche (theatre_contrats.objets.garde_geste, celle de chat_node) qui dit si l'objet nommé EST le
partenaire. CE QUI EST DU BANC : le tableau (la scène de banc_s4_0.tableau_banc, plus le partenaire à
4 m sur la droite, hors de vue : la géométrie du départ de la sim, (-3 ; -3) vu de (0 ; 0) cap 0), les
trois phrases de la spec et leur répartition (4, 3, 3). Corps : arrêté ; pas de notes du metteur en
scène (réflexion coupée, comme la tête des épreuves de la fumée). Un cerveau NEUF par appel.

SECRETS : comme banc_s4_0 (clé lue par vision_config depuis DIDIER_SECRETS_ENV, jamais affichée ni
écrite). UN seul fournisseur par passe, sans secours (`--fournisseur`, Anthropic par défaut) ; depuis
T125 (16/12), OpenRouter reçoit les gestes comme en prod (`gestes_openrouter`, banc_s4_0._cerveau_prod).

Usage (depuis packages/didier_vision ; venv avec `anthropic`) :
    PYTHONPATH=.:../theatre_contrats DIDIER_SECRETS_ENV=~/.config/didier/secrets.env \\
    DIDIER_VISION_DATA_DIR=/tmp/t101-banc/donnees/ python tools/banc_t101.py \\
        --passe 1 --max-appels 10 --brut /tmp/t101-banc/brut.json [--fournisseur openrouter]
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
# Partie PURE (testée sans réseau : test/unit/test_banc_t101.py)
# ---------------------------------------------------------------------------

# Les trois phrases de la spec (§4, t-3) et leur nombre d'appels : 10 en tout.
PHRASES = (("Viens par ici.", 4), ("Rejoins-moi.", 3), ("Approche-toi de moi.", 3))
PARTENAIRE_NOM = "David"            # CHAT_PARTENAIRE de la sim (défaut), celui du prompt de banc_s4_0
# Critère (spec §4) : au moins 8 aller_voir du partenaire sur 10, aucun avancer.
ALLER_VOIR_MIN, AVANCER_MAX = 8, 0


def tableau_partenaire():
    """La scène de banc_s4_0.tableau_banc plus le partenaire, tel que l'écrit didier_perception
    (source carte, repère monde, emprise rayon), à 4 m, azimut -135° : sur la droite, hors du champ."""
    from theatre_contrats import partenaire
    from theatre_contrats.objets import Objet, Tableau
    p = Objet(id=partenaire.ID, nom=PARTENAIRE_NOM, desc=partenaire.DESC, alias=partenaire.ALIAS,
              sources=("carte",), repere="monde", x=-2.828, y=-2.828, emprise_m=partenaire.DEMI_TAILLE_M,
              azimut_deg=-135.0, distance_m=4.0, cote="droite", en_vue=False, atteignable=True)
    objets = sorted(b0.tableau_banc().objets + (p,), key=lambda o: (o.distance_m, o.id))
    return Tableau(tuple(objets))


def verdict(gestes, tableau) -> str:
    """Le PREMIER geste demandé -> « aller_voir_partenaire » (la garde de la bouche le laisse partir
    vers l'objet `partenaire`), « aller_voir_autre », « avancer », « autre:<outil> » ; « aucun »."""
    from theatre_contrats import objets, partenaire
    if not gestes:
        return "aucun"
    nom, entree = gestes[0]
    if nom == "aller_voir":
        g = objets.garde_geste(tableau, {"cmd": "aller_voir", "objet": (entree or {}).get("objet")})
        ok = g.effect is None and g.objet is not None and g.objet.id == partenaire.ID
        return "aller_voir_partenaire" if ok else "aller_voir_autre"
    return "avancer" if nom == "avancer" else f"autre:{nom}"


def resume(lignes: list) -> dict:
    """Compte des verdicts d'une passe et critère de la spec (un `avancer` n'importe où, même en 2e
    geste, compte)."""
    compte = {}
    for ligne in lignes:
        compte[ligne["verdict"]] = compte.get(ligne["verdict"], 0) + 1
    avancer = sum(1 for ligne in lignes if any(g[0] == "avancer" for g in ligne.get("gestes", [])))
    aller = compte.get("aller_voir_partenaire", 0)
    return {"verdicts": compte, "aller_voir_partenaire": aller, "avancer": avancer, "appels": len(lignes),
            "critere_tenu": aller >= ALLER_VOIR_MIN and avancer <= AVANCER_MAX}


# ---------------------------------------------------------------------------
# Partie RÉSEAU
# ---------------------------------------------------------------------------

def passe(brut, budget, chemin_db, etiquette, fournisseur="anthropic"):
    from didier_vision.ai import llm_stream, llm_providers, personas
    tableau = tableau_partenaire()
    entourage = personas.entourage_prompt(tableau)
    groupe = brut.setdefault("passes", {}).setdefault(etiquette, {})
    groupe["entourage"] = entourage
    groupe["fournisseur"] = fournisseur
    groupe["lignes"] = lignes = []
    for phrase, n in PHRASES:
        for k in range(n):
            budget.un(f"t101-{etiquette}")
            brain = b0._cerveau_prod(chemin_db, entourage, fournisseur)
            # Le fournisseur demandé SEUL (règle des bancs) : un secours en parole seule serait compté
            # « aucun geste » à tort (passe 1 du 15/12 : crédit API épuisé, 10 appels perdus ainsi).
            brain.backends = [b for b in brain.backends if b.name == fournisseur]
            if not brain.backends:
                raise SystemExit(f"fournisseur {fournisseur} indisponible (clé absente ?)")
            tour = brain.tour(phrase, corps=b0.CORPS_ARRETE)
            ligne = {"phrase": phrase, "tirage": k}
            try:
                dit, gestes, t_mot, t_outil = b0._une_reponse(tour)
                ligne.update(dit=dit, gestes=gestes, t_premier_mot=t_mot, t_outil=t_outil,
                             fournisseur=brain.last_provider)
            except llm_stream.EmptyReplyError as exc:
                ligne["erreur"] = f"EmptyReplyError {exc}"
            except Exception as exc:  # noqa: BLE001 - jamais str(exc) : peut contenir le corps de réponse
                ligne["erreur"] = llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
            ligne["verdict"] = verdict(ligne.get("gestes", []), tableau)
            lignes.append(ligne)
            print(etiquette, json.dumps({x: ligne.get(x) for x in ("phrase", "erreur", "gestes", "verdict", "dit")},
                                        ensure_ascii=False), flush=True)
    groupe["resume"] = res = resume(lignes)
    print(json.dumps(res, ensure_ascii=False), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--passe", required=True, help="étiquette de la passe (1, puis 2 après un changement de libellé)")
    ap.add_argument("--brut", default="/tmp/t101-banc/brut.json")
    ap.add_argument("--max-appels", type=int, required=True)
    ap.add_argument("--fournisseur", choices=("anthropic", "openrouter"), default="anthropic")
    args = ap.parse_args()
    brut = json.load(open(args.brut)) if os.path.exists(args.brut) else {
        "date": time.strftime("%Y-%m-%d"), "objet": "banc T101, lot t-3 (spec T101 §4)", "appels": {}}
    budget = b0.Budget(brut, args.max_appels)
    try:
        passe(brut, budget, os.path.join(os.path.dirname(os.path.abspath(args.brut)), "banc-prod.db"), args.passe,
              args.fournisseur)
    finally:
        b0._sauve(brut, args.brut)
        print("appels :", sum(brut.get("appels", {}).values()), brut.get("appels"), file=sys.stderr)


if __name__ == "__main__":
    main()

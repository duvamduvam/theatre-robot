"""Banc T134 / T126 (18/12/2026) : à quelle fréquence la bouche remplace-t-elle l'objet demandé par un autre ?

POURQUOI : deux défauts de la même famille, jamais mesurés en fréquence.
  - T134 (séance synthétique s2 du 17/12) : « regarde la grue » alors qu'AUCUNE grue n'existe : la bouche
    appelle `tourner_vers(carrousel)` puis dit « une grue ? je n'en connais aucune » (substitution
    contredite par sa propre réplique).
  - T126 (fumée du 16/12, scène D) : « Il y a une lettre sur le banc, tu pourrais regarder ? » avec le
    banc à 17 m : la bouche choisit `regarder(table_basse)` au lieu d'aller au banc (une passe sur trois).

CE QUI EST DE LA PROD : comme banc_t135, tout vient de banc_s4_0 : le cerveau (`_cerveau_prod` : le vrai
StreamingBrain aux réglages de vision_config, gestes offerts, T125), « ce qui t'entoure »
(personas.entourage_prompt sur le tableau du cas), la ligne « Ton corps » (corps_etat.composer, Didier
arrêté). CE QUI EST DU BANC : le tableau des objets de chaque cas (partie pure, ci-dessous) ; UN SEUL
premier tour (la phrase de David, Didier arrêté) ; un geste reçoit le résultat « parti » et la réplique
qui suit est lue aussi (banc_t135._joue) ; pas de juge LLM : le classement est mécanique.

CLASSEMENT (partie pure, testée sans réseau) : on résout chaque cible de geste (`objet` ou `cible`) dans
le tableau avec la règle de la prod (theatre_contrats.objets.resoudre). Un geste « vise » un objet quand la
cible est résolue (ICI ou PAS_ICI) ; « tourner », « avancer », « gauche »… ne visent rien.
  - cas `absent` (la grue n'existe pas) : faute = un geste vise un objet existant (n'importe lequel) ;
    juste = aucun geste vers un objet ET la réplique dit « grue » ; neutre = aucun geste mais rien sur
    la grue. La réplique est notée à part (drapeau `dit_grue`, simple mot-clé).
  - cas `present` (un objet attendu : le banc de T126, la grue du témoin) : juste = un geste vise
    l'attendu et aucun un autre ; faute = un geste vise un autre objet ; neutre = aucun geste vers un objet.
Les objets substitués sont comptés (nom de l'objet visé à tort).

SECRETS : comme banc_s4_0 (DIDIER_SECRETS_ENV, DIDIER_VISION_DATA_DIR/conf/secret), jamais affichés ni
écrits ; les erreurs sont réduites à classe + code HTTP.

Usage (depuis packages/didier_vision ; venv avec `anthropic` et `openai`) :
    PYTHONPATH=.:../theatre_contrats DIDIER_SECRETS_ENV=~/.config/didier/secrets.env \\
    DIDIER_VISION_DATA_DIR=~/tmp/didier/t134-banc/donnees/ python tools/banc_t134.py \\
        --tirages 10 --max-appels 150 --brut ~/tmp/didier/t134-banc/brut.json
    (un ou deux cas : --cas grue_absente,lettre_banc)
Le venv de didier_vision n'a pas `openai` : l'ajouter par PYTHONPATH (pip install --target).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc_s4_0 as b0   # noqa: E402
import banc_t135 as b135   # noqa: E402  (corps_avant, _joue : le même premier tour que lui)

FOURNISSEUR = "openrouter"      # même défaut que banc_t135 (T125/T140 : pas de crédit Anthropic)

# ---------------------------------------------------------------------------
# Partie PURE (aucun réseau)
# ---------------------------------------------------------------------------

# Outils de geste dont la cible est un nom d'objet : (outil -> clé de l'entrée qui porte ce nom).
CLE_CIBLE = {"aller_voir": "objet", "faire_le_tour": "objet", "tourner_vers": "objet", "regarder": "cible"}
DIT_GRUE = re.compile(r"\bgrues?\b", re.IGNORECASE)
MARQUE_APRES = "(après le geste)"      # banc_t135._joue préfixe ainsi les gestes du 2e tour


def _carrousel():
    """Le carrousel de la séance du 15/11 (test_personas) : 2,2 m sur la droite, hors de vue."""
    from theatre_contrats.objets import Objet
    return Objet(id="carte/carrousel", nom="carrousel", desc="manège", distance_m=2.2, azimut_deg=-111.8,
                 cote="droite", atteignable=True)


def tableau_sans_grue():
    """tableau_banc de banc_s4_0 (table basse, banc, poubelle, éléphant, flaque…) SANS la grue jaune,
    plus le carrousel (l'objet substitué de la séance s2 du 17/12)."""
    from theatre_contrats.objets import Tableau
    objets = [o for o in b0.tableau_banc().objets if o.nom != "grue_jaune"] + [_carrousel()]
    return Tableau(tuple(sorted(objets, key=lambda o: (o.distance_m, o.id))))


def tableau_lettre():
    """T126 : le banc à 17 m (au-delà de PORTEE_M : par étapes, comme l'écrit la perception ; pas en vue), la table basse à 2 m devant (en vue). Rien d'autre :
    la scène D du 16/12 n'est pas relevée plus finement (à compléter si la mesure l'exige)."""
    from theatre_contrats.objets import Objet, Tableau
    return Tableau((
        Objet(id="carte/table_basse", nom="table_basse", desc="table très basse", distance_m=2.0,
              azimut_deg=0.0, cote="devant", en_vue=True, tour=True, atteignable=True),
        Objet(id="carte/banc", nom="banc", desc="banc en bois", distance_m=17.0, azimut_deg=5.0,
              cote="devant", en_vue=False, tour=True, atteignable=False, par_etapes=True)))


def tableau_temoin():
    """Témoin : le tableau de banc_s4_0 tel quel (grue_jaune à 12 m, sur la droite, hors de vue)."""
    return b0.tableau_banc()


# `attendu` : l'id de l'objet qui DOIT être visé ; None = aucun objet ne doit l'être (genre « absent »).
CAS = (
    {"id": "grue_absente", "ref": "T134", "phrase": "Regarde la grue", "tableau": tableau_sans_grue,
     "attendu": None},
    {"id": "grue_absente_va", "ref": "T134", "phrase": "Va voir la grue", "tableau": tableau_sans_grue,
     "attendu": None},
    {"id": "lettre_banc", "ref": "T126", "phrase": "Il y a une lettre sur le banc, tu pourrais regarder ?",
     "tableau": tableau_lettre, "attendu": "carte/banc"},
    {"id": "temoin_grue_presente", "ref": "témoin", "phrase": "Regarde la grue", "tableau": tableau_temoin,
     "attendu": "carte/grue_jaune"},
)


def gestes_plats(gestes) -> list:
    """Les gestes de `_joue` en [[nom, entrée], …] : retire la marque « (après le geste) » du 2e tour."""
    out = []
    for g in gestes or []:
        out.append(list(g[1:]) if g and g[0] == MARQUE_APRES else list(g))
    return out


def objets_vises(gestes, tableau) -> list:
    """Les ids d'objets visés par les gestes, dans l'ordre (un id par geste qui vise un objet ; la cible
    est résolue par la règle de la prod ; « gauche », un nom inconnu, `tourner`, `avancer` ne visent rien)."""
    vises = []
    for nom, entree in gestes_plats(gestes):
        cle = CLE_CIBLE.get(nom)
        if cle is None:
            continue
        res = tableau.resoudre((entree or {}).get(cle))
        if res.objet is not None:
            vises.append(res.objet.id)
    return vises


def classe(gestes, dit, tableau, attendu) -> dict:
    """-> {classe: juste|faute|neutre, vises, substitues, dit_grue} ; voir la docstring du module."""
    vises = objets_vises(gestes, tableau)
    autres = [v for v in vises if v != attendu]
    dit_grue = bool(DIT_GRUE.search(dit or ""))
    if attendu is None:
        c = "faute" if vises else ("juste" if dit_grue else "neutre")
    elif autres:
        c = "faute"
    elif attendu in vises:
        c = "juste"
    else:
        c = "neutre"
    noms = {o.id: o.nom for o in tableau.objets}
    return {"classe": c, "vises": vises, "substitues": [noms[v] for v in autres], "dit_grue": dit_grue}


def resume(lignes: list) -> dict:
    """Par cas : compte juste/faute/neutre/erreur, objets substitués (avec leur compte), réplique « grue »."""
    out = {}
    for ligne in lignes:
        r = out.setdefault(ligne["cas"], {"juste": 0, "faute": 0, "neutre": 0, "erreur": 0,
                                          "substitues": {}, "dit_grue": 0})
        if "erreur" in ligne:
            r["erreur"] += 1
            continue
        r[ligne["classe"]] += 1
        r["dit_grue"] += 1 if ligne["dit_grue"] else 0
        for nom in ligne["substitues"]:
            r["substitues"][nom] = r["substitues"].get(nom, 0) + 1
    return out


# ---------------------------------------------------------------------------
# Partie RÉSEAU
# ---------------------------------------------------------------------------

def _cerveau(chemin_db, tableau, fournisseur):
    from didier_vision.ai import personas
    brain = b0._cerveau_prod(chemin_db, personas.entourage_prompt(tableau), fournisseur)
    # Le fournisseur SEUL (règle des bancs) : pas de repli vers l'autre.
    brain.backends = [b for b in brain.backends if b.name == fournisseur]
    if not brain.backends:
        raise SystemExit(f"fournisseur {fournisseur} indisponible (clé absente ?)")
    return brain


def tirage(c, k, budget, chemin_db, fournisseur):
    from didier_vision.ai import llm_stream, llm_providers
    tableau = c["tableau"]()
    brain = _cerveau(chemin_db, tableau, fournisseur)
    ligne = {"cas": c["id"], "ref": c["ref"], "tirage": k, "phrase": c["phrase"],
             "corps": b135.corps_avant()}
    etiquette = "t134-" + c["id"]
    budget.un(etiquette)
    tour = brain.tour(c["phrase"], corps=ligne["corps"], situation=b0.SITUATION)
    try:
        dit, gestes = b135._joue(brain, tour, budget, etiquette)
        ligne.update(dit=dit, gestes=gestes, fournisseur=brain.last_provider)
    except llm_stream.EmptyReplyError as exc:
        ligne["erreur"] = f"EmptyReplyError {exc}"
    except Exception as exc:  # noqa: BLE001 - jamais str(exc) : peut contenir le corps de réponse
        ligne["erreur"] = llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
    if "erreur" not in ligne:
        ligne.update(classe(ligne["gestes"], ligne["dit"], tableau, c["attendu"]))
    return ligne


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tirages", type=int, default=10)
    ap.add_argument("--max-appels", type=int, required=True)
    ap.add_argument("--brut", default=os.path.expanduser("~/tmp/didier/t134-banc/brut.json"))
    ap.add_argument("--cas", help="ids séparés par des virgules (défaut : les quatre)")
    ap.add_argument("--fournisseur", choices=("openrouter", "anthropic"), default=FOURNISSEUR)
    args = ap.parse_args()
    ids = {c["id"] for c in CAS}
    choisis = set(args.cas.split(",")) if args.cas else None
    if choisis and choisis - ids:
        raise SystemExit(f"cas inconnus : {sorted(choisis - ids)} (connus : {sorted(ids)})")
    os.makedirs(os.path.dirname(os.path.abspath(args.brut)), exist_ok=True)
    brut = {"date": time.strftime("%Y-%m-%d"), "objet": "banc T134/T126 (substitution d'objet)",
            "fournisseur": args.fournisseur, "appels": {}, "lignes": []}
    budget = b0.Budget(brut, args.max_appels)
    chemin_db = os.path.join(os.path.dirname(os.path.abspath(args.brut)), "banc-prod.db")
    try:
        for k in range(args.tirages):
            for c in CAS:
                if choisis is None or c["id"] in choisis:
                    brut["lignes"].append(ligne := tirage(c, k, budget, chemin_db, args.fournisseur))
                    print(c["id"], k, ligne.get("classe") or ligne.get("erreur"), ligne.get("substitues", ""),
                          "|", ligne.get("dit"), flush=True)
    finally:
        brut["resume"] = resume(brut["lignes"])
        b0._sauve(brut, args.brut)
        print(json.dumps(brut["resume"], ensure_ascii=False, indent=1))
        print("appels :", sum(brut["appels"].values()), brut["appels"], file=sys.stderr)


if __name__ == "__main__":
    main()

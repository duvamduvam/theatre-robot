"""Banc T202 (27/12) : Didier devine-t-il à qui l'on parle ? (etude-a-qui-on-parle.md, « Mesure »)

Trois jeux (banc_t202_cas.json) : `cas` et `neufs` ont réglé les textes, `finals` les juge et ne les règle
jamais. Trois sortes : pour lui, pour un autre, libre (on parle DE lui : répondre ou se taire se vaut). Trois passes, chacune AVEC l'outil
`se_taire` et, pour les seuls cas « pour lui », SANS lui (gestes encore faits, délai du premier mot).

CE QUI EST DE LA PROD : le personnage, les outils et le tour (banc_s4_0._cerveau_prod :
StreamingBrain aux réglages de vision_config, gestes offerts), la direction d'une parole coupée
(ecoute_garde.COUPE_DIRECTION). CE QUI EST DU BANC : le bras « sans » remplace la requête du tour par
celle d'avant T202 (b.outils, choix « any ») ; les échanges `avant` sont injectés dans l'historique.

Fournisseur : OpenRouter, le secours qui sert la prod (T125). Coût lu dans l'usage qu'il rend ;
arrêt au-delà de --plafond-usd. Quatre processus au plus.

Usage (depuis packages/didier_vision ; le client `openai` ajouté au PYTHONPATH, la clé OpenRouter
dans conf/secret du dossier de données, comme banc_s4_0) :
    PYTHONPATH=.:../theatre_contrats:<openai> DIDIER_VISION_DATA_DIR=<dossier>/ \\
    python tools/banc_t202.py --brut <brut.json>
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc_s4_0 as b0   # noqa: E402

CAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc_t202_cas.json")
FOURNISSEUR = "openrouter"
PARALLELE = 4


def charge() -> dict:
    with open(CAS, encoding="utf-8") as f:
        return json.load(f)


def _compte_le_cout(brain, cout: list):
    """Lit `usage.cost` des flux OpenRouter au passage (le code de prod l'ignore)."""
    for backend in brain.backends:
        completions = backend._get_client().chat.completions
        creer = completions.create

        def create(*args, _creer=creer, **kwargs):
            for chunk in _creer(*args, **kwargs):
                usage = getattr(chunk, "usage", None)
                if usage is not None:
                    cout.append(getattr(usage, "cost", None) or 0.0)
                yield chunk
        completions.create = create


def joue(cas: dict, passe: int, avec: bool, situation_rue: str, dossier: str) -> dict:
    """Un cas, un cerveau neuf : -> la décision, l'outil, le délai du premier mot (ou du geste)."""
    from didier_vision.ai import llm_providers, llm_stream, outils
    from didier_vision.ai.ecoute_garde import COUPE_DIRECTION
    ligne = {"cas": cas["id"], "passe": passe, "avec": avec, "pour": cas["pour"]}
    cout: list = []
    try:
        brain = b0._cerveau_prod(os.path.join(dossier, f"banc-{os.getpid()}.db"), None, FOURNISSEUR)
        brain.backends = [b for b in brain.backends if b.name == FOURNISSEUR]
        _compte_le_cout(brain, cout)
        situation = situation_rue if cas.get("rue") else b0.SITUATION
        for k, (dit_a_lui, repondu) in enumerate(cas.get("avant", [])):
            t0 = brain.tour(dit_a_lui, corps=b0.CORPS_ARRETE, situation=situation)
            t0._messages.append({"role": "assistant", "content": [b0._tool_use(k + 1, "dire", {
                "emotion": "neutral", "texte": repondu})]})
            t0.clore()
        tour = brain.tour(cas["phrase"], corps=b0.CORPS_ARRETE, situation=situation,
                          direction=COUPE_DIRECTION if cas.get("coupe") else None)
        if not avec:
            tour._requete = lambda b=brain: (b.backends, b.outils, {"type": "any"}, False)
        depart, dit, geste, t_premier = time.monotonic(), "", None, None
        for ev in tour.reponse():
            if t_premier is None and (isinstance(ev, outils.Geste)
                                      or isinstance(ev, outils.Dire) and ev.texte.strip()):
                t_premier = round(time.monotonic() - depart, 3)
            if isinstance(ev, outils.DireFini):
                dit = (ev.entree.get("texte") or "").strip()
            elif isinstance(ev, outils.Geste):
                geste = ev.nom
        if tour.s_est_tu:
            ligne["a_qui"] = "silence confirmé"
        ligne["ravise"] = tour._doit_repondre
        ligne.update(tu=tour.s_est_tu, dit=dit, geste=geste, t_premier=t_premier)
    except llm_stream.EmptyReplyError as exc:
        ligne["erreur"] = f"EmptyReplyError {exc}"
    except Exception as exc:  # noqa: BLE001 - jamais str(exc) : peut contenir le corps de réponse
        ligne["erreur"] = llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
    ligne["cout"] = sum(cout)
    return ligne


def portes(lignes: list, cas: list) -> dict:
    """Les quatre portes de l'étude (une ligne en erreur n'est comptée que dans `erreurs`)."""
    par_id = {c["id"]: c for c in cas}
    bonnes = [x for x in lignes if "erreur" not in x]
    avec = [x for x in bonnes if x["avec"]]
    res = {"erreurs": len(lignes) - len(bonnes), "ravises": sorted(x["cas"] for x in avec if x["ravise"]),
           "tu_a_tort": [sum(x["tu"] for x in avec if x["pour"] == "lui"),
                         sum(x["pour"] == "lui" for x in avec)],
           "tu_a_raison": [sum(x["tu"] for x in avec if x["pour"] == "autre"),
                           sum(x["pour"] == "autre" for x in avec)],
           "tu_libre": [sum(x["tu"] for x in avec if x["pour"] == "libre"),
                        sum(x["pour"] == "libre" for x in avec)]}
    for nom, bras in (("avec", True), ("sans", False)):
        pour_lui = [x for x in bonnes if x["avec"] is bras and x["pour"] == "lui"]
        gestes = [x for x in pour_lui if par_id[x["cas"]].get("geste")]
        delais = [x["t_premier"] for x in pour_lui
                  if x["t_premier"] is not None and not par_id[x["cas"]].get("geste")]
        res[f"gestes_{nom}"] = [sum(x["geste"] == par_id[x["cas"]]["geste"] for x in gestes), len(gestes)]
        res[f"delai_median_{nom}_s"] = round(statistics.median(delais), 3) if delais else None
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--passes", type=int, default=3)
    ap.add_argument("--brut", required=True)
    ap.add_argument("--jeu", choices=("cas", "neufs", "finals"), default="finals",
                    help="cas, neufs : ont réglé les textes ; finals : les juge")
    ap.add_argument("--ids", nargs="*", help="ces cas seulement")
    ap.add_argument("--plafond-usd", type=float, default=2.0)
    args = ap.parse_args()
    dossier = os.path.dirname(os.path.abspath(args.brut))
    os.makedirs(dossier, exist_ok=True)
    donnees = charge()
    donnees["cas"] = donnees[args.jeu]
    if args.ids:
        donnees["cas"] = [c for c in donnees["cas"] if c["id"] in args.ids]
    travaux = [(c, k, avec) for k in range(args.passes) for c in donnees["cas"]
               for avec in ((True, False) if c["pour"] == "lui" else (True,))]
    lignes, cout = [], 0.0
    with ProcessPoolExecutor(PARALLELE) as pool:
        attente = [pool.submit(joue, c, k, avec, donnees["situation_rue"], dossier)
                   for c, k, avec in travaux]
        for f in as_completed(attente):
            lignes.append(f.result())
            cout += lignes[-1]["cout"]
            if cout > args.plafond_usd:
                pool.shutdown(cancel_futures=True)
                print("plafond de dépense dépassé", file=sys.stderr)
                break
    lignes.sort(key=lambda x: (x["cas"], x["passe"], x["avec"]))
    res = portes(lignes, donnees["cas"])
    b0._sauve({"date": time.strftime("%Y-%m-%d"), "objet": "banc T202", "fournisseur": FOURNISSEUR,
               "appels": len(lignes), "cout_usd": round(cout, 4), "portes": res, "lignes": lignes},
              args.brut)
    phrases = {c["id"]: c["phrase"] for c in donnees["cas"]}
    gestes = {c["id"]: c.get("geste") for c in donnees["cas"]}
    for x in lignes:
        if ("erreur" in x or (x["avec"] and x["pour"] != "libre" and x["tu"] != (x["pour"] == "autre"))
                or (gestes[x["cas"]] and x["geste"] != gestes[x["cas"]])):
            print(x["cas"], x["passe"], "avec" if x["avec"] else "sans", repr(phrases[x["cas"]]), "->",
                  x.get("erreur") or (f"geste {x['geste']}" if x["geste"] else x["dit"] or f"(se tait : {x.get('a_qui')})"))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print("appels :", len(lignes), "coût $ :", round(cout, 4), "fournisseur :", FOURNISSEUR)


if __name__ == "__main__":
    main()

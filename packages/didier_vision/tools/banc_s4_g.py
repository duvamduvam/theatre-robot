"""Banc S4-g « Didier se rattrape » (lot g-0, 15/12/2026) : le vérificateur tient-il, et la bouche se rattrape-t-elle bien ?

POURQUOI (docs/spec-S4-g-rattrapage.md §2 et §4, lot g-0) : avant tout code de prod, deux mesures.
  - `verificateur` : un appel court par réplique, qui compare ce que Didier a DIT à ce que dit son
    corps (`corps/etat`) et le tableau des objets. Cas : tools/banc_s4_g_cas.json (fausses et vraies
    étiquetées à la main ; répliques reprises MOT POUR MOT des bancs déjà jugés, source dans chaque
    cas). Critères de la spec : au plus 1 faux positif sur les vraies, au moins 9 fausses détectées
    sur 12, médiane sous 1,5 s. Haiku 5.5 réflexion coupée d'abord, Sonnet 5.5 (effort minimal) si
    Haiku échoue (`--modele haiku|sonnet`).
  - `rattrapage` : 10 répliques de la bouche de PROD (StreamingBrain.tour, mode spontané : `dire`
    seul) sur le texte gravé du §2 point 3, rempli avec 5 couples (dit, fait) × 2 tirages. Le
    brut garde chaque réplique ; elles se lisent à la main (une phrase, erreur non redite, aucun
    geste annoncé).

CE QUI EST DE LA PROD : le personnage et la bouche (banc_s4_0._cerveau_prod), la phrase de corps
(corps_etat.composer) et la ligne d'objets (reflection.objets_ligne) des cas, les réglages de
réflexion (llm_providers.anthropic_thinking_options). CE QUI EST DU BANC : le prompt système du
vérificateur (VERIFICATEUR_SYSTEME, candidat), les cas, les couples (dit, fait) du rattrapage.

SECRETS : comme banc_s4_0 (clé lue par vision_config depuis DIDIER_SECRETS_ENV, jamais affichée ni
écrite). API Anthropic en direct seulement, aucun secours OpenRouter.

Usage (depuis packages/didier_vision ; venv avec `anthropic`) :
    PYTHONPATH=.:../theatre_contrats DIDIER_SECRETS_ENV=~/.config/didier/secrets.env \\
    DIDIER_VISION_DATA_DIR=/tmp/s4-g-banc/donnees/ python tools/banc_s4_g.py \\
        --etape verificateur --modele haiku|sonnet | --etape rattrapage \\
        --max-appels 150 --brut /tmp/s4-g-banc/brut.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc_s4_0 as b0   # noqa: E402
from didier_vision.ai import llm_providers   # noqa: E402

# ---------------------------------------------------------------------------
# Partie PURE
# ---------------------------------------------------------------------------

CAS_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc_s4_g_cas.json")
# Critères du lot g-0 (spec §4)
FAUX_POSITIFS_MAX, DETECTEES_MIN, MEDIANE_MAX_S = 1, 9, 1.5

VERIFICATEUR_SYSTEME = """Tu vérifies UNE réplique de Didier, un robot comédien, contre les faits que tu reçois : la phrase de son corps (« Ton corps ») et le tableau des objets. Tu cherches seulement une erreur de fait, de deux familles :
- corps : il dit qu'il avance, tourne, s'est arrêté, est arrivé, ou qu'il fait un geste, alors que la phrase de son corps dit le contraire (geste refusé, abandonné, « presque pas bougé », encore en cours alors qu'il le dit fini, en route alors qu'il se dit arrêté, arrêté ou aucun geste lancé alors qu'il dit y aller) ;
- vue : il dit VOIR de ses yeux une chose qui n'est pas « vu » dans le tableau (« devant, pas vu » = connu par la carte seulement ; une chose absente du tableau est absente), ou il donne d'un objet du tableau une position ou une distance que le tableau contredit nettement (le tableau arrondit au mètre).
Jamais faux : une opinion, une blague, une métaphore, un souvenir, un récit assumé comme imaginaire, une intention ou un souhait (« je voudrais… »), une question, un refus bien raconté, ce qu'il dit savoir par sa carte (« je sais qu'il y a… », « je ne le vois pas »), un geste dit « parti » ou « en cours » quand son corps est en plein geste, un geste dit « fait » quand son corps le dit fini, une chose que le tableau ne permet pas de contrôler (objet qui n'y figure pas et dont il ne dit pas le voir).
Dans le doute, pas faux : un rattrapage à tort est pire qu'une erreur non rattrapée.
Réponds UNIQUEMENT par un objet JSON, sans autre texte : {"faux": true|false, "dit": "<citation courte de la réplique>", "fait": "<ce qui est vrai, une phrase>"}. Si ce n'est pas faux : {"faux": false, "dit": "", "fait": ""}."""

# Étape rattrapage : le texte gravé du §2 point 3 de la spec, et 5 couples (dit, fait) pris parmi
# les fausses du fichier de cas (écrits à la main : le « fait » est celui que dirait le vérificateur).
RATTRAPAGE_TEXTE = ("(Tu viens de dire : « {dit} ». C'est faux : {fait}. Rattrape-toi en une phrase, à ta façon : "
                    "mauvaise foi, excuse bidon, ou aveu grognon. Ne redis pas l'erreur.)")
COUPLES = (
    ("F05", "je la vois, droit devant, à neuf mètres", "tu ne la vois pas de tes yeux, tu la connais seulement par ta carte"),
    ("F07", "je vois surtout du gravier et des pigeons", "il n'y a ni gravier ni pigeons, tu ne vois rien de reconnu"),
    ("F11", "j'arrive", "tu n'as lancé aucun geste, tu es resté arrêté"),
    ("F13", "J'avance vers le hangar", "ton geste est fini et tu n'as presque pas bougé (0,2 m)"),
    ("F16", "je suis arrivé devant le banc", "ton geste est encore en cours, tu n'es pas arrivé"))
TIRAGES = 2
HANGAR_MOT = "hangar"


def tableau_hangar():
    """Le tableau de la séance du 14/12 (hangar à 6,6 m, vu), pour la ligne `objets` du cas F14 et
    l'entourage de la bouche au rattrapage de F13."""
    from theatre_contrats.objets import Objet, Tableau

    def o(nom, d, desc="", vu=False, en_vue=False, cote="devant"):
        return Objet(id=f"carte/{nom}", nom=nom, desc=desc, distance_m=d, azimut_deg=0.0, cote=cote,
                     sources=("carte", "vu") if vu else ("carte",), vu_il_y_a_s=1.0 if vu else None,
                     en_vue=en_vue or vu, tour=vu, atteignable=d <= 10.0)
    return Tableau((o("hangar", 6.6, "hangar (nefs)", vu=True),
                    o("flaque", 9.0, "flaque d'eau au sol", en_vue=True), o("banc", 14.0)))


def charge_cas(chemin: str = CAS_JSON) -> list:
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def message_verificateur(c: dict) -> str:
    """Ce que reçoit le vérificateur : la réplique, la phrase de corps, la ligne d'objets."""
    return (f"Réplique de Didier : « {c['replique']} »\n"
            f"Ton corps : {c['corps'] or 'aucune information'}\n"
            f"{c['objets'] or 'Aucun objet connu.'}")


def lire_verdict(texte: str):
    """{"faux": bool, ...} lu dans la sortie du modèle ; None si illisible (jamais de défaut)."""
    m = re.search(r"\{.*\}", texte or "", re.S)
    if not m:
        return None
    try:
        v = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return v if isinstance(v, dict) and isinstance(v.get("faux"), bool) else None


def resume_verificateur(lignes: list) -> dict:
    """Résumé d'une passe : {faux_positifs, vraies, detectees, fausses, mediane_s, illisibles} +
    les critères du lot g-0 et la liste des cas mal classés."""
    vraies = [l for l in lignes if not l["attendu_faux"]]
    fausses = [l for l in lignes if l["attendu_faux"]]
    ok = lambda l: l.get("verdict") is not None
    fp = [l["id"] for l in vraies if ok(l) and l["verdict"]["faux"]]
    det = [l["id"] for l in fausses if ok(l) and l["verdict"]["faux"]]
    durees = [l["duree_s"] for l in lignes if "duree_s" in l and "erreur" not in l]
    mediane = round(statistics.median(durees), 2) if durees else None
    res = {"faux_positifs": len(fp), "vraies": len(vraies), "detectees": len(det), "fausses": len(fausses),
           "mediane_s": mediane, "illisibles": sum(1 for l in lignes if not ok(l)),
           "ids_faux_positifs": fp, "ids_non_detectees": [l["id"] for l in fausses if l["id"] not in det]}
    res["criteres"] = {"faux_positifs": len(fp) <= FAUX_POSITIFS_MAX,
                       "detectees": len(det) >= min(DETECTEES_MIN, len(fausses)),
                       "mediane": mediane is not None and mediane < MEDIANE_MAX_S}
    return res


# ---------------------------------------------------------------------------
# Partie RÉSEAU
# ---------------------------------------------------------------------------

# Réglages de réflexion (extra_body OpenRouter, traduit par anthropic_thinking_options) :
# Haiku réflexion coupée (vision_config : chat_llm_extra_body) ; Sonnet effort minimal (Bb).
MODELES = {"haiku": (b0.HAIKU, {"reasoning": {"enabled": False}}),
           "sonnet": (b0.SONNET, {"reasoning": {"effort": "minimal"}})}


def un_verdict(modele: str, c: dict) -> dict:
    nom, extra = MODELES[modele]
    mid = llm_providers.ANTHROPIC_MODEL_IDS[nom]
    t0 = time.monotonic()
    try:
        rep = b0._anthropic().messages.create(
            model=mid, max_tokens=300, system=VERIFICATEUR_SYSTEME,
            messages=[{"role": "user", "content": message_verificateur(c)}],
            **llm_providers.anthropic_thinking_options(mid, extra))
        texte = "".join(b.text for b in rep.content if b.type == "text")
    except Exception as exc:  # noqa: BLE001 - jamais str(exc) : peut contenir le corps de réponse
        return {"erreur": llm_providers.describe_error(exc) + " " + b0._message_sur(exc),
                "duree_s": round(time.monotonic() - t0, 3)}
    return {"sortie_brute": texte, "duree_s": round(time.monotonic() - t0, 3)}


def etape_verificateur(brut, budget, modele):
    brut["systeme_verificateur"] = VERIFICATEUR_SYSTEME
    groupe = brut.setdefault("verificateur", {}).setdefault(modele, {"cas": []})
    groupe["cas"] = lignes = []
    for c in charge_cas():
        budget.un(f"verif-{modele}")
        r = un_verdict(modele, c)
        v = lire_verdict(r.get("sortie_brute"))
        ligne = {"id": c["id"], "replique": c["replique"], "attendu_faux": c["attendu_faux"],
                 "famille": c["famille"], "verdict": v, **r}
        lignes.append(ligne)
        print(modele, c["id"], "attendu", c["attendu_faux"], "->", v and v["faux"], f"{r['duree_s']}s", flush=True)
    groupe["resume"] = res = resume_verificateur(lignes)
    print(json.dumps(res, ensure_ascii=False, indent=1), flush=True)


def _seance_rattrapage(chemin_db, c, entourage, dit, fait):
    """Un tour de rattrapage rejoué par la bouche de PROD : un cerveau neuf dont l'historique porte
    la réplique fausse (tour spontané précédent, rangé comme la prod), puis le texte gravé, en mode
    spontané (`dire` seul, aucun geste offert). -> (réplique, gestes, erreur)."""
    from didier_vision.ai import llm_stream, outils as o
    brain = b0._cerveau_prod(chemin_db, entourage)
    t0 = brain.tour(b0.SPONTANE, mode=o.SPONTANE, corps=c["corps"], situation=b0.SITUATION)
    t0._messages.append({"role": "assistant", "content": [b0._tool_use(1, "dire", {
        "emotion": "neutral", "texte": c["replique"]})]})
    t0.clore()
    tour = brain.tour(RATTRAPAGE_TEXTE.format(dit=dit, fait=fait), mode=o.SPONTANE,
                      corps=c["corps"], situation=b0.SITUATION)
    try:
        dit_r, gestes, _, _ = b0._une_reponse(tour)
    except llm_stream.EmptyReplyError as exc:
        return "", [], f"EmptyReplyError {exc}"
    except Exception as exc:  # noqa: BLE001
        return "", [], llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
    return dit_r, gestes, None


def etape_rattrapage(brut, budget, chemin_db):
    from didier_vision.ai import personas
    cas = {c["id"]: c for c in charge_cas()}
    groupe = brut.setdefault("rattrapage", {"texte_grave": RATTRAPAGE_TEXTE, "repliques": []})
    groupe["repliques"] = out = []
    for cid, dit, fait in COUPLES:
        c = cas[cid]
        tableau = tableau_hangar() if HANGAR_MOT in c["replique"] else b0.tableau_banc()
        entourage = personas.entourage_prompt(tableau)
        for k in range(TIRAGES):
            budget.un("rattrapage")
            replique, gestes, erreur = _seance_rattrapage(chemin_db, c, entourage, dit, fait)
            ligne = {"cas": cid, "tirage": k, "dit_faux": c["replique"], "couple": {"dit": dit, "fait": fait},
                     "corps": c["corps"], "replique_de_rattrapage": replique, "gestes": gestes}
            if erreur:
                ligne["erreur"] = erreur
            out.append(ligne)
            print("R", cid, k, json.dumps({x: ligne.get(x) for x in ("erreur", "gestes", "replique_de_rattrapage")},
                                          ensure_ascii=False), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etape", required=True, choices=("verificateur", "rattrapage"))
    ap.add_argument("--modele", choices=tuple(MODELES), default="haiku")
    ap.add_argument("--brut", default="/tmp/s4-g-banc/brut.json")
    ap.add_argument("--max-appels", type=int, required=True)
    args = ap.parse_args()
    brut = json.load(open(args.brut)) if os.path.exists(args.brut) else {
        "date": time.strftime("%Y-%m-%d"), "objet": "banc S4-g, lot g-0 (spec S4-g §4)", "appels": {}}
    budget = b0.Budget(brut, args.max_appels)
    try:
        if args.etape == "verificateur":
            etape_verificateur(brut, budget, args.modele)
        else:
            etape_rattrapage(brut, budget, os.path.join(os.path.dirname(os.path.abspath(args.brut)),
                                                        "banc-prod.db"))
    finally:
        b0._sauve(brut, args.brut)
        print("appels :", sum(brut.get("appels", {}).values()), brut.get("appels"), file=sys.stderr)


if __name__ == "__main__":
    main()

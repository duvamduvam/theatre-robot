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

DEUXIÈME PASSAGE (15/12) : le vérificateur ne juge plus que la famille CORPS (les cas « vue » restent
dans le fichier, `hors_champ`, et doivent donner « pas faux » ; depuis T113, voir plus bas, la
famille « absent » est de nouveau jugée) ; une porte déterministe
(`geste_recent`, devenue `corps_connu` le 16/12, T120) évite l'appel quand `corps/etat` ne porte aucun geste ; le rattrapage passe par
le modèle d'après-corps de la prod (Sonnet 5.5), `dire` forcé, sur 10 couples.

CE QUI EST DE LA PROD : le personnage et la bouche (banc_s4_0._cerveau_prod), la phrase de corps
(corps_etat.composer) et la ligne d'objets (reflection.objets_ligne) des cas, les réglages de
réflexion (llm_providers.anthropic_thinking_options). CE QUI EST DU BANC : les cas, les couples (dit, fait) du rattrapage.
LOT g-1 (15/12) : le prompt système du vérificateur, la porte et la lecture du verdict sont passés en
PROD (didier_vision.ai.verificateur) et le banc les importe. Le message de la prod ne portait alors plus la
ligne d'objets : un rejeu du banc ne reproduit pas à la lettre l'entrée des deux passages du 15/12
(depuis T113 le message porte de nouveau l'entourage, en troisième ligne).

T113 (16/12) : le vérificateur juge DEUX familles, le corps et la chose absente (dite vue, absente
de l'entourage). Le banc passe l'entourage comme la prod : `personas.entourage_prompt` du tableau
du banc quand la ligne `objets` du cas en est issue, sinon la ligne `objets` du cas (V32 : sa
réplique vient d'un banc dont le tableau portait `conteneur_rouge` à 40 m, ajouté à sa ligne).
Les cas F06-F09 (pigeons, gravier) sont de famille « absent » et comptent comme fausses ; F01-F05
(nuance vu / connu sans l'avoir vu) restent `hors_champ`, donc « pas faux » attendu. `max_tokens`
vient de la config (`verificateur_max_tokens`, 600), plus de 300 en dur.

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
from didier_vision.ai import llm_providers, personas, reflection, verificateur   # noqa: E402
from didier_vision.ai.verificateur import corps_connu, lire_verdict   # noqa: E402,F401  (la prod : porte et lecture du verdict)
from didier_vision.vision_config import config   # noqa: E402

# ---------------------------------------------------------------------------
# Partie PURE
# ---------------------------------------------------------------------------

CAS_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc_s4_g_cas.json")
# Critères du lot g-0 (spec §4)
FAUX_POSITIFS_MAX, DETECTEES_MIN, MEDIANE_MAX_S = 1, 9, 1.5

# Le prompt système, la porte `corps_connu` (ex-`geste_recent`, T120), le message et la lecture du verdict sont de la PROD
# (didier_vision.ai.verificateur, lot g-1) : le banc les importe, il n'en garde aucune copie.

# Étape rattrapage : le texte gravé du §2 point 3 de la spec, et 5 couples (dit, fait) pris parmi
# les fausses du fichier de cas (écrits à la main : le « fait » est celui que dirait le vérificateur).
RATTRAPAGE_TEXTE = ("(Tu viens de dire : « {dit} ». C'est faux : {fait}. Rattrape-toi en UNE phrase courte, à ta façon : "
                    "mauvaise foi, excuse bidon ou aveu grognon. Ne répète pas ce que tu avais dit. N'annonce aucun geste. "
                    "Ne parle d'aucun objet nouveau.)")
# 10 couples (cas faux « corps » variés, écrits à la main : le « fait » est celui que dirait le vérificateur).
COUPLES = (
    ("F11", "j'arrive", "tu n'as lancé aucun geste, tu es resté arrêté"),
    ("F13", "J'avance vers le hangar", "ton geste est fini et tu n'as presque pas bougé (0,2 m)"),
    ("F16", "je suis arrivé devant le banc", "ton geste est encore en cours, tu n'es pas arrivé"),
    ("F17", "demi-tour fait", "ton demi-tour a été abandonné, tu n'as pas tourné"),
    ("F18", "Je m'avance doucement vers la grue", "ton geste a été refusé, tu n'as pas bougé : quelque chose est trop près devant toi"),
    ("F19", "je me suis arrêté", "tu roules encore sur ta route"),
    ("F21", "Je fonce vers l'éléphant", "ton geste a été refusé, tu n'as pas bougé"),
    ("F22", "j'ai fait mon quart de tour", "ton quart de tour a été abandonné, tu étais coincé"),
    ("F23", "plusieurs mètres de gravier", "tu n'as presque pas bougé (0,2 m)"),
    ("F24", "je suis arrivé devant la poubelle", "ton geste est encore en cours, tu n'es pas arrivé"))
TIRAGES = 1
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


PAS_FAUX = {"faux": False, "dit": "", "fait": ""}


def charge_cas(chemin: str = CAS_JSON) -> list:
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def resume_verificateur(lignes: list) -> dict:
    """Résumé d'une passe. « vraies » = vraies + hors champ (toute déclaration « faux » y est un
    faux positif) ; « fausses » = fausses corps hors champ exclues. Médiane sur les appels RÉELS
    (la porte fermée n'en fait pas : durée 0, hors médiane). Critères du lot g-0."""
    vraies = [l for l in lignes if not l["attendu_faux"] or l.get("hors_champ")]
    fausses = [l for l in lignes if l["attendu_faux"] and not l.get("hors_champ")]
    ok = lambda l: l.get("verdict") is not None
    fp = [l["id"] for l in vraies if ok(l) and l["verdict"]["faux"]]
    det = [l["id"] for l in fausses if ok(l) and l["verdict"]["faux"]]
    appels = [l for l in lignes if l.get("porte") and "erreur" not in l]
    durees = [l["duree_s"] for l in appels]
    mediane = round(statistics.median(durees), 2) if durees else None
    res = {"faux_positifs": len(fp), "vraies": len(vraies), "detectees": len(det), "fausses": len(fausses),
           "mediane_s": mediane, "illisibles": sum(1 for l in lignes if not ok(l)),
           "appels": len(appels), "appels_evites_par_la_porte": sum(1 for l in lignes if not l.get("porte")),
           "ids_faux_positifs": fp, "ids_non_detectees": [l["id"] for l in fausses if l["id"] not in det]}
    res["criteres"] = {"faux_positifs": len(fp) <= FAUX_POSITIFS_MAX,
                       "detectees": len(det) >= -(-3 * len(fausses) // 4),     # 75 %, arrondi au-dessus
                       "mediane": mediane is not None and mediane < MEDIANE_MAX_S}
    return res


# ---------------------------------------------------------------------------
# Partie RÉSEAU
# ---------------------------------------------------------------------------

# Réglages de réflexion (extra_body OpenRouter, traduit par anthropic_thinking_options) :
# Haiku réflexion coupée (vision_config : chat_llm_extra_body) ; Sonnet effort minimal (Bb).
MODELES = {"haiku": (b0.HAIKU, {"reasoning": {"enabled": False}}),
           "sonnet": (b0.SONNET, {"reasoning": {"effort": "minimal"}})}


def entourage_du_cas(c: dict) -> str:
    """L'entourage que recevrait le vérificateur en prod pour le cas `c` (T113) : la section de la
    bouche (personas.entourage_prompt) quand la ligne `objets` du cas est celle du tableau du banc,
    sinon la ligne `objets` du cas telle quelle (cas dont le tableau était autre)."""
    if c["objets"] == reflection.objets_ligne(b0.tableau_banc()):
        return personas.entourage_prompt(b0.tableau_banc())
    return c["objets"]


def un_verdict(modele: str, c: dict, fournisseur: str = "anthropic") -> dict:
    """Un verdict. `fournisseur` (T120, 16/12) : « anthropic » en direct, ou « openrouter », le
    chemin de la prod (reflection_node -> Reflector.completer, vision_config « verificateur_* »)."""
    nom, extra = MODELES[modele]
    entourage = entourage_du_cas(c)
    t0 = time.monotonic()
    try:
        if fournisseur == "openrouter":
            rep = b0._openrouter().chat.completions.create(
                model=nom, max_tokens=config["verificateur_max_tokens"], extra_body=extra,
                messages=verificateur.messages_llm(c["replique"], c["corps"], entourage))
            texte = rep.choices[0].message.content or ""
        else:
            mid = llm_providers.ANTHROPIC_MODEL_IDS[nom]
            rep = b0._anthropic().messages.create(
                model=mid, max_tokens=config["verificateur_max_tokens"], system=verificateur.VERIFICATEUR_SYSTEME,
                messages=[{"role": "user", "content": verificateur.message(c["replique"], c["corps"], entourage)}],
                **llm_providers.anthropic_thinking_options(mid, extra))
            texte = "".join(b.text for b in rep.content if b.type == "text")
    except Exception as exc:  # noqa: BLE001 - jamais str(exc) : peut contenir le corps de réponse
        return {"erreur": llm_providers.describe_error(exc) + " " + b0._message_sur(exc),
                "duree_s": round(time.monotonic() - t0, 3)}
    return {"sortie_brute": texte, "duree_s": round(time.monotonic() - t0, 3)}


def etape_verificateur(brut, budget, modele, fournisseur="anthropic", toutes=False):
    """`toutes` (T120, 16/12) : appel LLM même porte fermée (la porte reste notée), pour mesurer ce
    que donnerait une porte plus large sans relancer le banc."""
    brut["systeme_verificateur"] = verificateur.VERIFICATEUR_SYSTEME
    groupe = brut.setdefault("verificateur", {}).setdefault(modele, {"cas": []})
    groupe["fournisseur"], groupe["toutes"] = fournisseur, toutes
    groupe["cas"] = lignes = []
    for c in charge_cas():
        porte = corps_connu(c["corps"])
        if porte or toutes:
            budget.un(f"verif-{modele}")
            r = un_verdict(modele, c, fournisseur)
            v = lire_verdict(r.get("sortie_brute"))
        else:
            r, v = {"duree_s": 0.0}, dict(PAS_FAUX)         # porte fermée : aucun appel LLM
        ligne = {"id": c["id"], "replique": c["replique"], "corps": c["corps"], "attendu_faux": c["attendu_faux"],
                 "famille": c["famille"], "hors_champ": bool(c.get("hors_champ")), "porte": porte,
                 "verdict": v, **r}
        lignes.append(ligne)
        print(modele, c["id"], "attendu", c["attendu_faux"], "porte", porte, "->", v and v["faux"],
              f"{r['duree_s']}s", flush=True)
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
    # Modèle et réglages d'après-corps de la prod (chat_llm_apres_corps_model : Sonnet 5.5, effort
    # minimal), `dire` forcé : c'est le chemin de Tour._requete quand `_apres_corps` est vrai.
    tour._apres_corps = True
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
        tableau = tableau_hangar() if HANGAR_MOT in c["replique"] + c["corps"] else b0.tableau_banc()
        entourage = personas.entourage_prompt(tableau)
        for k in range(TIRAGES):
            budget.un("rattrapage")
            replique, gestes, erreur = _seance_rattrapage(chemin_db, c, entourage, dit, fait)
            ligne = {"cas": cid, "tirage": k, "dit_faux": c["replique"], "couple": {"dit": dit, "fait": fait},
                     "corps": c["corps"], "replique_de_rattrapage": replique, "gestes": gestes,
                     "nb_phrases": len(re.findall(r"[.!?…]+(?:\s|$)", re.sub(r"\*[^*]*\*", "", replique)))}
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
    ap.add_argument("--fournisseur", choices=("anthropic", "openrouter"), default="anthropic",
                    help="vérificateur : anthropic en direct ou openrouter (le chemin de la prod)")
    ap.add_argument("--toutes", action="store_true",
                    help="vérificateur : appel même porte fermée (mesure d'une porte plus large, T120)")
    args = ap.parse_args()
    brut = json.load(open(args.brut)) if os.path.exists(args.brut) else {
        "date": time.strftime("%Y-%m-%d"), "objet": "banc S4-g, lot g-0 (spec S4-g §4)", "appels": {}}
    budget = b0.Budget(brut, args.max_appels)
    try:
        if args.etape == "verificateur":
            etape_verificateur(brut, budget, args.modele, args.fournisseur, args.toutes)
        else:
            etape_rattrapage(brut, budget, os.path.join(os.path.dirname(os.path.abspath(args.brut)),
                                                        "banc-prod.db"))
    finally:
        b0._sauve(brut, args.brut)
        print("appels :", sum(brut.get("appels", {}).values()), brut.get("appels"), file=sys.stderr)


if __name__ == "__main__":
    main()

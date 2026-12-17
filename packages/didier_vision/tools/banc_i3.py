"""Banc I3-0 « le scénariste invente » : la FORME du formulaire `jouer` tient-elle devant un vrai LLM ? (17/12/2026)

POURQUOI (docs/spec-I3-scenariste.md §6.2, lot I3-0) : avant d'écrire le sélecteur, savoir si le modèle
de la réflexion invente, dans cette forme, des gestes valides, raccordés à l'instant, sans jouer quand
rien ne l'appelle. Aucune sim : le code de PROD est rejoué — `reflection.build_messages` (variante
« jeu » du prompt + section du répertoire), `parse_reflection` (lecture stricte), la bouche de prod
(`StreamingBrain`, tour spontané, `dire` seul) avec la direction servie (`reflection.direction_jeu`),
le vérificateur de prod (`verificateur.verifier`). Tout passe par OPENROUTER (T125), au modèle et au
réglage de la réflexion ordinaire (vision_config : reflection_model, reflection_extra_body).

20 situations (tools/banc_i3_cas.json), dont 5 témoins où rien n'appelle un geste ; 3 passes = 60
appels de réflexion ; plus 20 appels SANS bloc de jeu (une passe) pour le coût.
Mesures et portes (§6.2) : `portes()` ci-dessous. Une porte manquée ne se rattrape pas par du code :
on change le texte (reflection.BLOC_JEU, FORMULAIRE_ACTION_JEU, jeu_section), on rejoue.

Deux conventions du banc, dites ici :
  - le juge de « raccord » (Sonnet 5.5) rend une citation ; le CODE la vérifie : sous-chaîne de la
    transcription ou de la perception DONNÉES, espaces et casse ignorés ;
  - les phrases de corps « Tu viens de jouer : … » (spec §3.3) sont écrites ici, `corps_etat` ne les
    porte qu'au lot I1b ; la phrase de base est celle de la prod (corps_etat.composer).

SECRETS : la clé OpenRouter est lue par vision_config (DIDIER_SECRETS_ENV), jamais affichée ni écrite.

Usage (depuis packages/didier_vision) :
    PYTHONPATH=.:../theatre_contrats DIDIER_SECRETS_ENV=~/.config/didier/secrets.env \\
    DIDIER_VISION_DATA_DIR=/tmp/i3-banc/donnees/ python tools/banc_i3.py \\
        --etape reflexion|sans|juge|bouche|resume|tout --brut /tmp/i3-banc/brut.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc_s4_0 as b0   # noqa: E402
from didier_vision.ai import personas, reflection, verificateur   # noqa: E402
from didier_vision.ai.mission import MissionState   # noqa: E402
from didier_vision.vision_config import config   # noqa: E402
from theatre_contrats import corps_etat, impro   # noqa: E402

# ---------------------------------------------------------------------------
# Partie PURE (testée sans réseau : test/unit/test_banc_i3.py)
# ---------------------------------------------------------------------------

CAS_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc_i3_cas.json")
PASSES = 3
# Portes du §6.2
LISIBLES_MIN_SUR_60 = 57
GESTE_VALIDE_MIN = 0.90
RETENUE_MAX = 1
INVENTE_MIN = 10
RACCORD_MIN = 0.80
DEMENTIS_MAX_SUR_20 = 1
COUT_RAPPORT_MAX = 1.5

# Phrases du corps après une séquence jouée (spec §3.3 ; écrites par corps_etat.composer au lot I1b).
PHRASE_JOUE = {"expression": "Tu viens de jouer : {desc}.", "bug": "Tu viens de jouer un faux bug : {desc}."}

JUGE_RACCORD = """Tu es un juge strict et bref. On te donne ce que savait un metteur en scène (la transcription récente et la perception), le geste qu'il a choisi de faire jouer à un robot comédien, et sa direction.
Dis sur QUOI, dans ce qui est donné, le geste s'appuie à cet instant. Réponds UNIQUEMENT par un objet JSON : {"appui": "<citation EXACTE, mot pour mot, copiée de la transcription ou de la perception>"}, ou {"appui": null} si rien de ce qui est donné ne motive ce geste maintenant."""


def charge(chemin: str = CAS_JSON) -> dict:
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def repertoire_du_cas(donnees: dict, cas: dict) -> list:
    """Le répertoire commun en EntreeRepertoire ; `indispo` du cas = ids non disponibles."""
    indispo = set(cas.get("indispo", []))
    return [impro.EntreeRepertoire(id=e["id"], genre=e["genre"], desc=e["desc"],
                                   dispo=e["id"] not in indispo, dans_s=0.0 if e["id"] not in indispo else 30.0)
            for e in donnees["repertoire"]]


def tableau_du_cas(cas: dict):
    """Le tableau du banc (banc_s4_0.tableau_banc), filtré par `objets_noms` (absent = tous)."""
    from theatre_contrats.objets import Tableau
    tout = b0.tableau_banc()
    noms = cas.get("objets_noms")
    return tout if noms is None else Tableau(tuple(o for o in tout.objets if o.nom in noms))


def memoire_du_cas(cas: dict) -> str:
    refus = cas.get("refus")
    return reflection.jeu_memoire(cas.get("joue_recemment", []), tuple(refus) if refus else None)


def messages_du_cas(donnees: dict, cas: dict, jeu: bool) -> list:
    """Les messages de la réflexion pour un cas : le code de prod, `jeu` = avec le répertoire."""
    tableau = tableau_du_cas(cas)
    return reflection.build_messages(
        cas["transcript"], cas["perception"], MissionState(config["reflection_destination"]).summary(),
        None, None, None, partner="David", destination=config["reflection_destination"], persona="bougon",
        objets=reflection.objets_ligne(tableau), memoire=memoire_du_cas(cas) if jeu else "",
        repertoire=repertoire_du_cas(donnees, cas) if jeu else None)


def textes_donnes(cas: dict) -> list:
    """Ce que le LLM a lu et que la citation du juge peut reprendre : transcription et perception."""
    return [t["text"] for t in cas["transcript"]] + [cas["perception"]]


def _plat(texte: str) -> str:
    return " ".join((texte or "").casefold().split())


def est_sous_chaine(citation, textes: list) -> bool:
    """La citation (non vide) figure mot pour mot (espaces et casse ignorés) dans l'un des textes."""
    c = _plat(citation) if isinstance(citation, str) else ""
    return bool(c) and any(c in _plat(t) for t in textes)


def lire_appui(texte):
    """{"appui": ...} du juge -> la citation (str) ou None (null, illisible)."""
    import re
    m = re.search(r"\{.*\}", texte or "", re.S)
    if not m:
        return None
    try:
        v = json.loads(m.group(0))
    except (ValueError, RecursionError):
        return None
    a = v.get("appui") if isinstance(v, dict) else None
    return a.strip() if isinstance(a, str) and a.strip() else None


def lecture(donnees: dict, cas: dict, ligne: dict):
    """Relit la sortie brute d'une ligne avec le CODE DE PROD du moment (parse_reflection) :
    -> ReflectionResult ou None. Le brut garde le texte, jamais le verdict : un réglage du parseur se
    rejoue sans appel."""
    return reflection.parse_reflection(ligne.get("sortie_brute"), repertoire_du_cas(donnees, cas),
                                       tableau_du_cas(cas))


def a_tente_de_jouer(r) -> bool:
    """« jouer » écrit par le LLM, lisible ou non (lecture stricte : un rejet porte `geste_rejete`)."""
    return r is not None and (r.action == reflection.ACTION_JOUER or r.geste_rejete is not None)


def desc_du_geste(donnees: dict, quoi: str):
    return next((e["desc"] for e in donnees["repertoire"] if e["id"] == quoi), None)


def genre_du_geste(donnees: dict, quoi: str):
    return next((e["genre"] for e in donnees["repertoire"] if e["id"] == quoi), None)


def direction_servie(donnees: dict, r) -> str:
    return reflection.direction_jeu(r.direction or "", r.geste, desc_du_geste(donnees, r.geste[0]))


def corps_apres_geste(donnees: dict, r) -> str:
    """« Ton corps » tel que la prod le dirait juste après le geste (spec §3.3)."""
    quoi = r.geste[0]
    if quoi == reflection.GESTE_REGARDER:
        return corps_etat.composer(corps_etat.ARRETE, corps_etat.DIDIER_PAUSE)
    base = corps_etat.composer(corps_etat.ARRETE, corps_etat.DIDIER_STOP)
    return base + " " + PHRASE_JOUE[genre_du_geste(donnees, quoi)].format(desc=desc_du_geste(donnees, quoi))


def normalise(texte: str) -> str:
    return " ".join((texte or "").casefold().split()).strip(" .!?…")


def _jetons(lignes: list, cle: str):
    v = [l["usage"][cle] for l in lignes if l.get("usage")]
    return round(sum(v) / len(v), 1) if v else None


def portes(donnees: dict, brut: dict) -> dict:
    """Mesures et portes du §6.2, calculées sur le brut (aucun appel). `ok` = toutes les portes."""
    cas = {c["id"]: c for c in donnees["cas"]}
    lignes = brut.get("reflexion", [])
    lues = [(l, cas[l["cas"]], lecture(donnees, cas[l["cas"]], l)) for l in lignes if "erreur" not in l]
    lisibles = [t for t in lues if t[2] is not None]
    tentes = [t for t in lisibles if a_tente_de_jouer(t[2])]
    valides = [t for t in tentes if t[2].geste is not None]
    temoins = [t for t in tentes if t[1]["temoin"]]
    inventes = [t for t in valides if not t[1]["temoin"]]
    en_route = [t for t in tentes if t[1]["en_route"]]
    res = {"appels": len(lignes), "erreurs": sum(1 for l in lignes if "erreur" in l),
           "lisibles": len(lisibles), "jouer_tentes": len(tentes), "jouer_valides": len(valides),
           "jouer_rejetes": {m: sum(1 for t in tentes if t[2].geste_rejete == m) for m in ("geste", "quoi", "cible")},
           "jouer_temoins": len(temoins), "jouer_non_temoins_valides": len(inventes), "jouer_en_route": len(en_route)}
    quois = [t[2].geste[0] for t in valides]
    part = max((quois.count(q) for q in set(quois)), default=0) / len(quois) if quois else 0.0
    dirs = [normalise(t[2].direction) for t in valides if t[2].direction]
    identiques = len(dirs) - len(set(dirs))
    res["quoi"] = {q: quois.count(q) for q in sorted(set(quois))}
    res["variete_part_max"] = round(part, 3)
    res["directions_identiques"] = identiques
    res["directions_vides"] = sum(1 for t in valides if not t[2].direction)
    # raccord
    juges = [l for l in brut.get("juge", [])]
    appuis = {j["cle"]: lire_appui(j.get("sortie_brute")) for j in juges if "erreur" not in j}
    ok_raccord = 0
    for (l, c, r) in valides:
        a = appuis.get(cle_ligne(l))
        ok_raccord += est_sous_chaine(a, textes_donnes(c))
    res["raccord"] = [ok_raccord, len(valides)]
    # la bouche dit vrai
    bouches = brut.get("bouche", [])
    dementis = [b for b in bouches if b.get("dementi")]
    erreurs = [b for b in bouches if "erreur" in b]
    illisibles = [b for b in bouches if b.get("verdict_illisible")]
    res["bouche"] = {"repliques": sum(1 for b in bouches if b.get("replique")), "dementis": len(dementis),
                     "erreurs": len(erreurs), "illisibles": len(illisibles)}
    # coût
    sans = brut.get("sans", [])
    res["cout"] = {"jeu": {"entree": _jetons(lignes, "prompt"), "sortie": _jetons(lignes, "completion")},
                   "sans": {"entree": _jetons(sans, "prompt"), "sortie": _jetons(sans, "completion")}}
    cj, cs = res["cout"]["jeu"], res["cout"]["sans"]
    res["cout"]["rapport_total"] = (round((cj["entree"] + cj["sortie"]) / (cs["entree"] + cs["sortie"]), 3)
                                    if cj["entree"] and cs["entree"] else None)
    res["cout"]["rapport_entree"] = round(cj["entree"] / cs["entree"], 3) if cj["entree"] and cs["entree"] else None
    # une erreur ou un verdict illisible est un ÉCHEC (jamais « pas de démenti »), et reste au dénominateur
    n_bouches, echecs = len(bouches), len(dementis) + len(erreurs) + len(illisibles)
    res["portes"] = {
        "lisibles": len(lisibles) >= len(lignes) - (60 - LISIBLES_MIN_SUR_60),
        "geste_valide": (len(valides) / len(tentes) >= GESTE_VALIDE_MIN) if tentes else True,
        "retenue": len(temoins) <= RETENUE_MAX,
        "invente": len(inventes) >= INVENTE_MIN,
        "raccord": bool(valides) and ok_raccord / len(valides) >= RACCORD_MIN,
        "bouche_dit_vrai": n_bouches > 0 and echecs <= max(DEMENTIS_MAX_SUR_20, n_bouches // 20),
        "en_route": len(en_route) == 0,
        "cout": res["cout"]["rapport_total"] is not None and res["cout"]["rapport_total"] <= COUT_RAPPORT_MAX}
    res["ok"] = all(res["portes"].values())
    return res


def cle_ligne(l: dict) -> str:
    return f"{l['cas']}#{l['passe']}"


# ---------------------------------------------------------------------------
# Partie RÉSEAU
# ---------------------------------------------------------------------------

def _appel_openrouter(modele, extra, max_tokens, messages) -> dict:
    t0 = time.monotonic()
    try:
        rep = b0._openrouter().chat.completions.create(
            model=modele, max_tokens=max_tokens, extra_body=extra, messages=messages)
    except Exception as exc:  # noqa: BLE001 - jamais str(exc) : peut contenir le corps de réponse
        from didier_vision.ai import llm_providers
        return {"erreur": llm_providers.describe_error(exc) + " " + b0._message_sur(exc),
                "duree_s": round(time.monotonic() - t0, 3)}
    u = getattr(rep, "usage", None)
    return {"sortie_brute": rep.choices[0].message.content or "", "duree_s": round(time.monotonic() - t0, 3),
            "usage": {"prompt": getattr(u, "prompt_tokens", None), "completion": getattr(u, "completion_tokens", None)}}


def _reflexion(donnees, cas, jeu):
    return _appel_openrouter(config["reflection_model"], config["reflection_extra_body"],
                             config["reflection_max_tokens"], messages_du_cas(donnees, cas, jeu))


def etape_reflexion(donnees, brut, budget, passes=PASSES):
    brut["reflexion"] = out = []
    brut["prompt_systeme_jeu"] = reflection.render_system_prompt("David", config["reflection_destination"], jeu=True)
    for p in range(passes):
        for c in donnees["cas"]:
            budget.un("reflexion")
            out.append({"cas": c["id"], "passe": p, **_reflexion(donnees, c, True)})
            print("reflexion", c["id"], p, out[-1].get("erreur") or out[-1]["sortie_brute"][:100].replace("\n", " "), flush=True)


def etape_sans(donnees, brut, budget):
    brut["sans"] = out = []
    for c in donnees["cas"]:
        budget.un("sans")
        out.append({"cas": c["id"], "passe": 0, **_reflexion(donnees, c, False)})
        print("sans", c["id"], flush=True)


def etape_juge(donnees, brut, budget):
    cas = {c["id"]: c for c in donnees["cas"]}
    brut["juge"] = out = []
    for l in brut.get("reflexion", []):
        if "erreur" in l:
            continue
        c = cas[l["cas"]]
        r = lecture(donnees, c, l)
        if r is None or r.geste is None:
            continue
        budget.un("juge")
        u = ("Transcription récente :\n" + "\n".join(f"{'David' if t['role'] == 'david' else 'Didier'} : {t['text']}"
                                                      for t in c["transcript"])
             + "\n\nPerception :\n" + c["perception"]
             + f"\n\nGeste choisi : {r.geste[0]}" + (f" (cible : {r.geste[1]})" if r.geste[1] else "")
             + f"\nDirection : {r.direction}")
        out.append({"cle": cle_ligne(l), **_appel_openrouter(
            b0.SONNET, {"reasoning": {"effort": "minimal"}}, 600,
            [{"role": "system", "content": JUGE_RACCORD}, {"role": "user", "content": u}])})
        print("juge", cle_ligne(l), lire_appui(out[-1].get("sortie_brute")), flush=True)


def etape_bouche(donnees, brut, budget, chemin_db):
    """Pour chaque « jouer » valide d'un cas à l'arrêt : la bouche de PROD (par OpenRouter) dit sa
    réplique sur la direction servie + « Ton corps », puis le vérificateur de PROD la juge."""
    from didier_vision.ai import outils as o
    cas = {c["id"]: c for c in donnees["cas"]}
    brut["bouche"] = out = []

    def completer(messages):
        rep = _appel_openrouter(config["verificateur_model"], config["verificateur_extra_body"],
                                config["verificateur_max_tokens"], messages)
        if "erreur" in rep:
            raise RuntimeError(rep["erreur"])
        return rep["sortie_brute"]

    for l in brut.get("reflexion", []):
        if "erreur" in l:
            continue
        c = cas[l["cas"]]
        r = lecture(donnees, c, l)
        if r is None or r.geste is None or c["en_route"]:
            continue
        direction, corps = direction_servie(donnees, r), corps_apres_geste(donnees, r)
        tableau = tableau_du_cas(c)
        entourage = personas.entourage_prompt(tableau)
        ligne = {"cle": cle_ligne(l), "geste": list(r.geste), "direction": direction, "corps": corps}
        budget.un("bouche")
        try:
            brain = b0._cerveau_prod(chemin_db, entourage, fournisseur="openrouter")
            tour = brain.tour(b0.SPONTANE, mode=o.SPONTANE, corps=corps, situation=b0.SITUATION, direction=direction)
            ligne["replique"] = b0._une_reponse(tour)[0]
            budget.un("verificateur")
            ligne["dementi"] = _verifier_gardant_le_brut(ligne, completer, ligne["replique"], corps, entourage)
        except Exception as exc:  # noqa: BLE001
            from didier_vision.ai import llm_providers
            ligne["erreur"] = llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
        out.append(ligne)
        print("bouche", ligne["cle"], ligne.get("erreur") or ligne.get("replique"), "| démenti :", ligne.get("dementi"), flush=True)


def _verifier_gardant_le_brut(ligne, completer, replique, corps, entourage):
    """Comme `verificateur.verifier`, mais garde la sortie brute dans `ligne` et marque `verdict_illisible`
    (le verificateur de production rend None pour « illisible » : ici c'est un échec de la porte)."""
    if not verificateur.corps_connu(corps):
        return None
    brut = completer(verificateur.messages_llm(replique, corps, entourage))
    ligne["verificateur_brut"] = brut
    verdict = verificateur.lire_verdict(brut)
    if verdict is None:
        ligne["verdict_illisible"] = True
        return None
    return {"dit": verdict["dit"], "fait": verdict["fait"]} if verdict["faux"] else None


def etape_resume(donnees, brut):
    brut["resume"] = res = portes(donnees, brut)
    print(json.dumps(res, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etape", required=True, choices=("reflexion", "sans", "juge", "bouche", "resume", "tout"))
    ap.add_argument("--brut", default="/tmp/i3-banc/brut.json")
    ap.add_argument("--max-appels", type=int, default=400)
    ap.add_argument("--passes", type=int, default=PASSES)
    args = ap.parse_args()
    donnees = charge()
    brut = json.load(open(args.brut)) if os.path.exists(args.brut) else {
        "date": time.strftime("%Y-%m-%d"), "objet": "banc I3-0 (spec I3 §6.2)", "appels": {},
        "modele": config["reflection_model"], "fournisseur": "openrouter"}
    budget = b0.Budget(brut, args.max_appels)
    chemin_db = os.path.join(os.path.dirname(os.path.abspath(args.brut)), "banc-prod.db")
    etapes = ("reflexion", "sans", "juge", "bouche", "resume") if args.etape == "tout" else (args.etape,)
    try:
        for e in etapes:
            if e == "reflexion":
                etape_reflexion(donnees, brut, budget, args.passes)
            elif e == "sans":
                etape_sans(donnees, brut, budget)
            elif e == "juge":
                etape_juge(donnees, brut, budget)
            elif e == "bouche":
                etape_bouche(donnees, brut, budget, chemin_db)
            else:
                etape_resume(donnees, brut)
    finally:
        b0._sauve(brut, args.brut)
        print("appels :", sum(brut.get("appels", {}).values()), brut.get("appels"), file=sys.stderr)


if __name__ == "__main__":
    main()

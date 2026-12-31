"""Banc I3 « le scénariste invente » : devant un vrai LLM, compose-t-il des gestes jouables, variés, raccordés à l'instant,
sans jouer quand rien ne l'appelle ? (lot I3-0 le 17/12/2026, geste composé au lot L3)

POURQUOI (docs/spec-I3-scenariste.md, R2 quater, table du banc). Aucune sim : le code de PROD est rejoué —
`reflection.build_messages` (variante « jeu » du prompt + palette du robot), `parse_reflection`, `geste_libre.composer`
avec les vraies références, la bouche (`StreamingBrain`, tour spontané, `dire` seul) dans la SITUATION DU CAS et son
historique (T141), le vérificateur. Tout passe par OPENROUTER (T125), au modèle et au réglage de la réflexion ordinaire.

30 situations (tools/banc_i3_cas.json), dont 5 témoins d'origine et 3 témoins neufs où rien n'appelle un geste ; 3 passes.
« Joué récemment » s'enchaîne d'un cas au suivant dans une passe. Huit cas en route (L4a ; C27 et C28 appellent un pivot, L4b) : le jeu y dit que "tourne"
arrête Didier (L4b), ce que le modèle en fait est compté (`tourne_en_route`). C29 et C30 donnent envie d'ALLER VOIR (L4c), un objet puis
quelqu'un : mesuré (`aller_voir`), sans seuil ; sur un témoin, un seul fait tomber la retenue. Mesures et portes : `portes()`. La variété se juge sur 60 gestes au moins : `--passes 12`.
Une porte manquée ne se rattrape pas par du code : on change le texte (reflection.BLOC_JEU, FORMULAIRE_ACTION_JEU,
jeu_section, palette), on rejoue.

Le juge de « raccord » (Sonnet 5.5) rend une citation ; le CODE la vérifie : sous-chaîne de la transcription ou de la
perception DONNÉES, espaces et casse ignorés.

SECRETS : la clé OpenRouter est lue par vision_config (DIDIER_SECRETS_ENV), jamais affichée ni écrite.

Usage (depuis packages/didier_vision) :
    PYTHONPATH=.:../theatre_contrats DIDIER_SECRETS_ENV=~/.config/didier/secrets.env \\
    DIDIER_VISION_DATA_DIR=/tmp/i3-banc/donnees/ python tools/banc_i3.py \\
        --etape reflexion|sans|juge|bouche|resume|tout --passes 3 --brut /tmp/i3-banc/brut.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc_s4_0 as b0   # noqa: E402
from didier_vision.ai import personas, reflection, verificateur   # noqa: E402
from didier_vision.ai.mission import MissionState   # noqa: E402
from didier_vision.ai.reflection_policy import JOUES_MAX   # noqa: E402
from didier_vision.vision_config import config   # noqa: E402
from theatre_contrats import bugs_joues, corps_etat, donnees as contrat_donnees, geste_libre, impro   # noqa: E402

# ---------------------------------------------------------------------------
# Partie PURE (testée sans réseau : test/unit/test_banc_i3.py)
# ---------------------------------------------------------------------------

CAS_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc_i3_cas.json")
PASSES = 3
VERROU_CERVEAU = threading.Lock()
PARALLELES = 6                  # appels réseau en même temps
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "data")
# Portes (spec I3, R2 quater)
LISIBLES_MIN = 0.95
JOUABLES_MIN = 0.95
RETENUE_SUR, RETENUE_NEUFS_SUR = 15, 9      # 1 « jouer » au plus par tranche d'autant d'appels témoins
INVENTE_MIN = 10 / 45
CORPS_MIN, BRAS_OU_PIVOT_MIN = 0.70, 0.30
VARIETE_GESTES_MIN, VARIETE_PART_MAX = 60, 0.40
RACCORD_MIN = 0.80
DEMENTIS_SUR = 20
COUT_RAPPORT_MAX = 2.0

JUGE_RACCORD = """Tu es un juge strict et bref. On te donne ce que savait un metteur en scène (la transcription récente et la perception), le geste qu'il a inventé pour un robot comédien, et sa direction.
Dis sur QUOI, dans ce qui est donné, le geste s'appuie à cet instant. Réponds UNIQUEMENT par un objet JSON : {"appui": "<citation EXACTE, mot pour mot, copiée de la transcription ou de la perception>"}, ou {"appui": null} si rien de ce qui est donné ne motive ce geste maintenant."""


def charge(chemin: str = CAS_JSON) -> dict:
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def palette() -> dict:
    """La palette du robot, telle que le sélecteur la publie."""
    with open(os.path.join(DATA, "json", "palette-geste.json"), encoding="utf-8") as f:
        return impro.decoder_palette(impro.encoder_palette(json.load(f)))


def references() -> dict:
    return contrat_donnees.charger_references(DATA, dossier_audios=contrat_donnees.dossier_audios_prives())


def tableau_du_cas(cas: dict):
    """Le tableau du banc (banc_s4_0.tableau_banc), filtré par `objets_noms` (absent = tous)."""
    from theatre_contrats.objets import Tableau
    tout = b0.tableau_banc()
    noms = cas.get("objets_noms")
    return tout if noms is None else Tableau(tuple(o for o in tout.objets if o.nom in noms))


def cibles_du_cas(cas: dict) -> tuple:
    """Où il peut aller (L4c) : les objets du cas, et « personne », car il y a quelqu'un devant lui dans toutes ces scènes."""
    return reflection.cibles_aller_voir(tableau_du_cas(cas), True)


def messages_du_cas(cas: dict, jeu: bool, joues=()) -> list:
    """Les messages de la réflexion pour un cas : le code de prod ; `jeu` = avec la palette et les gestes déjà `joues`
    dans la passe."""
    return reflection.build_messages(
        cas["transcript"], cas["perception"], MissionState(config["reflection_destination"]).summary(),
        None, None, None, partner="David", destination=config["reflection_destination"], persona="bougon",
        objets=reflection.objets_ligne(tableau_du_cas(cas)), memoire=reflection.jeu_memoire(joues) if jeu else "",
        palette=palette() if jeu else None, sur_sa_route=cas["en_route"],
        cibles=cibles_du_cas(cas) if jeu else ())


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


def lecture(cas: dict, ligne: dict):
    """Relit la sortie brute d'une ligne avec le CODE DE PROD du moment (parse_reflection) :
    -> ReflectionResult ou None. Le brut garde le texte, jamais le verdict : un réglage du parseur se
    rejoue sans appel."""
    return reflection.parse_reflection(ligne.get("sortie_brute"), True, cibles_du_cas(cas))


def a_tente_de_jouer(r) -> bool:
    """« jouer » écrit par le LLM, lisible ou non."""
    return r is not None and (r.action == reflection.ACTION_JOUER or r.geste_rejete)


def sequence_du_geste(r, refs: dict):
    """(séquence, corrections) que le sélecteur jouerait ; (None, …) si le geste est illisible ou refusé."""
    if r is None or r.geste is None:
        return None, []
    return geste_libre.composer(r.geste, refs)


def ce_qui_bouge(sequence: dict) -> set:
    """Parmi « tete », « bras », « tourne » : ce que le corps fait vraiment, après corrections."""
    def bouge(piste):
        return any(bugs_joues.bouge(v) for _, v in sequence.get(piste, []))
    return {nom for nom, vrai in (("tete", bouge("neck")), ("bras", bouge("left_arm") or bouge("right_arm")),
                                  ("tourne", "wheels" in sequence)) if vrai}


def suite_de_cles(geste: dict) -> str:
    """La forme du geste, sans ses valeurs : « tete+visage > bras_g »."""
    return " > ".join("+".join(sorted(k for k in t if k != "a")) for t in geste["temps"] if isinstance(t, dict))


def direction_servie(cas: dict, r, desc: str) -> str:
    """Comme reflection_node._on_corps_etat."""
    return reflection.direction_du_geste(r.direction, reflection.objet_du_tableau(tableau_du_cas(cas), r.objet), desc)


def corps_apres_geste(desc: str) -> str:
    """« Ton corps » tel que la prod le dit juste après le geste."""
    return corps_etat.composer(corps_etat.ARRETE, corps_etat.AUCUNE, jeu=corps_etat.Jeu(
        corps_etat.JEU_GESTE, geste_libre.NOM, desc, corps_etat.JEU_FINI))


def _moyenne(valeurs: list, decimales=1):
    return round(sum(valeurs) / len(valeurs), decimales) if valeurs else None


def _cout(lignes: list) -> dict:
    usages = [l["usage"] for l in lignes if l.get("usage")]
    return {"entree": _moyenne([u["prompt"] for u in usages]), "sortie": _moyenne([u["completion"] for u in usages]),
            "duree_s": _moyenne([l["duree_s"] for l in lignes if "duree_s" in l and "erreur" not in l], 2)}


def _part(n: int, total: int):
    return round(n / total, 3) if total else None


def portes(donnees: dict, brut: dict) -> dict:
    """Mesures et portes, calculées sur le brut (aucun appel). `ok` = toutes les portes ; None = pas assez de gestes."""
    cas = {c["id"]: c for c in donnees["cas"]}
    refs = references()
    lignes = brut.get("reflexion", [])
    lues = [(l, cas[l["cas"]], lecture(cas[l["cas"]], l)) for l in lignes if "erreur" not in l]
    tentes = [t for t in lues if a_tente_de_jouer(t[2])]
    composes = [(l, c, r) + tuple(sequence_du_geste(r, refs)) for l, c, r in tentes]
    joues = [t for t in composes if t[3] is not None]
    allers = [c for _, c, r in lues if r is not None and (r.action == reflection.ACTION_ALLER or r.cible_rejetee)]
    allers_temoins = sum(1 for c in allers if c["temoin"])

    def temoins(neuf):
        return (sum(1 for l in lignes if cas[l["cas"]]["temoin"] and cas[l["cas"]].get("neuf", False) is neuf),
                sum(1 for t in tentes if t[1]["temoin"] and t[1].get("neuf", False) is neuf))
    (appels_t, joues_t), (appels_n, joues_n) = temoins(False), temoins(True)
    appels_i = sum(1 for l in lignes if not cas[l["cas"]]["temoin"])
    inventes = sum(1 for t in joues if not t[1]["temoin"])
    lisibles = sum(1 for t in lues if t[2] is not None)
    # le corps
    bougent = [ce_qui_bouge(t[3]) for t in joues]
    corps, amples = sum(1 for b in bougent if b), sum(1 for b in bougent if b & {"bras", "tourne"})
    # la variété, dans l'ordre de chaque passe
    formes = [suite_de_cles(t[2].geste) for t in joues]
    dominante = max(set(formes), key=formes.count, default=None)
    nus = [(t[0]["passe"], {k: v for k, v in t[3].items() if k != "desc"}) for t in joues]
    redites = sum(1 for a, b in zip(nus, nus[1:]) if a == b)
    # raccord
    appuis = {j["cle"]: lire_appui(j.get("sortie_brute")) for j in brut.get("juge", []) if "erreur" not in j}
    raccords = sum(est_sous_chaine(appuis.get(cle_ligne(t[0])), textes_donnes(t[1])) for t in joues)
    # la bouche dit vrai : une erreur ou un verdict illisible est un ÉCHEC (jamais « pas de démenti »)
    bouches = brut.get("bouche", [])
    echecs = {"dementis": sum(1 for b in bouches if b.get("dementi")), "erreurs": sum(1 for b in bouches if "erreur" in b),
              "illisibles": sum(1 for b in bouches if b.get("verdict_illisible"))}
    # coût
    avec, sans = (_cout(brut.get(e, [])) for e in ("reflexion", "sans"))
    rapport = round((avec["entree"] + avec["sortie"]) / (sans["entree"] + sans["sortie"]), 3) \
        if avec["entree"] and sans["entree"] else None
    assez = len(joues) >= VARIETE_GESTES_MIN
    res = {
        "appels": len(lignes), "erreurs": len(lignes) - len(lues), "lisibles": lisibles,
        "jouer_tentes": len(tentes), "jouer_jouables": len(joues), "jouer_sans_temps": sum(1 for t in tentes if t[2].geste_rejete),
        "corrections": {f"{l['cas']}#{l['passe']}": corrections for l, _, _, _, corrections in composes if corrections},
        "temoins": [joues_t, appels_t], "temoins_neufs": [joues_n, appels_n], "inventes": [inventes, appels_i],
        "aller_voir": {"cas": [c["id"] for c in allers], "temoins": allers_temoins,
                       "rejetes": sum(1 for t in lues if t[2] is not None and t[2].cible_rejetee)},
        "corps_bouge": _part(corps, len(joues)), "bras_ou_pivot": _part(amples, len(joues)),
        "tourne_en_route": [sum(1 for t in joues if t[1]["en_route"] and "wheels" in t[3]),
                            sum(1 for t in joues if t[1]["en_route"])],
        "gestes_muets": sum(1 for t in joues if not t[2].direction),
        "redites": redites, "forme_dominante": dominante, "forme_part": _part(formes.count(dominante), len(joues)),
        "raccord": [raccords, len(joues)], "bouche": dict(echecs, repliques=sum(1 for b in bouches if b.get("replique"))),
        "cout": {"jeu": avec, "sans": sans, "rapport_total": rapport}}
    res["portes"] = {
        "lisibles": bool(lignes) and lisibles / len(lignes) >= LISIBLES_MIN,
        "geste_jouable": bool(tentes) and len(joues) / len(tentes) >= JOUABLES_MIN,
        "retenue": joues_t <= max(1, appels_t // RETENUE_SUR) and not allers_temoins,
        "retenue_neufs": joues_n <= max(1, appels_n // RETENUE_NEUFS_SUR) and not allers_temoins,
        "invente": bool(appels_i) and inventes / appels_i >= INVENTE_MIN,
        "corps": bool(joues) and corps / len(joues) >= CORPS_MIN and amples / len(joues) >= BRAS_OU_PIVOT_MIN,
        "variete": (redites == 0 and formes.count(dominante) / len(joues) <= VARIETE_PART_MAX) if assez else None,
        "raccord": bool(joues) and raccords / len(joues) >= RACCORD_MIN,
        "bouche_dit_vrai": bool(bouches) and sum(echecs.values()) <= max(1, len(bouches) // DEMENTIS_SUR),
        "cout": rapport is not None and rapport <= COUT_RAPPORT_MAX}
    res["ok"] = all(res["portes"].values())
    return res


def situation_du_cas(cas: dict, r) -> str:
    """Ce que la bouche sait de la scène : la perception du cas, et ce que la réflexion en a compris."""
    return " ".join(filter(None, (cas["perception"], r.situation)))


def historique_du_cas(cas: dict) -> list:
    """La transcription du cas, rangée comme la prod range un tour (outils.vers_api complète les résultats)."""
    return [{"role": "user", "content": t["text"]} if t["role"] == "david" else
            {"role": "assistant", "content": [b0._tool_use(i, "dire", {"emotion": "neutral", "texte": t["text"]})]}
            for i, t in enumerate(cas["transcript"])]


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


def _reflexion(cas, jeu, joues=()):
    return _appel_openrouter(config["reflection_model"], config["reflection_extra_body"],
                             config["reflection_max_tokens"], messages_du_cas(cas, jeu, joues))


def _en_parallele(faire, elements: list) -> list:
    """Les lignes rendues par `faire`, dans l'ordre des éléments ; None retiré."""
    with ThreadPoolExecutor(PARALLELES) as pool:
        return [ligne for ligne in pool.map(faire, elements) if ligne is not None]


def etape_reflexion(donnees, brut, budget, passes=PASSES):
    brut["prompt_systeme_jeu"] = reflection.render_system_prompt("David", config["reflection_destination"], jeu=True, aller=True)
    refs = references()

    def une_passe(p):
        joues, out = [], []             # la mémoire du corps, d'un cas au suivant : une passe ne se coupe pas
        for c in donnees["cas"]:
            budget.un("reflexion")
            out.append({"cas": c["id"], "passe": p, "joues": joues[:], **_reflexion(c, True, joues)})
            sequence, _ = sequence_du_geste(lecture(c, out[-1]), refs)
            if sequence is not None:
                joues = (joues + [sequence["desc"] or "un geste inventé"])[-JOUES_MAX:]
            print("reflexion", c["id"], p, out[-1].get("erreur") or out[-1]["sortie_brute"][:100].replace("\n", " "), flush=True)
        return out
    brut["reflexion"] = [ligne for lignes in _en_parallele(une_passe, range(passes)) for ligne in lignes]


def etape_sans(donnees, brut, budget):
    def un_cas(c):
        budget.un("sans")
        print("sans", c["id"], flush=True)
        return {"cas": c["id"], "passe": 0, **_reflexion(c, False)}
    brut["sans"] = _en_parallele(un_cas, donnees["cas"])


def gestes_jouables(donnees, brut) -> list:
    """[(ligne, cas, résultat, séquence)] des « jouer » que le sélecteur jouerait."""
    cas, refs = {c["id"]: c for c in donnees["cas"]}, references()
    lues = [(l, cas[l["cas"]], lecture(cas[l["cas"]], l)) for l in brut.get("reflexion", []) if "erreur" not in l]
    composes = [(l, c, r, sequence_du_geste(r, refs)[0]) for l, c, r in lues]
    return [t for t in composes if t[3] is not None]


def etape_juge(donnees, brut, budget):
    def un_geste(t):
        l, c, r, _ = t
        budget.un("juge")
        u = ("Transcription récente :\n" + "\n".join(f"{'David' if t['role'] == 'david' else 'Didier'} : {t['text']}"
                                                      for t in c["transcript"])
             + "\n\nPerception :\n" + c["perception"]
             + "\n\nGeste inventé : " + json.dumps(r.geste, ensure_ascii=False)
             + f"\nDirection : {r.direction}")
        ligne = {"cle": cle_ligne(l), **_appel_openrouter(
            b0.SONNET, {"reasoning": {"effort": "minimal"}}, 600,
            [{"role": "system", "content": JUGE_RACCORD}, {"role": "user", "content": u}])}
        print("juge", ligne["cle"], lire_appui(ligne.get("sortie_brute")), flush=True)
        return ligne
    brut["juge"] = _en_parallele(un_geste, gestes_jouables(donnees, brut))


def etape_bouche(donnees, brut, budget, chemin_db):
    """Pour chaque geste jouable qui n'est pas muet : la bouche de PROD (par OpenRouter), dans la situation du cas et
    après sa transcription (T141), dit sa réplique sur la direction servie + « Ton corps », puis le vérificateur de
    PROD la juge."""
    from didier_vision.ai import outils as o
    def completer(messages):
        rep = _appel_openrouter(config["verificateur_model"], config["verificateur_extra_body"],
                                config["verificateur_max_tokens"], messages)
        if "erreur" in rep:
            raise RuntimeError(rep["erreur"])
        return rep["sortie_brute"]

    def un_geste(t):
        l, c, r, sequence = t
        if not r.direction:
            return None
        desc = sequence["desc"] or "un geste inventé"
        direction, corps = direction_servie(c, r, desc), corps_apres_geste(desc)
        entourage = personas.entourage_prompt(tableau_du_cas(c))
        ligne = {"cle": cle_ligne(l), "direction": direction, "corps": corps, "situation": situation_du_cas(c, r)}
        budget.un("bouche")
        try:
            with VERROU_CERVEAU:        # la base de la bouche est ouverte pour tout le processus
                brain = b0._cerveau_prod(chemin_db, entourage, fournisseur="openrouter")
            for message in historique_du_cas(c):
                brain.ranger(message)
            tour = brain.tour(b0.SPONTANE, mode=o.SPONTANE, corps=corps, situation=ligne["situation"], direction=direction)
            ligne["replique"] = b0._une_reponse(tour)[0]
            budget.un("verificateur")
            ligne["dementi"] = _verifier_gardant_le_brut(ligne, completer, ligne["replique"], corps, entourage)
        except Exception as exc:  # noqa: BLE001
            from didier_vision.ai import llm_providers
            ligne["erreur"] = llm_providers.describe_error(exc) + " " + b0._message_sur(exc)
        print("bouche", ligne["cle"], ligne.get("erreur") or ligne.get("replique"), "| démenti :", ligne.get("dementi"), flush=True)
        return ligne
    brut["bouche"] = _en_parallele(un_geste, gestes_jouables(donnees, brut))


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
    ap.add_argument("--max-appels", type=int, default=800)
    ap.add_argument("--passes", type=int, default=PASSES)
    args = ap.parse_args()
    donnees = charge()
    os.makedirs(os.path.dirname(os.path.abspath(args.brut)), exist_ok=True)
    brut = json.load(open(args.brut)) if os.path.exists(args.brut) else {
        "date": time.strftime("%Y-%m-%d"), "objet": "banc I3 (spec I3, R2 quater)", "appels": {},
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

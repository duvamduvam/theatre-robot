"""Contrat du PARTENAIRE DE SCÈNE en sim (lot T101, 15/12) — « viens par ici » devient un « aller voir ».

Spec : docs/spec-T101-partenaire-sim.md. Décision de David du 14/12 : en sim, un personnage qui le
représente, déplacé aux flèches du clavier (page scène), dont la position est connue de Didier.

Deux topics (theatre_contrats.topics) :
  - `sim/partenaire_cmd` (SIM SEULEMENT, pont web -> didier_sim/partenaire_sim_node), StringTime JSON
    {"dx", "dy"} : la direction TENUE, chacun -1, 0 ou 1. Renvoyée à 10 Hz tant
    qu'une flèche est tenue ; s'en taire = il s'arrête (partenaire_logic.SILENCE_ARRET_S).
    FACULTATIFS (spec-suiveur-sim.md §2) : "repere", "monde" (défaut) ou "didier" (dx = devant lui,
    dy = à sa gauche), "allure", "normale" (défaut) ou "lente", et "angle" (rad, 0 par défaut) : de
    combien la direction est tournée dans ce repère (la page y met l'orientation de la vue affichée).
  - `scene/partenaire`, StringTime JSON {"x", "y", "repere": "monde", "t_ms"} : la position du
    partenaire, d'où qu'elle vienne (en sim, la vérité terrain : ce que le nœud vient de poser).
    Aucun éditeur hors sim dans ce lot. Lue par l'écrivain du tableau des objets SEUL
    (didier_perception), qui en fait UN objet : celui-ci n'entre au tableau que si le paramètre
    `partenaire_nom` du nœud est renseigné (vide par défaut : rien sur le robot) et que la position
    a moins de FRAICHEUR_S.

L'objet du tableau a les mêmes champs qu'un objet de la carte (source « carte », repère monde,
emprise RAYON DEMI_TAILLE_M autour de sa position) : la chaîne « aller voir » (bouche, sélecteur,
régie) le prend tel quel, sans une ligne de plus. Distance d'arrêt : didier_rehearsal
standoff_pour(DEMI_TAILLE_M, garde du corps sûr) = 1,65 m du centre (test gravé côté régie).
Python PUR, stdlib seulement.
"""
import json
import math

from theatre_contrats import stringtime

# Identifiant de l'objet au tableau : pas de préfixe « carte/ » (la régie y chercherait un POI).
ID = "partenaire"
# « Rejoins-moi », « viens vers moi » : le LLM le désigne aussi ainsi.
ALIAS = ("moi",)
# Description dite dans « ce qui t'entoure » (didier_vision.ai.personas, `_nom_desc`).
DESC = "ton partenaire"
# Emprise d'une personne (m), RAYON autour de sa position : `emprise_m` de l'objet.
DEMI_TAILLE_M = 0.25
# Au-delà (s depuis la dernière position reçue), l'objet sort du tableau : jamais une vieille
# position prise pour vraie. Le nœud de sim publie à 5 Hz.
FRAICHEUR_S = 2.0
REPERE = "monde"
DIRECTIONS = (-1, 0, 1)
# `sim/partenaire_cmd` : repère de la direction et allure de marche (vitesses : partenaire_logic).
REPERE_DIDIER = "didier"
REPERES = (REPERE, REPERE_DIDIER)
ALLURE_LENTE, ALLURE_NORMALE = "lente", "normale"
ALLURES = (ALLURE_LENTE, ALLURE_NORMALE)


def encoder_position(x: float, y: float, t_ms: int) -> str:
    return json.dumps({"x": round(float(x), 3), "y": round(float(y), 3), "repere": REPERE, "t_ms": int(t_ms)})


def _fini(v, nom):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{nom} : nombre attendu")
    try:
        f = float(v)
    except OverflowError as exc:
        raise ValueError(f"{nom} : nombre absurde") from exc
    if not math.isfinite(f):
        raise ValueError(f"{nom} : nombre non fini")
    return f


def _objet_json(texte) -> dict:
    try:
        brut = stringtime.loads(texte)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"JSON illisible : {texte!r:.80}") from exc
    if not isinstance(brut, dict):
        raise ValueError(f"objet JSON attendu : {texte!r:.80}")
    return brut


def lire_position(texte):
    """Payload de `scene/partenaire` -> (x, y) en repère monde ; ValueError si quoi que ce soit cloche
    (le lecteur garde alors l'ancienne position, qui se périme seule)."""
    brut = _objet_json(texte)
    if brut.get("repere") != REPERE:
        raise ValueError(f"repere {brut.get('repere')!r} : seul {REPERE!r} est connu")
    return _fini(brut.get("x"), "x"), _fini(brut.get("y"), "y")


def encoder_commande(dx: int, dy: int) -> str:
    return json.dumps({"dx": int(dx), "dy": int(dy)})


def lire_commande(texte):
    """Payload de `sim/partenaire_cmd` -> (dx, dy), chacun -1, 0 ou 1 ; ValueError sinon."""
    brut = _objet_json(texte)
    sortie = []
    for k in ("dx", "dy"):
        v = brut.get(k)
        if isinstance(v, bool) or not isinstance(v, int) or v not in DIRECTIONS:
            raise ValueError(f"{k} : -1, 0 ou 1 attendu, reçu {v!r:.20}")
        sortie.append(v)
    return tuple(sortie)


def lire_angle(texte) -> float:
    """Payload de `sim/partenaire_cmd` -> rotation de la direction dans son repère (rad) ; absent = 0, ValueError sinon."""
    angle = _fini(_objet_json(texte).get("angle", 0.0), "angle")
    if abs(angle) > math.pi:
        raise ValueError(f"angle : au plus pi en valeur absolue, reçu {angle!r:.20}")
    return angle


def lire_options(texte):
    """Payload de `sim/partenaire_cmd` -> (repere, allure) ; absents = ("monde", "normale"), ValueError sinon."""
    brut = _objet_json(texte)
    repere, allure = brut.get("repere", REPERE), brut.get("allure", ALLURE_NORMALE)
    if repere not in REPERES:
        raise ValueError(f"repere : un de {REPERES} attendu, reçu {repere!r:.20}")
    if allure not in ALLURES:
        raise ValueError(f"allure : une de {ALLURES} attendue, reçu {allure!r:.20}")
    return repere, allure

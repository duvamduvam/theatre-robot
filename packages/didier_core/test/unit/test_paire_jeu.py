"""Lot L4c — la grande paire STOP / GO de la page scène, allumée selon l'état (didier_web.paire_jeu).

AFFICHAGE SEUL (retour du 29/11) : valeurs GRAVÉES, jamais recalculées avec la fonction testée ;
fraîcheur de `corps/etat` à 3,0 / 3,1 s (corps_etat.PEREMPTION_S). Le chemin du STOP n'en dépend
pas : gravé à la fin sur la source de la page et du pont.
"""
import pathlib

import pytest

from didier_web import paire_jeu, web_protocol

STATIC = pathlib.Path(paire_jeu.__file__).parent.parent / "static"


def corps(cause="aucune", marche="en_route"):
    return {"v": 1, "t_ms": 0, "marche": marche, "cause": cause, "qui_relance": None,
            "repart_dans_s": None, "geste": None, "ici": {"sur": None, "proches": []}, "phrase": "ok"}


def topics(cause="aucune", seance="en_cours", age_s=0.5, marche="en_route"):
    t = {"corps/etat": {"msg": corps(cause, marche), "age_s": age_s}}
    if seance is not None:
        t["rehearsal/state"] = {"msg": {"seance": seance}, "age_s": 1.0}
    return t


@pytest.mark.parametrize("cause, attendu", [
    ("david_stop_console", {"allume": "stop", "texte": "arrêté (console) jusqu'au GO"}),
    ("david_stop_voix", {"allume": "stop", "texte": "arrêté (voix) jusqu'au GO"}),
    ("david_route_off", {"allume": "stop", "texte": "arrêté (route off) jusqu'au GO"}),
    ("aucune", {"allume": "go", "texte": "en route"}),
    ("didier_pause", {"allume": "go", "texte": "en route"}),        # Didier s'arrête de lui-même : pas un STOP
    ("corps_sur_verrou", {"allume": "go", "texte": "en route"}),
])
def test_seance_en_cours_stop_si_david_retient_sinon_go(cause, attendu):
    assert paire_jeu.etat(topics(cause)) == attendu


@pytest.mark.parametrize("seance, texte", [("attente", "séance pas lancée"), ("terminee", "séance terminée"),
                                           (None, "séance pas lancée"), ("n'importe", "séance pas lancée")])
def test_seance_pas_en_cours_rien_d_allume_meme_sous_stop(seance, texte):
    assert paire_jeu.etat(topics("david_stop_console", seance)) == {"allume": None, "texte": texte}


def test_corps_perime_a_la_limite_de_trois_secondes():
    assert paire_jeu.etat(topics(age_s=3.0))["allume"] == "go"
    assert paire_jeu.etat(topics(age_s=3.1)) == {"allume": None, "texte": "pas de retour du robot"}


@pytest.mark.parametrize("t", [
    {}, {"corps/etat": None}, {"corps/etat": {"msg": "pas du json"}},
    {"corps/etat": {"msg": "illisible", "age_s": 0.1}}, {"corps/etat": {"msg": {"v": 2}, "age_s": 0.1}},
    {"corps/etat": {"msg": corps(), "age_s": "0.1"}},
])
def test_illisible_ou_absent_ne_leve_pas_et_n_allume_rien(t):
    assert paire_jeu.etat(dict(t, **{"rehearsal/state": {"msg": {"seance": "en_cours"}, "age_s": 0}})) == {
        "allume": None, "texte": "pas de retour du robot"}


def test_rehearsal_state_illisible_vaut_pas_lancee():
    t = topics()
    t["rehearsal/state"] = {"msg": "en_cours", "age_s": 0.1}
    assert paire_jeu.etat(t) == {"allume": None, "texte": "séance pas lancée"}


def test_les_causes_et_les_mots_sont_ceux_de_la_telecommande():
    """Même lecture que le pied de l'écran de la télécommande (gravé des deux côtés, sans import croisé)."""
    assert paire_jeu.CAUSES_VERROU == {"david_stop_console": "console", "david_stop_voix": "voix",
                                       "david_route_off": "route off"}
    logique = (STATIC.parent.parent / "telecommande_core" / "telecommande_core" / "logique.py").read_text(
        encoding="utf-8")
    assert ('CAUSES_VERROU = {corps_etat.DAVID_STOP_CONSOLE: "console", corps_etat.DAVID_STOP_VOIX: "voix",\n'
            '                 corps_etat.DAVID_ROUTE_OFF: "route off"}') in logique


def test_build_state_porte_la_paire():
    assert web_protocol.build_state({}, [], 0, False, jeu_paire={"allume": "go", "texte": "en route"}) == {
        "type": "state", "topics": {}, "nodes": [], "clients": 0, "writer_present": False,
        "jeu_paire": {"allume": "go", "texte": "en route"}}
    assert "jeu_paire" not in web_protocol.build_state({}, [], 0, False)


def test_la_page_peint_la_paire_sans_toucher_au_stop():
    """Affichage seul : la page lit `jeu_paire` du state et bascule une classe ; le STOP part toujours
    par `scene_stop` (un seul message, jugé par le pont), et le pont juge la paire dans _state_loop."""
    js = (STATIC / "scene.js").read_text(encoding="utf-8")
    assert "  afficherPaire(msg.jeu_paire);\n" in js
    assert 'document.querySelector(".jeu-stop").classList.toggle("jeu-allume", allume === "stop");' in js
    assert 'document.querySelector(".jeu-go").classList.toggle("jeu-allume", allume === "go");' in js
    corps_fn = js[js.index("function afficherPaire("):js.index("function afficherCorps(")]
    assert "envoyer" not in corps_fn and "scene_stop" not in corps_fn
    assert '    envoyer({ type: "scene_stop" });\n' in js
    html = (STATIC / "scene.html").read_text(encoding="utf-8")
    assert '<span id="jeu-paire" class="jeu-paire-texte"></span>' in html
    pont = (STATIC.parent / "didier_web" / "web_bridge_node.py").read_text(encoding="utf-8")
    assert "            jeu_paire=paire_jeu.etat(topics),   # L4c : la paire STOP / GO, affichage seul\n" in pont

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
    return {"v": 2, "t_ms": 0, "marche": marche, "cause": cause, "qui_relance": None,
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
    ("corps_sur_verrou", {"allume": None, "texte": "retenu (corps sûr)"}),   # T59 : ni GO ni STOP
    ("corps_sur_zone", {"allume": None, "texte": "retenu (corps sûr)"}),
])
def test_seance_en_cours_stop_si_david_retient_sinon_go(cause, attendu):
    assert paire_jeu.etat(topics(cause)) == attendu


@pytest.mark.parametrize("msg, suite", [
    ({"impro": "off", "cause": "demarrage", "t_ms": 0}, " · IMPRO éteinte, il n'invente rien"),
    ({"impro": "on", "cause": "cmd", "t_ms": 0}, ""), (None, ""), ("illisible", "")])
def test_t288_impro_eteinte_dite_a_cote_de_go(msg, suite):
    t = topics()
    t["jeu/impro_state"] = {"msg": msg, "age_s": 60.0}      # latché : son âge ne prouve rien
    assert paire_jeu.etat(t) == {"allume": "go", "texte": "en route" + suite}
    t["corps/etat"] = {"msg": corps("david_stop_voix", "arrete"), "age_s": 0.5}
    assert paire_jeu.etat(t)["texte"] == "arrêté (voix) jusqu'au GO"


def test_l_ecrivain_qui_ne_sait_pas_n_allume_rien():
    """« empêché » sans cause : corps_etat.exploitable le refuse, ni GO ni STOP."""
    assert paire_jeu.etat(topics("aucune", marche="empeche")) == {"allume": None, "texte": "pas de retour du robot"}


def corps_arrete(cause, qui, repart):
    c = corps(cause, "arrete")
    c.update(qui_relance=qui, repart_dans_s=repart)
    return {"corps/etat": {"msg": c, "age_s": 0.5}, "rehearsal/state": {"msg": {"seance": "en_cours"}, "age_s": 1}}


@pytest.mark.parametrize("cause, qui, repart, texte", [
    ("didier_lubie", "didier", 4.2, "arrêté par Didier (lubie) · repart seul dans 5 s"),
    ("didier_pause", "didier", None, "arrêté par Didier (pause) · repart seul"),
    ("didier_stop", "didier", 0.0, "arrêté par Didier (il s'est arrêté) · repart seul dans 0 s"),
    ("geste_fini", "didier", 3.0, "arrêté par Didier (geste fini) · repart seul dans 3 s"),
    ("didier_pause", None, None, "arrêté par Didier (pause)"),
    ("aucune", "david", None, "arrêté · GO le relance"),
])
def test_seance_du_09_12_un_arret_de_didier_n_est_jamais_en_route(cause, qui, repart, texte):
    """Séance du 09/12 : un arrêt de Didier (pause, lubie, stop d'origine didier, geste fini) était
    peint GO « en route ». Ni GO ni STOP : sa raison, et « repart seul » si c'est lui qui repart."""
    assert paire_jeu.etat(corps_arrete(cause, qui, repart)) == {"allume": None, "texte": texte}


def test_en_plein_geste_go_allume():
    assert paire_jeu.etat(topics("aucune", marche="geste")) == {"allume": "go", "texte": "en plein geste"}


@pytest.mark.parametrize("seance, texte", [("attente", "séance pas lancée · GO la lance"),
                                           ("terminee", "séance terminée · GO la relance"),
                                           (None, "séance pas lancée · GO la lance"),
                                           ("n'importe", "séance pas lancée · GO la lance")])
def test_seance_pas_en_cours_rien_d_allume_meme_sous_stop(seance, texte):
    assert paire_jeu.etat(topics("david_stop_console", seance)) == {"allume": None, "texte": texte}


@pytest.mark.parametrize("seance", ["attente", "terminee", None, "en_cours"])
def test_il_suit_david_hors_seance_la_paire_le_dit_en_route(seance):
    """Relecture du 31/12 : « séance pas lancée » pendant que ses roues tournent."""
    t = topics("aucune", seance)
    t["corps/etat"]["msg"]["suit"] = True
    assert paire_jeu.etat(t) == {"allume": "go", "texte": "en route"}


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
    assert paire_jeu.etat(t) == {"allume": None, "texte": "séance pas lancée · GO la lance"}


def test_build_state_porte_la_paire():
    assert web_protocol.build_state({}, [], 0, False, jeu_paire={"allume": "go", "texte": "en route"}) == {
        "type": "state", "topics": {}, "nodes": [], "clients": 0, "writer_present": False,
        "jeu_paire": {"allume": "go", "texte": "en route"}}
    assert "jeu_paire" not in web_protocol.build_state({}, [], 0, False)


def test_la_page_peint_la_paire_sans_toucher_au_stop():
    """Affichage seul : la page lit `jeu_paire` du state et bascule une classe ; le STOP part toujours
    par `scene_stop` (un seul message, jugé par le pont), et le pont juge la paire dans _state_loop."""
    js = (STATIC / "scene_jeu.js").read_text(encoding="utf-8")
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

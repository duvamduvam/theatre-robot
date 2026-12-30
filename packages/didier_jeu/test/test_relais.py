"""Mode dégradé (revue A1, bloquant 2) : le chemin d'arrêt vocal ne dépend
jamais d'un JSON de séquence — RelaisSeul relaie stop/go, rien d'autre. Lot S1 :
mêmes règles d'origine que le sélecteur (verrou de David seul, go de Didier ignoré,
stop de Didier relayé sans verrou ni reprise)."""
import ast
import pathlib

import pytest

from theatre_contrats.chat_move import Dates


def test_relais_seul_relaie_stop_et_go_sans_initiative():
    from didier_jeu.relais import RelaisSeul
    r = RelaisSeul("RepertoireError('séquence illisible')")
    debut = r.vider_sorties()
    assert [s[1] for s in debut if s[0] == "journal"] == ["degrade"]
    r.sur_chat_move_bouche("stop", 1.0)
    r.sur_person_box(0.2, 0.3, 0.9, 1.1)                    # ignoré
    r.sur_poi_event({"poi": "x", "event": "enter"}, 1.2)    # ignoré
    r.sur_chat_move_bouche({"cmd": "avancer", "metres": 1.0}, 1.3)
    assert r.tick(2.0) is None
    r.sur_chat_move_bouche("go", 3.0)
    out = r.vider_sorties()
    assert [s[1] for s in out if s[0] == "chat_move"] == [{"cmd": "stop", "origine": "david"},
                                                          {"cmd": "go", "origine": "david"}]
    assert r.intention(3.0)["action"] == "degrade"


def test_relais_seul_go_de_didier_ignore_stop_de_didier_sans_verrou():
    from didier_jeu.relais import RelaisSeul
    r = RelaisSeul("x")
    r.vider_sorties()
    r.sur_chat_move_bouche({"cmd": "stop", "origine": "didier"}, 1.0)
    assert r.verrou_david is False                      # relayé, sans verrou (ni reprise : aucun go seul)
    r.sur_console({"cmd": "stop"}, 2.0)
    r.sur_chat_move_bouche({"cmd": "go", "origine": "didier"}, 3.0)
    assert r.verrou_david is True                       # le go de Didier ne lève rien
    r.sur_console({"cmd": "go"}, 4.0)
    assert [s[1] for s in r.vider_sorties() if s[0] == "chat_move"] == [
        {"cmd": "stop", "origine": "didier"}, {"cmd": "stop", "origine": "david"}, {"cmd": "go", "origine": "david"}]
    assert r.verrou_david is False


def test_jeu_node_replie_en_relais_seul_sur_erreur_de_chargement():
    src = (pathlib.Path(__file__).resolve().parents[1] / "didier_jeu" / "jeu_node.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    essais = [n for n in ast.walk(tree) if isinstance(n, ast.Try)
              and "Selecteur(" in ast.unparse(n.body[-2] if len(n.body) > 1 else n.body[0])
              or isinstance(n, ast.Try) and any("Selecteur(" in ast.unparse(b) for b in n.body)]
    assert len(essais) == 1
    gestion = essais[0].handlers[0]
    assert ast.unparse(gestion.type) == "Exception"            # TOUTE erreur de chargement
    assert "RelaisSeul(" in ast.unparse(gestion)
    # Le chargement des séquences est DANS l'essai (sinon il tuerait le relais).
    assert any("candidates(" in ast.unparse(b) for b in essais[0].body)


def test_relais_seul_go_de_la_bouche_ne_leve_pas_un_stop_de_david():
    """Test d'origine (revue A1, B2) rétabli sur les règles S1 : en mode dégradé aussi, un STOP
    de la console n'est levé que par la console ; un mot d'arrêt l'est par la bouche."""
    from didier_jeu.relais import RelaisSeul
    r = RelaisSeul("x")
    r.vider_sorties()
    r.sur_console({"cmd": "stop"}, 1.0)
    r.sur_chat_move_bouche("go", 2.0)                        # « en route » dit à Didier : refusé
    assert r.verrou == "console"
    r.sur_console({"cmd": "go"}, 3.0)
    r.sur_chat_move_bouche("stop", 4.0)                      # mot d'arrêt : verrou « voix »
    r.sur_chat_move_bouche("go", 5.0)                        # levé par la bouche
    assert [s[1] for s in r.vider_sorties() if s[0] == "chat_move"] == [
        {"cmd": "stop", "origine": "david"}, {"cmd": "go", "origine": "david"},
        {"cmd": "stop", "origine": "david"}, {"cmd": "go", "origine": "david"}]
    assert r.verrou is None


def test_relais_seul_un_stop_coupe_la_sequence_apres_l_avoir_relaye():
    """B5b : sélecteur dégradé, un bug lancé de la page tourne encore ; le stop part d'abord, puis la coupure."""
    from didier_jeu.relais import RelaisSeul
    stop = {"cmd": "stop", "origine": "didier"}
    for demande, origine in (("stop", "david"), (stop, "didier"), ({"cmd": "pause", "origine": "david"}, "david")):
        r = RelaisSeul("x")
        r.vider_sorties()
        r.sur_chat_move_bouche(demande, 1.0)
        assert [s for s in r.vider_sorties() if s[0] != "journal"] == [
            ("chat_move", {"cmd": "stop", "origine": origine}), ("animation", False)] + ([("audio", "stop")] if origine == "david" else [])
    r.sur_console({"cmd": "stop"}, 2.0)
    assert ("animation", False) in r.vider_sorties()
    r.sur_console({"cmd": "go"}, 3.0)
    assert [s[0] for s in r.vider_sorties()] == ["chat_move", "journal"]


def test_relais_seul_une_route_off_de_david_coupe_la_sequence():
    from didier_jeu.relais import RelaisSeul
    r = RelaisSeul("x")
    r.vider_sorties()
    r.sur_route_cause("boot", 1.0)
    assert r.vider_sorties() == []
    r.sur_route_cause("cmd", 2.0)
    assert [s for s in r.vider_sorties() if s[0] != "journal"] == [("animation", False)]
    assert r.verrou_david is False                      # la route est déjà éteinte : rien d'autre ne change


def _relais_avec_bugs():
    from didier_jeu.relais import RelaisSeul
    r = RelaisSeul("x")
    r.bugs_connus = frozenset({"tic", "coupure"})
    r.vider_sorties()
    return r


def _vu(r, nom):
    """La séquence `nom` paraît en scène -> coupée ?"""
    r.vider_sorties()
    r.sur_animation_state(nom, 5.0)
    coupe = [s for s in r.vider_sorties() if s[0] != "journal"] == [("animation", False)]
    r.sur_animation_state("", 6.0)
    return coupe


@pytest.mark.parametrize("route, coupe", [("on", True), ("goto", True), ("off", False), ("arrived", False)])
def test_degrade_un_bug_ne_joue_pas_quand_la_route_tient_ses_roues(route, coupe):
    """T243 : personne n'y demande la halte ; « on » compris à l'arrêt posé par Didier."""
    r = _relais_avec_bugs()
    r.sur_route_state(route, 1.0)
    assert _vu(r, "tic") is coupe
    assert _vu(r, "danse") is False


def test_degrade_route_off_pilote_mort_un_bug_peut_jouer():
    r = _relais_avec_bugs()
    r.sur_route_state("on", 1.0)
    r.sur_route_off(2.0)
    assert _vu(r, "tic") is False


def test_degrade_la_route_repart_pendant_un_bug():
    r = _relais_avec_bugs()
    r.sur_animation_state("tic", 1.0)
    r.vider_sorties()
    r.sur_route_state("on", 2.0)
    assert ("animation", False) in r.vider_sorties()


def test_relais_seul_sous_un_stop_de_david_un_bug_est_coupe_jusqu_a_son_go():
    """T194 [sécurité] : route quittée, un bug cliqué après le STOP pivotait."""
    r = _relais_avec_bugs()
    assert _vu(r, "tic") is False
    r.sur_console({"cmd": "stop"}, 1.0)
    assert _vu(r, "tic") is True and _vu(r, "parle") is False       # un bug seulement
    r.sur_console({"cmd": "go"}, 2.0)
    assert _vu(r, "tic") is False


def test_relais_seul_curseur_a_0_un_bug_est_coupe_meme_en_plein_jeu():
    r = _relais_avec_bugs()
    r.sur_animation_state("coupure", 1.0)
    assert r.vider_sorties() == []
    r.sur_seance({"seance": "en_cours", "arret_vocal": False, "curseur_a_zero": True}, 2.0)
    assert ("animation", False) in r.vider_sorties()
    r.sur_seance("illisible", 3.0)
    assert _vu(r, "tic") is True                                    # le dernier état lu reste
    r.sur_seance({"seance": "en_cours", "arret_vocal": False, "curseur_a_zero": False}, 4.0)
    assert _vu(r, "tic") is False


def test_relais_seul_relance_sous_un_arret_pose_attend_le_go_de_david():
    pose = {"seance": "en_cours", "arret_vocal": True, "curseur_a_zero": False}
    r = _relais_avec_bugs()
    r.sur_seance(pose, 1.0)
    assert _vu(r, "tic") is True
    r.sur_chat_move_bouche("go", 2.0)
    assert _vu(r, "tic") is False
    r.sur_seance(pose, 3.0)                                         # plus le premier : l'arrêt de Didier
    assert _vu(r, "tic") is False


def test_relais_seul_l_ordre_route_off_coupe_sans_sa_cause():
    """T195 : route_driver mort, la cause ne viendra pas."""
    r = _relais_avec_bugs()
    r.sur_route_off(1.0)
    assert [s for s in r.vider_sorties() if s[0] != "journal"] == [("animation", False)]
    assert r.verrou_david is False


# ================================================================ l'heure où David l'a dit (T207) [sécurité]
# Mutations à voir rougir : clé absente du go relayé, posée sur le stop, arret_david lu une seule fois ou jamais.
def test_relais_seul_le_go_de_david_porte_l_heure_ou_il_l_a_dit():
    r = _relais_avec_bugs()
    r.sur_chat_move_bouche("stop", 1.0, dates=Dates(1700000001.0))
    r.sur_chat_move_bouche("go", 2.0, dates=Dates(1700000002.5))
    r.sur_console({"cmd": "go"}, 3.0, dates=Dates(1700000003.5))
    r.sur_console({"cmd": "go"}, 4.0, dates=Dates(None))
    assert [s[1] for s in r.vider_sorties() if s[0] == "chat_move"] == [
        {"cmd": "stop", "origine": "david", "dit_a": 1700000001.0}, {"cmd": "go", "origine": "david", "dit_a": 1700000002.5},
        {"cmd": "go", "origine": "david", "dit_a": 1700000003.5}, {"cmd": "go", "origine": "david"}]


def test_relais_seul_un_arret_de_david_dit_par_l_etat_coupe_tant_qu_il_tient():
    libre = {"seance": "en_cours", "arret_vocal": False, "curseur_a_zero": False, "arret_david": False}
    pose = {"seance": "en_cours", "arret_vocal": True, "curseur_a_zero": False, "arret_david": True}
    r = _relais_avec_bugs()
    r.sur_seance(libre, 1.0)
    r.sur_animation_state("tic", 2.0)
    r.vider_sorties()
    r.sur_seance(pose, 3.0)
    assert ("animation", False) in r.vider_sorties()
    r.sur_seance("illisible", 4.0)
    assert _vu(r, "tic") is True and r.verrou_david is False
    r.sur_seance(libre, 5.0)                                        # il tombe avec l'état, sans go
    assert _vu(r, "tic") is False
    r.sur_seance({**pose, "arret_david": False}, 6.0)               # l'arrêt de Didier n'interdit rien
    assert _vu(r, "tic") is False

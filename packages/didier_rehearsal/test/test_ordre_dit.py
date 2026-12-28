"""Le stop de David l'emporte toujours sur un go DIT avant lui (T207) [sécurité]. Le go fait un détour par le
sélecteur et porte l'heure où il a été dit (`dit_a`) ; le stop, lu en direct (T190), a la sienne : l'heure
d'émission que rclpy donne au rappel (source_timestamp).
Banc de test_stop_direct.py ; ici chaque message porte ses heures : DITE (époque) et d'ARRIVÉE.

Mutations (doivent rougir) :
  - ordre_perime jamais vrai -> test_go_puis_stop_le_go_relaye_apres_ne_relance_rien
  - `<=` en `<` dans ordre_perime -> …[meme_heure]
  - heure du stop retenue seulement s'il arrête, ou jamais -> test_un_stop_perime_compte_quand_meme, …ne_relance_rien
  - heure dite ignorée par stop_direct -> test_selecteur_fige_regisseur_en_retard_le_stop_dit_apres_arrete
  - heures dites seules, arrivée ignorée -> test_une_horloge_fausse_ne_refuse_jamais_un_stop
  - go ignoré retenu comme dernier go -> test_un_go_ignore_n_est_pas_le_dernier_go
  - `dit_a` exigé -> test_un_go_sans_heure_lisible_passe_comme_avant
  - stop de Didier retenu, go de Didier jugé -> test_seuls_le_stop_et_le_go_de_david_comptent
  - stop sans heure qui efface la précédente -> test_un_stop_sans_heure_n_efface_pas_celle_du_precedent
  - geste jamais périmé, ou heure laissée dans la réponse -> test_un_geste_dit_avant_le_stop_ne_leve_rien
  - geste toujours refusé sous un stop, ou heure laissée -> test_un_geste_dit_apres_le_stop_ou_sans_heure_part
  - stop jugé sur son heure d'émission -> test_bouche_en_avance_…, test_bouche_en_retard_…
  - stop relayé qui ne lève pas le jugement, ou n'importe lequel qui le lève -> test_page_en_retard_…, test_seul_ce_stop_relaye_…
  - relayé lu avant le direct oublié -> test_relaye_lu_avant_le_direct
  - premier stop gardé au lieu du dernier, geste jugé sous un arrêt seulement -> test_le_dernier_stop_compte_…
  - arret_david vrai pour tout arrêt, ou jamais -> test_l_etat_dit_si_l_arret_est_de_david
"""
import json

import pytest
import rclpy_factice

from didier_rehearsal.director import ordre_perime, stop_direct
from test_director_node import _echos, _fader, _publie, _recevoir, _voice_moves, regisseur  # noqa: F401 (fixture)
from test_director_node_goto import _odom
from test_stop_direct import GO, STOP, _arrete, en_marche  # noqa: F401 (fixture)

T0 = 1700000000.0            # l'horloge murale du banc est figée à T0 + 0,5
IGNORE = {"cmd": "go", "origine": "david", "effect": "ignored", "reason": "stop_plus_recent"}
PASSE = {"cmd": "go", "origine": "david", "effect": "resume"}


def _lu(n, topic, demande, arrive, dit=None):
    infos = {"received_timestamp": int((T0 + arrive) * 1e9)}
    if dit is not None:
        infos["source_timestamp"] = int((T0 + dit) * 1e9)
    n.abonnements[topic].rappel(rclpy_factice.StringTime(msg=json.dumps(demande)), infos)


def _stop(n, dit, arrive=None):
    """Arrivé à l'instant où il est dit ; `dit` None sans arrivée : aucune heure du tout."""
    if dit is None and arrive is None:
        n.abonnements["rehearsal/chat_move"].rappel(rclpy_factice.StringTime(msg=json.dumps(STOP)), {})
    else:
        _lu(n, "rehearsal/chat_move", STOP, dit if arrive is None else arrive, dit)


def _stop_relaye(n, dit):
    """Le même, relayé par le sélecteur : `dit_a` = son heure d'émission telle quelle."""
    _lu(n, "jeu/chat_move", {**STOP, "dit_a": T0 + dit}, 0.5)


def _go(n, dit_a, arrive=0.5):
    """Le go relayé : `dit_a` posé par le sélecteur, None = pas de clé."""
    _lu(n, "jeu/chat_move", GO if dit_a is None else {**GO, "dit_a": T0 + dit_a}, arrive)


@pytest.mark.parametrize("go_dit", [-3.0, -2.25, -2.0], ids=["bien_avant", "juste_avant", "meme_heure"])
def test_go_puis_stop_le_go_relaye_apres_ne_relance_rien(en_marche, go_dit):  # noqa: F811
    """Trou 1 : « go », « stop » coup sur coup, sélecteur lent."""
    n = en_marche
    _stop(n, dit=-2.0)
    n.horloge.t = 1003.0
    avant = {t: list(_publie(n, t)) for t in ("route", "route_speed", "route_goto", "rehearsal/state")}
    _go(n, go_dit)
    assert _arrete(n) == (0.5, "david") and _publie(n, "route_speed") == ["0"]
    assert {t: _publie(n, t) for t in avant} == avant
    assert _voice_moves(n)[-1] == IGNORE


def test_un_go_dit_apres_le_stop_relance(en_marche):  # noqa: F811
    """Le GO de la console compris : il porte sa propre heure, par le même topic."""
    n = en_marche
    _stop(n, dit=-2.0)
    n.horloge.t = 1003.0
    _go(n, -1.75)
    assert _arrete(n) == (None, None) and _publie(n, "route_speed") == ["0", "0.5"]
    assert _voice_moves(n)[-1] == PASSE


@pytest.mark.parametrize("dit_a", ["absent", None, True, "1700000000", -5, 0, float("nan"), float("inf"), 10 ** 400, [1]],
                         ids=lambda v: str(v)[:12])
def test_un_go_sans_heure_lisible_passe_comme_avant(en_marche, dit_a):  # noqa: F811
    n = en_marche
    _stop(n, dit=-2.0)
    n.horloge.t = 1003.0
    _recevoir(n, "jeu/chat_move", json.dumps(GO if dit_a == "absent" else {**GO, "dit_a": dit_a}))
    assert _arrete(n) == (None, None) and _voice_moves(n)[-1] == PASSE


def test_un_stop_sans_heure_dite_n_ecarte_aucun_go(en_marche):  # noqa: F811
    n = en_marche
    _stop(n, dit=None)
    assert _arrete(n) == (0.5, "david")
    n.horloge.t = 1003.0
    _go(n, -3.0)
    assert _arrete(n) == (None, None)


def test_selecteur_fige_regisseur_en_retard_le_stop_dit_apres_arrete(en_marche):  # noqa: F811
    """Trou 2 : go dit à -9, stop dit et arrivé à -6 ; le sélecteur dégelé relaie le go à 0, lu le premier."""
    n = en_marche
    _go(n, -9.0, arrive=0.0)
    _stop(n, dit=-6.0, arrive=-6.0)
    assert _arrete(n) == (0.5, "david") and _publie(n, "route_speed") == ["0"]


def test_un_stop_dit_nettement_avant_le_go_reste_perime(en_marche):  # noqa: F811
    n = en_marche
    _go(n, -3.0, arrive=-2.9)
    _stop(n, dit=-6.0, arrive=-5.9)
    assert _arrete(n) == (None, None) and _voice_moves(n)[-1]["reason"] == "go_plus_recent"


def test_un_stop_perime_compte_quand_meme(en_marche):  # noqa: F811
    """Un go encore plus ancien que ce stop, relayé ensuite, reste ignoré."""
    n = en_marche
    _go(n, -3.0, arrive=-2.9)
    _stop(n, dit=-6.0, arrive=-5.9)
    n.horloge.t = 1005.0
    _go(n, -7.0)
    assert _voice_moves(n)[-1] == IGNORE


def test_un_go_ignore_n_est_pas_le_dernier_go(en_marche):  # noqa: F811
    """Retenu, il ferait juger périmé le stop suivant, sans heure dite et arrivé avant lui."""
    n = en_marche
    _stop(n, dit=-4.0, arrive=-4.0)
    n.horloge.t = 1003.0
    _go(n, -5.0, arrive=0.0)
    _stop(n, dit=None, arrive=-3.0)
    assert [m["effect"] for m in _voice_moves(n)] == ["hold", "ignored", "hold"]


@pytest.mark.parametrize("go_dit, stop_dit", [(60.0, -1.0), (-4.0, -60.0)], ids=["go_en_avance", "stop_en_retard"])
def test_une_horloge_fausse_ne_refuse_jamais_un_stop(en_marche, go_dit, stop_dit):  # noqa: F811
    """La console et la bouche ne sont pas à la même heure : le stop est arrivé après le go, il arrête."""
    n = en_marche
    _go(n, go_dit, arrive=-4.0)
    _stop(n, dit=stop_dit, arrive=-1.0)
    assert _arrete(n) == (0.5, "david")


@pytest.mark.parametrize("demande, attendu", [
    (STOP, True), ({"cmd": "stop", "origine": "didier"}, False), ({"cmd": "stop", "origine": "inconnue"}, True)],
    ids=["david", "didier", "inconnue"])
def test_l_etat_dit_si_l_arret_est_de_david(en_marche, demande, attendu):  # noqa: F811
    n = en_marche
    _lu(n, "jeu/chat_move", demande, 0.5)
    etat = json.loads(_publie(n, "rehearsal/state")[-1])
    assert (etat["arret_vocal"], etat["arret_david"]) == (True, attendu)
    _stop(n, dit=0.0)                                           # David reprend l'arrêt de Didier à son compte
    assert json.loads(_publie(n, "rehearsal/state")[-1])["arret_david"] is True
    n.horloge.t = 1003.0
    _go(n, 0.25)
    assert json.loads(_publie(n, "rehearsal/state")[-1])["arret_david"] is False


def test_regles_pures():
    assert (ordre_perime(10.0, 10.0), ordre_perime(9.0, 10.0), ordre_perime(10.01, 10.0)) == (True, True, False)
    assert (ordre_perime(None, 10.0), ordre_perime(9.0, None), ordre_perime(None, None)) == (False, False, False)
    # Arrivées : 5 s d'écart, donc « périmé » sans heure dite ; les heures dites peuvent seulement rendre l'arrêt.
    assert stop_direct("stop", 10.0, 15.0, 100.0, None) == stop_direct("stop", 10.0, 15.0, None, 100.0) == "perime"
    assert (stop_direct("stop", 10.0, 15.0, 100.0, 101.0), stop_direct("stop", 10.0, 15.0, 100.0, 101.5)) == ("arret", "perime")
    assert stop_direct("stop", 10.0, 10.5, 100.0, 200.0) == "arret"


def test_seuls_le_stop_et_le_go_de_david_comptent(en_marche):  # noqa: F811
    """Un stop de Didier n'écarte pas un go de David ; un go de Didier n'est pas jugé sur une heure."""
    n = en_marche
    _stop(n, dit=-5.0)
    _lu(n, "rehearsal/chat_move", {"cmd": "stop", "origine": "didier"}, 0.5, dit=-2.0)
    _stop(n, dit=None)                                          # sans heure : la dernière connue reste
    n.horloge.t = 1003.0
    _go(n, -3.0)
    assert _voice_moves(n)[-1] == PASSE
    _lu(n, "jeu/chat_move", {"cmd": "stop", "origine": "didier"}, 0.5)
    n.horloge.t = 1006.0
    _lu(n, "jeu/chat_move", {"cmd": "go", "origine": "didier", "dit_a": T0 - 9.0}, 0.5)
    assert _voice_moves(n)[-1] == {"cmd": "go", "origine": "didier", "effect": "resume"}


def test_un_stop_sans_heure_n_efface_pas_celle_du_precedent(en_marche):  # noqa: F811
    n = en_marche
    _stop(n, dit=-2.0)
    _stop(n, dit=None)
    n.horloge.t = 1003.0
    _go(n, -3.0)
    assert _voice_moves(n)[-1] == IGNORE


GESTES = [{"cmd": "tourner", "angle_deg": 90, "origine": "david"}, {"cmd": "avancer", "metres": 1.0, "origine": "david"},
          {"cmd": "aller_voir", "objet": "banc", "id": "poi:banc", "origine": "david"},
          {"cmd": "tour_de", "objet": "banc", "sens": "gauche", "origine": "david"},
          {"cmd": "tourner_vers", "objet": "banc", "origine": "david"}, {"cmd": "tourner", "angle_deg": 90}]


@pytest.mark.parametrize("geste", GESTES, ids=lambda g: g["cmd"] + ("" if "origine" in g else "_ancien"))
def test_un_geste_dit_avant_le_stop_ne_leve_rien(en_marche, geste):  # noqa: F811
    """« Tourne », « stop » coup sur coup, sélecteur lent : l'arrêt tient, aucun ordre au corps. La réponse redit la
    demande SANS son heure : le sélecteur et la bouche l'apparient par égalité."""
    n = en_marche
    _odom(n, 0.0, 0.0)
    _stop(n, dit=-2.0)
    n.horloge.t = 1003.0
    _odom(n, 0.0, 0.0)
    avant = {t: list(_publie(n, t)) for t in ("route", "route_speed", "route_goto", "rehearsal/state")}
    _lu(n, "jeu/chat_move", {**geste, "dit_a": T0 - 2.25}, 0.5)
    assert _arrete(n) == (0.5, "david") and {t: _publie(n, t) for t in avant} == avant
    rep = json.loads(_publie(n, "rehearsal/chat_move_reply")[-1])
    assert (rep["demande"], rep["effect"]) == (geste, "arret_de_david")


@pytest.mark.parametrize("heure", [{"dit_a": T0 - 1.75}, {"dit_a": "midi"}, {}], ids=["dit_apres", "illisible", "sans_heure"])
def test_un_geste_dit_apres_le_stop_ou_sans_heure_part(en_marche, heure):  # noqa: F811
    n = en_marche
    _stop(n, dit=-2.0)
    n.horloge.t = 1003.0
    _odom(n, 0.0, 0.0)
    _lu(n, "jeu/chat_move", {**GESTES[0], **heure}, 0.5)
    assert _arrete(n) == (None, None) and json.loads(_publie(n, "route_goto")[-1]) == {"turn_rad": 1.5707963267948966}
    rep = json.loads(_publie(n, "rehearsal/chat_move_reply")[-1])
    assert (rep["demande"], rep["effect"]) == (GESTES[0], "accepted")


# ---------------------------------------------------------------- bouche, page et robot à des heures différentes
@pytest.mark.parametrize("avance", [60.0, 3600.0])
def test_bouche_en_avance_les_ordres_de_la_page_passent(en_marche, avance):  # noqa: F811
    n = en_marche
    _stop(n, dit=-2.0 + avance, arrive=-2.0)
    n.horloge.t = 1003.0
    _go(n, -1.75)
    assert _arrete(n) == (None, None) and _voice_moves(n)[-1] == PASSE


def test_bouche_en_retard_un_ordre_dit_avant_reste_ignore(en_marche):  # noqa: F811
    n = en_marche
    _stop(n, dit=-62.0, arrive=-2.0)
    n.horloge.t = 1003.0
    _go(n, -3.0)
    assert _arrete(n) == (0.5, "david") and _voice_moves(n)[-1] == IGNORE


def test_page_en_retard_le_stop_relaye_rend_la_main(en_marche):  # noqa: F811
    """L'heure de la page a 60 s de retard : son GO, relayé APRÈS ce stop, a été décidé en le sachant."""
    n = en_marche
    _stop(n, dit=-2.0)
    n.horloge.t = 1003.0
    _go(n, -61.0)
    assert _voice_moves(n)[-1] == IGNORE            # stop pas encore vu du sélecteur : dans le doute, l'arrêt tient
    _stop_relaye(n, -2.0)
    n.horloge.t = 1006.0
    _go(n, -60.0)
    assert _arrete(n) == (None, None) and _voice_moves(n)[-1] == PASSE


@pytest.mark.parametrize("relaye", [{**STOP, "dit_a": T0 - 5.0}, STOP, {"cmd": "stop", "origine": "didier"}],
                         ids=["plus_ancien", "console_ou_reviens", "didier"])
def test_seul_ce_stop_relaye_rend_la_main(en_marche, relaye):  # noqa: F811
    n = en_marche
    _stop(n, dit=-2.0)
    _lu(n, "jeu/chat_move", relaye, 0.5)
    n.horloge.t = 1003.0
    _go(n, -3.0)
    assert _arrete(n)[1] == "david" and _voice_moves(n)[-1] == IGNORE


def test_relaye_lu_avant_le_direct(en_marche):  # noqa: F811
    n = en_marche
    _stop_relaye(n, -2.0)
    _stop(n, dit=-2.0)
    n.horloge.t = 1003.0
    _go(n, -61.0)
    assert _voice_moves(n)[-1] == PASSE


def test_le_dernier_stop_compte_meme_arret_leve(en_marche):  # noqa: F811
    """Stop, go, second stop, puis un geste dit entre les deux ; et le même après une levée au curseur."""
    n = en_marche
    _stop(n, dit=-8.0)
    n.horloge.t = 1003.0
    _go(n, -7.0)
    _stop(n, dit=-2.0)
    n.horloge.t = 1006.0
    _odom(n, 0.0, 0.0)
    _lu(n, "jeu/chat_move", {**GESTES[0], "dit_a": T0 - 5.0}, 0.5)
    assert _arrete(n) == (0.5, "david")
    _echos(n)
    _fader(n, "0.8")
    assert _arrete(n) == (None, None)
    avant = list(_publie(n, "route_goto"))
    _lu(n, "jeu/chat_move", {**GESTES[0], "dit_a": T0 - 5.0}, 0.5)
    assert _publie(n, "route_goto") == avant


def test_bouche_en_retard_son_stop_n_est_pas_perime(en_marche):  # noqa: F811
    """Trou 2, bouche 60 s en retard : go dit à -9, relayé à 0 ; stop arrivé à -6, lu après."""
    n = en_marche
    _go(n, -9.0, arrive=0.0)
    _stop(n, dit=-66.0, arrive=-6.0)
    assert _arrete(n) == (0.5, "david")


def test_un_stop_sans_emission_est_juge_a_son_arrivee(en_marche):  # noqa: F811
    n = en_marche
    _stop(n, dit=None, arrive=-2.0)
    n.horloge.t = 1003.0
    _go(n, -3.0)
    assert _voice_moves(n)[-1] == IGNORE

"""État de séance exposé à la page scène (didier_rehearsal.rehearsal_state) --
logique PURE, valeurs gravées en dur (un test qui recalcule l'attendu avec la
fonction testée ne teste rien). Le publieur (node) : test_director_node.py ;
la lecture seule côté pont : test_web_protocol.py."""
import json

import pytest

from didier_rehearsal.rehearsal_state import rehearsal_state


@pytest.mark.parametrize("started,ended,hold,curseur,david,attendu", [
    (False, False, False, False, False, '{"seance": "attente", "arret_vocal": false, "curseur_a_zero": false, "arret_david": false}'),
    (False, False, True, False, True, '{"seance": "attente", "arret_vocal": true, "curseur_a_zero": false, "arret_david": true}'),     # « stop » vocal hors séance
    (True, False, False, False, False, '{"seance": "en_cours", "arret_vocal": false, "curseur_a_zero": false, "arret_david": false}'),
    (True, False, True, False, True, '{"seance": "en_cours", "arret_vocal": true, "curseur_a_zero": false, "arret_david": true}'),
    (True, True, False, False, False, '{"seance": "terminee", "arret_vocal": false, "curseur_a_zero": false, "arret_david": false}'),
    (True, True, True, False, True, '{"seance": "terminee", "arret_vocal": true, "curseur_a_zero": false, "arret_david": true}'),
    (True, False, False, True, False, '{"seance": "en_cours", "arret_vocal": false, "curseur_a_zero": true, "arret_david": false}'),
    (True, False, True, False, False,                       # l'arrêt est de Didier (T207)
     '{"seance": "en_cours", "arret_vocal": true, "curseur_a_zero": false, "arret_david": false}'),
    (False, True, False, False, False, '{"seance": "attente", "arret_vocal": false, "curseur_a_zero": false, "arret_david": false}'),    # incohérent : jamais démarrée
])
def test_payload_grave(started, ended, hold, curseur, david, attendu):
    assert rehearsal_state(started, ended, hold, curseur, david) == attendu


def test_payload_ne_porte_que_quatre_cles_aucune_panne():
    """La page ne doit jamais trahir le tirage : exactement ces quatre clés, rien
    de plus (ni id de panne, ni type, ni vitesse imposée)."""
    assert sorted(json.loads(rehearsal_state(True, False, True, True, True))) == [
        "arret_david", "arret_vocal", "curseur_a_zero", "seance"]

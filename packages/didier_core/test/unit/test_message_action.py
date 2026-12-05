"""Module pur `didier_core.nodes.message_action` (L5-5a) : du StringTime décodé au dict d'action.

Reprend à l'identique le corps de l'ancien `SubscriberNode.listener_callback`. Valeurs EN DUR (les
clés 'animation' et 'duration' sont celles du contrat, gravées ici, pas relues du code testé).

Mutations contrôlées : DURATION toujours posé, DURATION posé pour time == 0 inversé en `== 0`,
ANIMATION omis, ANIMATION conditionné à anim vrai, valeur sous une autre clé.
"""
from didier_core.nodes.message_action import construire_message_action


def test_sans_duree_ni_animation():
    assert construire_message_action("audio", "bonjour", False, 0) == {"audio": "bonjour", "animation": False}


def test_avec_duree_et_animation():
    assert construire_message_action("system", {"a": 1}, True, 1500) == {
        "system": {"a": 1}, "animation": True, "duration": 1500}


def test_duree_nulle_absente_meme_flottante():
    assert "duration" not in construire_message_action("audio", 1, True, 0.0)


def test_duree_negative_est_gardee():
    # `!= 0` et non `> 0` : comportement d'origine conservé tel quel.
    assert construire_message_action("audio", 1, False, -5)["duration"] == -5


def test_la_cle_est_le_type_d_action():
    assert list(construire_message_action("system", 7, False, 0)) == ["system", "animation"]

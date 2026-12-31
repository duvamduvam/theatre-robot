"""Pendant « Suis-moi », le metteur en scène ne propose pas de geste : le corps le refuserait (T232)."""
from dataclasses import replace

import pytest

from didier_vision.ai.situation import SituationBoard
from theatre_contrats import corps_etat

ARRETE = replace(corps_etat.INCONNU, marche=corps_etat.ARRETE, cause=corps_etat.AUCUNE)
SUIT = replace(ARRETE, marche=corps_etat.EN_ROUTE, suit=True)


def test_aucun_geste_offert_pendant_qu_il_suit_david():
    tableau = SituationBoard()
    tableau.set_route("off")
    tableau.set_corps(ARRETE, 0.0)
    assert tableau.peut_jouer(0.0)
    tableau.set_corps(SUIT, 0.0)
    assert not tableau.peut_jouer(0.0)


def test_pendant_qu_il_suit_david_il_marche():
    """Relecture du 31/12 : le tableau disait « Tu es arrêté. » à côté de « Tu suis David »."""
    tableau = SituationBoard()
    tableau.set_route("off")
    tableau.set_corps(SUIT, 0.0)
    assert tableau.moving(0.0)
    assert tableau.perception_text(3.0) == "Personne en vue. Tu marches."
    assert tableau.perception_text(3.1) == "Personne en vue. Tu es arrêté."      # corps muet : plus cru
    tableau.set_corps(replace(SUIT, marche=corps_etat.EMPECHE, cause=corps_etat.CORPS_SUR_ZONE), 0.0)
    assert not tableau.moving(0.0)
    tableau.set_corps(ARRETE, 0.0)
    assert not tableau.moving(0.0)


@pytest.mark.parametrize("cause, moving, phrase", [
    (corps_etat.CORPS_SUR_ZONE, False, "Tu es arrêté."), (corps_etat.CORPS_SUR_ATTENTE, False, "Tu es arrêté."),
    (corps_etat.CORPS_SUR_COINCE, False, "Tu es arrêté."), (corps_etat.CORPS_SUR_VERROU, False, "Tu es arrêté."),
    (corps_etat.AUCUNE, True, "Tu marches.")])
def test_retenu_devant_quelqu_un_il_ne_marche_pas_et_peut_parler(cause, moving, phrase):
    """T285, séance du 30/12 : route « on », vitesse gardée, il se croyait en marche, donc muet. AUCUNE : corps INCONNU."""
    tableau = SituationBoard()
    tableau.set_route("on")
    tableau.set_speed(0.5)
    tableau.set_corps(replace(ARRETE, marche=corps_etat.EMPECHE, cause=cause), 0.0)
    for t in (0.0, 3.0):
        assert tableau.moving(t) is moving
        assert tableau.moving(t, retenu_compte=False)    # sans ordre à la voix : la voie peut se libérer
        assert tableau.perception_text(t) == "Personne en vue. " + phrase
    assert tableau.moving(3.1)                       # corps muet : la route fait foi
    assert tableau.perception_text(3.1) == "Personne en vue. Tu marches."

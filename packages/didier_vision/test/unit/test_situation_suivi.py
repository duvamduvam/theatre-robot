"""Pendant « Suis-moi », le metteur en scène ne propose pas de geste : le corps le refuserait (T232)."""
from dataclasses import replace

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
    assert tableau.moving()
    assert tableau.perception_text(3.0) == "Personne en vue. Tu marches."
    assert tableau.perception_text(3.1) == "Personne en vue. Tu es arrêté."      # corps muet : plus cru
    tableau.set_corps(replace(SUIT, marche=corps_etat.EMPECHE, cause=corps_etat.CORPS_SUR_ZONE), 0.0)
    assert not tableau.moving()
    tableau.set_corps(ARRETE, 0.0)
    assert not tableau.moving()

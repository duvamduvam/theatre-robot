"""Pendant « Suis-moi », le metteur en scène ne propose pas de geste : le corps le refuserait (T232)."""
from dataclasses import replace

from didier_vision.ai.situation import SituationBoard
from theatre_contrats import corps_etat

ARRETE = replace(corps_etat.INCONNU, marche=corps_etat.ARRETE, cause=corps_etat.AUCUNE)


def test_aucun_geste_offert_pendant_qu_il_suit_david():
    tableau = SituationBoard()
    tableau.set_route("off")
    tableau.set_corps(ARRETE, 0.0)
    assert tableau.peut_jouer(0.0)
    tableau.set_corps(replace(ARRETE, marche=corps_etat.EN_ROUTE), 0.0)
    assert not tableau.peut_jouer(0.0)

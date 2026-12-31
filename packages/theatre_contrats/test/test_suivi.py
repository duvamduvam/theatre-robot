"""Lecture de `follow_state` : muet, le suiveur ne suit plus (T236)."""
from theatre_contrats import suivi


def test_il_suit_sur_un_on_de_moins_de_3_s():
    lu = suivi.Lecture()
    assert not lu.suit(0.0)
    lu.recevoir("on", 10.0)
    assert lu.suit(13.0) and not lu.suit(13.01)
    for etat in ("attente", "off", "autre"):
        lu.recevoir(etat, 20.0)
        assert not lu.suit(20.0)

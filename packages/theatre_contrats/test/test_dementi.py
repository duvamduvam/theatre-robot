"""Contrat du démenti (lot S4-g g-1, theatre_contrats.dementi) : sortie de fil GRAVÉE en littéral,
décodeur nourri de payloads hostiles (il ne lève jamais, il rend None)."""
import json

import pytest

from theatre_contrats import dementi


def test_nom_du_topic_grave_et_relatif():
    assert dementi.TOPIC == "chat_dementi"


def test_encodage_grave():
    assert dementi.encoder("j'arrive", "tu es resté arrêté", 1760000000123) == (
        '{"dit": "j\'arrive", "fait": "tu es resté arrêté", "t_ms": 1760000000123}')


def test_aller_retour():
    brut = dementi.encoder("demi-tour fait", "ton demi-tour a été abandonné", 42)
    assert dementi.decoder(brut) == dementi.Dementi("demi-tour fait", "ton demi-tour a été abandonné", 42)


def test_textes_tronques_jamais_refuses():
    assert dementi.DIT_MAX_CHARS == 200 and dementi.FAIT_MAX_CHARS == 300
    brut = dementi.encoder("d" * 500, "f" * 500, 1)
    lu = dementi.decoder(brut)
    assert (len(lu.dit), len(lu.fait)) == (200, 300)


def test_textes_rognes():
    assert dementi.decoder('{"dit": "  oui ", "fait": " non  ", "t_ms": 0}') == dementi.Dementi("oui", "non", 0)


@pytest.mark.parametrize("args", [("", "fait", 1), ("dit", "  ", 1), (None, "fait", 1), ("dit", 3, 1),
                                  ("dit", "fait", -1), ("dit", "fait", 1.5), ("dit", "fait", True),
                                  ("dit", "fait", None)])
def test_encodeur_refuse(args):
    with pytest.raises(ValueError):
        dementi.encoder(*args)


@pytest.mark.parametrize("brut", [
    None, 12, b"", "", "pas du json", "[", "null", "[]", '"texte"', "{}",
    '{"dit": "a", "fait": "b"}',                                  # t_ms absent
    '{"dit": "a", "fait": "b", "t_ms": "12"}', '{"dit": "a", "fait": "b", "t_ms": -3}',
    '{"dit": "a", "fait": "b", "t_ms": 1.5}', '{"dit": "a", "fait": "b", "t_ms": true}',
    '{"dit": "", "fait": "b", "t_ms": 1}', '{"dit": "a", "fait": "  ", "t_ms": 1}',
    '{"dit": 1, "fait": "b", "t_ms": 1}', '{"dit": "a", "fait": null, "t_ms": 1}',
    "[" * 100000,                                                  # imbrication hostile
])
def test_decodeur_illisible_rend_none(brut):
    assert dementi.decoder(brut) is None


def test_decodeur_accepte_des_octets():
    brut = json.dumps({"dit": "a", "fait": "b", "t_ms": 5}).encode()
    assert dementi.decoder(brut) == dementi.Dementi("a", "b", 5)

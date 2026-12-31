"""Contrat de la désignation à un azimut (T241) : valeurs GRAVÉES, jamais recalculées."""
import pytest

from theatre_contrats import designation


def test_message_ecrit():
    assert designation.encoder_azimut(-0.25) == '{"azimut": -0.25}'


@pytest.mark.parametrize("texte, azimut", [
    ('{"azimut": -0.25}', -0.25), ('{"azimut": 0}', 0.0), ('{"azimut": -1}', -1.0), ('{"azimut": 1.0}', 1.0)])
def test_messages_lus(texte, azimut):
    assert designation.lire_azimut(texte) == azimut


@pytest.mark.parametrize("texte", [
    "[" * 100000,                       # trop imbriqué : ValueError, jamais RecursionError
    "pas du json", "", '"on"', "0.25", "null", "[0.25]", "{}",
    '{"azimut": true}', '{"azimut": "0.25"}', '{"azimut": null}', '{"azimut": [0.25]}',
    '{"azimut": NaN}', '{"azimut": Infinity}', '{"azimut": -1e999}',
    '{"azimut": 1.001}', '{"azimut": -1.001}',
    '{"x": 0.25}', '{"azimut": 0.25, "x": 1}',
])
def test_messages_refuses(texte):
    with pytest.raises(ValueError):
        designation.lire_azimut(texte)

"""Contrat de `vision/personnes` (T282). Valeurs gravées."""
import json

import pytest

from theatre_contrats import personnes
from theatre_contrats.personnes import Boite


def test_aller_retour_les_plus_grandes_d_abord():
    petites = [Boite(0.0, 0.5, 0.1, 0.9)] * 8
    texte = personnes.encoder(petites + [Boite(-0.25, 0.9, 0.8, 0.7)], 120.7, "gazebo")
    boites, age, source = personnes.lire(texte)
    assert (len(boites), boites[0], age, source) == (8, Boite(-0.25, 0.9, 0.8, 0.7), 0.12, "gazebo")


@pytest.mark.parametrize("texte", ["", "pas du json", "[]", '{"source": "gazebo", "age_ms": 0}', '{"age_ms": 0, "boites": []}',
                                   '{"source": "gazebo", "age_ms": -1, "boites": []}', '{"source": "gazebo", "age_ms": NaN, "boites": []}',
                                   '{"source": "gazebo", "boites": []}'])
def test_enveloppe_fausse_refusee(texte):
    with pytest.raises(ValueError):
        personnes.lire(texte)


@pytest.mark.parametrize("boite", [None, [], [0, 0, 0], [1.1, 0.5, 0.5, 0.5], [0, 1.1, 0.5, 0.5], [0, 0.5, -0.1, 0.5],
                                   [0, 0.5, 0.5, "1"], [0, 0.5, float("nan"), 0.5], [True, 0.5, 0.5, 0.5], [0, 10 ** 400, 0.5, 0.5]])
def test_une_boite_illisible_est_sautee_seule(boite):
    texte = json.dumps({"source": "gazebo", "age_ms": 0, "boites": [boite, [0, 0.5, 0.5, 0.5]]})
    assert personnes.lire(texte)[0] == [Boite(0, 0.5, 0.5, 0.5)]

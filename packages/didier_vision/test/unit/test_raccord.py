"""didier_vision.ai.raccord — contrôles déterministes du texte (lot « texte raccord », 18/11).

Phrases GRAVÉES : celles de la séance du 18/11 21:35 (la lettre sur le banc) et des variantes
voisines ; chaque motif a au moins un exemple qui le prend, et les négations qui ne doivent PAS s'y
prendre. Un motif retiré ou affaibli fait rougir sa ligne (paramétrage = un cas par phrase).
"""
import pytest

from didier_vision.ai import raccord


def test_aplatir():
    assert raccord.aplatir("  Je l’aperçois,   LÀ-BAS ! ") == "je l'apercois, la-bas !"
    assert raccord.aplatir(None) == ""


@pytest.mark.parametrize("direction, geste", [
    # Les directions de la séance du 18/11 21:35.
    ("Didier cherche la lettre sur le banc.", "cherche"),
    ("Didier lit l'enveloppe à voix haute.", "lit"),
    ("Qu'il aille voir le banc.", "aille voir"),
    ("Va voir le banc et raconte.", "va voir"),
    ("Didier va vers la flaque.", "va vers"),
    ("Il ouvre l'enveloppe avec emphase.", "ouvre"),
    ("Didier prend la lettre et la montre.", "prend la lettre"),
    ("Il ramasse le papier.", "ramasse"),
    ("Il fouille sous le banc.", "fouille"),
    ("Qu'il fasse le tour de la grue.", "fasse le tour"),
    ("Didier fait le tour du banc.", "fait le tour"),
    ("Didier rejoint David près des anneaux.", "rejoint"),
    ("Il avance vers le pigeon.", "avance vers"),
])
def test_geste_impossible(direction, geste):
    assert raccord.geste_impossible(direction) == geste


@pytest.mark.parametrize("direction", [
    "Didier s'émerveille de la lettre imaginaire et demande à David ce qu'elle dit.",
    "Il regarde le banc de loin et s'étonne.",
    "Il salue la passante et lui demande si ça va.",
    "Didier danse sur place, ravi.",
    "Il s'approche du passant pour lui parler.",    # « approche » : mot-clé du sélecteur, permis
    "Didier demande comment va le pigeon.",
    "Il rêve de dormir dans un lit de boulons.",
    "Il fait avancer l'histoire en posant une question.",
])
def test_direction_jouable(direction):
    assert raccord.geste_impossible(direction) is None

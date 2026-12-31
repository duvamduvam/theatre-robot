"""Les lubies du soir : tirées au sort parmi celles de l'IA, et jamais un Didier muet à cause d'elles."""
import json

from didier_vision.ai.lubies import Lubies


def test_trois_lubies_tirees_se_relaient():
    lubies = Lubies(tirer=lambda liste, n: liste[-n:])
    lubies.inventer(lambda consigne: "Voici :\n" + json.dumps(["A", "B", "C", "D", "E"]), "Un naïf.")
    dites = [r[-1] for r in (lubies.rappel() for _ in range(64)) if r]
    assert "".join(dites) == "CCCCDDDDEEEECCCC"


def test_la_personnalite_est_dans_la_consigne():
    recues = []
    Lubies().inventer(lambda consigne: recues.append(consigne) or "[]", "Un bougon qui râle.")
    assert "Un bougon qui râle." in recues[0]


def test_panne_ou_reponse_illisible_pas_de_lubie():
    def panne(consigne):
        raise TimeoutError
    for demander in (panne, lambda c: "désolé", lambda c: '["coupé', lambda c: None, lambda c: "[1, null]"):
        lubies = Lubies()
        lubies.inventer(demander, "x")
        assert [lubies.rappel() for _ in range(8)] == [None] * 8

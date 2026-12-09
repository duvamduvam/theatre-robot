"""Aller-retour bouche -> sélecteur -> bouche par le VRAI chemin (seconde relecture Fable de S4-a).

POURQUOI : la bouche n'accepte comme résultat d'un geste que la réponse dont `demande` est ÉGALE à
la demande qu'elle a publiée (ConversationEngine.note_reponse_corps, correction C3). Les tests de
la bouche (didier_vision test_bouche_outils.py) renvoient le même objet Python : une normalisation
de la demande par le sélecteur (un champ ajouté, retiré, retypé) ne s'y verrait pas, et Didier
dirait « ton corps n'a pas répondu » à chaque geste. Ici la demande fait le trajet de la prod :
json.dumps (chat_node._publish_move) -> stringtime.decode_or_raw (jeu_node._json) ->
Selecteur.sur_chat_move_bouche -> json.dumps (jeu_node, chat_move_reply) -> stringtime.loads
(chat_node._on_move_reply, source « jeu ») -> note_reponse_corps. Les deux nodes ROS eux-mêmes ne
sont pas joués (sans ROS) : seuls leurs codecs, qui sont ceux-là.

Placé dans didier_jeu (venv racine) : le moteur de conversation s'y importe, le sélecteur ne
s'importe pas dans le venv de vision (py_trees absent).

Mutation vérifiée (doit rougir) : reponse_bouche qui renvoie la demande sans son « origine ».
"""
import json
import os
import sys

import pytest

from conftest import MONO, fabriquer

sys.path.insert(0, os.path.join(MONO, "packages", "didier_vision"))

from didier_vision.ai import conversation as conv  # noqa: E402
from didier_vision.ai import outils  # noqa: E402
from didier_vision.ai.conversation import ConversationEngine  # noqa: E402
from theatre_contrats import stringtime  # noqa: E402


class _Tour:
    def __init__(self, reponses):
        self._reponses, self.resultats = reponses, []

    def reponse(self):
        yield from (self._reponses.pop(0) if self._reponses else [])

    def resultat(self, phrase):
        self.resultats.append(phrase)

    def clore(self):
        pass


class _Brain:
    def __init__(self, *reponses):
        self._reponses, self.tours = list(reponses), []

    def tour(self, texte, **kwargs):
        self.tours.append(_Tour(self._reponses))
        return self.tours[-1]


class _Muet:
    sample_rate = 16000

    def start(self):
        pass

    stop = drain = interrupt = start

    def play(self, pcm, rate):
        pass

    def synthesize(self, texte):
        return b"", 22050


@pytest.mark.parametrize("geste, publie, phrase", [
    (outils.Geste("avancer", {"metres": 2}), {"cmd": "avancer", "metres": 2, "origine": "david", "n": 1},
     "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."),
    (outils.Geste("regarder", {"cible": "droite"}), {"cmd": "pause", "origine": "david", "cote": "droite", "n": 1},
     "Fait : tu t'arrêtes un instant et tu tournes la tête ; ta caméra est sur ton buste, tu n'en vois pas plus. Ta route reprendra d'elle-même."),
])
def test_la_reponse_du_selecteur_est_le_resultat_du_geste(monkeypatch, geste, publie, phrase):
    monkeypatch.setattr(conv, "ATTENTE_CORPS_S", 0.05)   # un raté se verrait en SANS_REPONSE
    sel = fabriquer()
    brain = _Brain([geste], [outils.Dire("Bon."), outils.DireFini({"emotion": "neutral", "texte": "Bon."})])
    publies, reponses = [], []
    moteur = None

    def on_move(demande):                                # chat_node._publish_move
        brut = json.dumps(demande)
        publies.append(json.loads(brut))
        sel.sur_chat_move_bouche(stringtime.decode_or_raw(brut.strip()), 1.0)   # jeu_node._json
        for sortie in sel.vider_sorties():
            if sortie[0] == "chat_move_reply":           # jeu_node -> chat_node._on_move_reply
                payload = stringtime.loads(json.dumps(sortie[1], ensure_ascii=False))
                if payload.get("source") == "jeu":
                    reponses.append(moteur.note_reponse_corps(payload))

    moteur = ConversationEngine(numero_depart=0,   # T108 : premier « n » = 1 (la prod part de l'horloge)
        mic=_Muet(), vad=None, stt=None, brain=brain, tts=_Muet(), player=_Muet(),
        publish=lambda msg: None, on_move=on_move)
    moteur._speak_reply("Vas-y.")
    assert publies == [publie]
    assert reponses == [True]
    assert brain.tours[0].resultats == [phrase]

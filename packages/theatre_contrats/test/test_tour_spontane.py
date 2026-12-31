"""Contrat de `chat_prompt` (theatre_contrats.tour_spontane) : payloads GRAVÉS."""
from theatre_contrats import tour_spontane


def test_payloads_graves():
    assert tour_spontane.TOPIC == "chat_prompt"
    assert tour_spontane.DIRECTION_MAX_CHARS == 600
    assert tour_spontane.encoder("Relance.", "silence") == '{"direction": "Relance.", "raison": "silence"}'
    assert tour_spontane.encoder("Tu râles.", "bug joué", "tic") == (
        '{"direction": "Tu râles.", "raison": "bug joué", "bug": "tic"}')
    assert tour_spontane.encoder("Il s'appelle Titan.", "demande", due=True) == (
        '{"direction": "Il s\'appelle Titan.", "raison": "demande", "due": true}')
    assert tour_spontane.encoder("x" * 601) == '{"direction": "' + "x" * 600 + '", "raison": ""}'

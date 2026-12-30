"""La forme de rehearsal/chat_move et de ses réponses (L5-2b, D4, ex-didier_rehearsal.contracts),
gravée en dur : la bouche (didier_vision) écrit ces chaînes en littéral, le régisseur et le
sélecteur les lisent ici. Les égalités avec la bouche restent gravées côté cœur
(test_rehearsal_contract.py, test_director_gestes.py, test_director_tour.py)."""
import pytest
from theatre_contrats import chat_move as cm


def test_origines_et_marche_gravees():
    assert (cm.CHAT_MOVE_ORIGINE_DAVID, cm.CHAT_MOVE_ORIGINE_DIDIER) == ("david", "didier")
    assert cm.CHAT_MOVE_ORIGINES == ("david", "didier")
    assert cm.CHAT_MOVE_MARCHE == ("stop", "go", "pause")
    assert cm.CHAT_MOVE_PAUSE_OBJET == "objet"
    # S4-b : le côté du regard (le sélecteur est son seul auteur) et le numéro de demande (T105).
    assert cm.CHAT_MOVE_PAUSE_COTE == "cote"
    assert cm.CHAT_MOVE_PAUSE_COTES == ("gauche", "droite", "devant", "personne")
    assert cm.CHAT_MOVE_NUMERO == "n"


def test_gestes_graves():
    assert (cm.CHAT_MOVE_GOTO_CMD, cm.CHAT_MOVE_TURN_CMD, cm.CHAT_MOVE_FORWARD_CMD, cm.CHAT_MOVE_TOUR_CMD,
            cm.CHAT_MOVE_TURN_TO_CMD) == ("aller_voir", "tourner", "avancer", "tour_de", "tourner_vers")


def test_halte_gravee():
    assert cm.CHAT_MOVE_HALTE_CMD == "halte" and cm.CHAT_MOVE_REPLY_HALTE_REFUSEE == "halte_refusee"
    assert cm.CHAT_MOVE_REPLY_HALTE_RAISONS == ("origine", "route_off_par_david", "arret_pose", "pas_en_route",
                                                "manoeuvre")
    # Ni une marche (un relais la transmettrait), ni sans origine : lue « david », le régisseur la refuse.
    assert cm.CHAT_MOVE_HALTE_CMD not in cm.CHAT_MOVE_MARCHE
    assert cm.lire_chat_move({"cmd": "halte"}) == ({"cmd": "halte"}, "david")


def test_reponses_gravees():
    assert (cm.CHAT_MOVE_REPLY_ACCEPTED, cm.CHAT_MOVE_REPLY_DROPPED, cm.CHAT_MOVE_REPLY_NO_REPLY,
            cm.CHAT_MOVE_REPLY_CORPS_INDISPONIBLE) == ("accepted", "dropped", "no_reply", "corps_indisponible")
    assert cm.CHAT_MOVE_REPLY_JEU_REASONS == ("arrete", "sans_superviseur", "pas_retenu", "degrade", "pas_ici",
                                              "hors_atteinte", "corps_sur", "corps_sur_zone",
                                              "corps_sur_attente", "corps_sur_coince", "sequence",
                                              "personne_absente")
    assert cm.CHAT_MOVE_REPLY_GESTE == "geste"
    assert cm.CHAT_MOVE_REPLY_VERROUS == ("console", "route", "voix")


def test_lecture_marche_normalisee_et_origine():
    # Casse et espaces normalisés (sens sûr : « STOP » est un stop), origine lue telle quelle.
    assert cm.lire_chat_move({"cmd": " STOP", "origine": "didier"}) == ("stop", "didier")
    assert cm.lire_chat_move({"cmd": "go", "origine": "david"}) == ("go", "david")
    # Anciennes formes : chaîne nue ou objet sans origine -> « david ».
    assert cm.lire_chat_move("Pause ") == ("pause", "david")
    assert cm.lire_chat_move({"cmd": "stop"}) == ("stop", "david")
    # Origine hors contrat -> None (au consommateur de trancher).
    assert cm.lire_chat_move({"cmd": "stop", "origine": "inconnu"}) == ("stop", None)


def test_lecture_geste_rendu_tel_quel():
    geste = {"cmd": "aller_voir", "objet": "banc", "origine": "didier"}
    demande, origine = cm.lire_chat_move(geste)
    assert demande is geste and origine == "didier"
    # Valeur ni marche ni objet : rendue elle-même (invalide), origine « david ».
    assert cm.lire_chat_move("recule") == ("recule", "david")
    assert cm.lire_chat_move(7) == (7, "david")


def test_l_heure_dite_est_gravee():
    """T207 : clé, unité (ns du middleware -> secondes) ; tout ce qui est illisible vaut « inconnue », sans lever."""
    assert cm.CHAT_MOVE_DIT_A == "dit_a"
    d = cm.dates({"source_timestamp": 1700000000250000000, "received_timestamp": 1700000000500000000})
    assert (d.emis, d.arrive, d.dit) == (1700000000.25, 1700000000.5, 1700000000.25)
    # Émetteur en avance : jamais dit après son arrivée.
    assert cm.dates({"source_timestamp": 1700000060000000000, "received_timestamp": 1700000000500000000}).dit == 1700000000.5
    assert cm.dates({"received_timestamp": 1700000000500000000}) == (None, 1700000000.5)
    for info in ({}, {"received_timestamp": 0}, {"source_timestamp": 0}, {"source_timestamp": None}, None):
        assert cm.dates(info) == (None, None) and cm.dates(info).dit is None
    assert cm.lire_dit_a({"cmd": "go", "origine": "david", "dit_a": 1700000000.25}) == 1700000000.25
    for v in (None, True, "1700000000.25", 0, -1.0, float("nan"), float("inf"), 10 ** 400, [1.0]):
        assert cm.lire_dit_a({"cmd": "go", "dit_a": v}) is None
    assert cm.lire_dit_a({"cmd": "go"}) is None and cm.lire_dit_a("go") is None
    # La marche se lit comme avant.
    assert cm.lire_chat_move({"cmd": "go", "origine": "david", "dit_a": 1.0}) == ("go", "david")


@pytest.mark.parametrize("ordre, arret, attendu", [
    ((99.0, 10.0), (11.0, 10.5), True), ((1.0, 11.0), (10.5, 10.5), False),     # l'arrivée, quelle que soit l'autre horloge
    ((9.0, 20.05), (10.0, 20.0), True), ((11.0, 20.05), (10.0, 20.0), False),   # réveillés ensemble : l'émission
    ((None, 20.05), (10.0, 20.0), False), ((9.0, None), (10.0, 20.0), False), ((9.0, 8.0), (10.0, None), False)])
def test_un_ordre_dit_avant_un_arret_lu_sur_un_autre_topic(ordre, arret, attendu):
    assert cm.Dates(*ordre).avant(cm.Dates(*arret)) is attendu

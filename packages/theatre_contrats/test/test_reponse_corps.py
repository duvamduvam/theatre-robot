"""La réponse du corps en clair (lot S4-a, 08/12) : le résultat de l'outil que la bouche lit avant
de parler (étude etude-s4-regisseur-bouche.md §4.2). Phrases gravées en dur."""
import pytest

from theatre_contrats import reponse_corps as rc


@pytest.mark.parametrize("cmd, reponse, phrase", [
    ("aller_voir", {"effect": "accepted"}, "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."),
    ("avancer", {"effect": "accepted"}, "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."),
    ("pause", {"effect": "accepted"},
     "Fait : tu t'arrêtes un instant et tu tournes la tête ; ta caméra est sur ton buste, tu n'en vois pas plus. Ta route reprendra d'elle-même."),
    ("go", {"effect": "accepted"}, "Parti : tu reprends ta route."),
    # S4-d suite (séance du 09/12 : « le banc est trop loin ») : un objet lointain, il y va par étapes.
    ("aller_voir", {"effect": "accepted", "par_etapes": True, "distance_m": 22.3},
     "Ton corps est parti : c'est loin, il y va par étapes et s'arrête en route pour voir où il en est. "
     "Ce n'est pas fait : tu sauras la suite."),
    ("aller_voir", {"effect": "accepted", "par_etapes": 1}, "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."),
    # T95 (S4-b) : la pause vers un objet derrière lui est devenue un pivot, pas fini.
    ("pause", {"effect": "accepted", "geste": {"cmd": "tourner_vers", "objet": "grue"}},
     "Parti : ton corps pivote pour lui faire face ; ta caméra, sur ton buste, le verra à la fin. Ce n'est pas fait : tu sauras la suite."),
    ("pause", {"effect": "dropped", "reason": "sequence"},
     "Refusé : une séquence de spectacle joue et tient ta tête : tu ne peux pas regarder ailleurs."),
    ("pause", {"effect": "dropped", "reason": "personne_absente"}, "Refusé : tu ne vois personne devant toi."),
    ("tourner_vers", {"effect": "deja_face"}, "Fait : tu lui fais déjà face : rien n'a bougé, et c'est normal."),
    # Jamais « accepté » par défaut : sans nouvelle, la bouche doute.
    ("aller_voir", None, "Ton corps n'a pas répondu : tu ne sais pas s'il a bougé."),
    # Refus : `reason` d'abord (code du sélecteur, sous-raison du régisseur), puis `effect`.
    ("avancer", {"effect": "dropped", "reason": "corps_sur_zone"},
     "Refusé : quelque chose est trop près devant toi : tu ne peux pas avancer, mais tu peux te tourner."),
    ("tour_de", {"effect": "no_tour", "reason": None}, "Refusé : il n'y a pas la place d'en faire le tour."),
    ("pause", {"effect": "unknown", "reason": None}, "Refusé : tu ne connais pas d'objet de ce nom ici."),
    ("avancer", {"effect": "invalid", "reason": "recul"}, "Refusé : tu ne sais pas reculer."),
    ("aller_voir", {"effect": "corps_indisponible", "reason": None},
     "Refusé : ton corps redémarre : il ne peut pas bouger pour l'instant."),
    ("aller_voir", {"effect": "dropped", "reason": "raison_de_demain"},
     "Refusé : ton corps a refusé, pour une raison que tu ne connais pas."),
])
def test_resultat_grave(cmd, reponse, phrase):
    assert rc.resultat(cmd, reponse) == phrase


def test_les_refus_du_contrat_ont_tous_une_phrase():
    """Chaque code de refus du sélecteur (chat_move) se dit en clair."""
    from theatre_contrats.chat_move import CHAT_MOVE_REPLY_JEU_REASONS
    sans = [r for r in CHAT_MOVE_REPLY_JEU_REASONS if r not in rc.REFUS_PHRASES
            and r not in ("pas_retenu", "degrade")]
    assert sans == []


def test_non_envoye_grave():
    # T106 (S4-b) : ce que l'historique garde d'un geste que la bouche n'a pas publié.
    assert rc.NON_ENVOYE == "Rien n'est parti : ce geste n'a pas été envoyé à ton corps."


def test_arret_grave():
    assert rc.ARRETE == "Fait : tu t'arrêtes."


def test_t166_objet_en_travers_nomme():
    assert rc.raison({"effect": "obstacle", "obstacle": "table_basse"}) == (
        "« table basse » est en travers du chemin, et tu ne sais pas contourner")
    # T199 : à 5 m et plus, il est dit plus loin, avec ses mètres ; en deçà ou illisible, comme avant.
    loin = {"effect": "obstacle", "obstacle": "velo_cadenas"}
    assert rc.raison(dict(loin, obstacle_m=14.6)) == (
        "« velo cadenas » est sur le trajet, plus loin, à environ 15 m, sans doute hors de ta vue, et tu ne sais pas "
        "contourner")
    for m in (4.9, None, "loin", True):
        assert rc.raison(dict(loin, obstacle_m=m)) == "« velo cadenas » est en travers du chemin, et tu ne sais pas contourner"
    assert rc.raison({"effect": "obstacle"}) == "quelque chose est en travers du chemin, et tu ne sais pas contourner"

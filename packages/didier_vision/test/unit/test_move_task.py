"""Tests de didier_vision/ai/move_task.py (lot M4, 01/11, dadou_robot_ros/docs/
spec-aller-voir.md §9.1) — tâche en cours : ouverture, continuation, budget
8 gestes / 180 s, fin d'un autre geste ignorée, défaut SÛR des raisons inconnues
(dites une fois puis tâche close, lot S4-b). Depuis S4-b (T91) la fin d'un geste est
lue dans corps/etat (corps_etat.Geste), plus dans route_goto_result.
Horloge injectée (`now`) : tout se joue à la seconde près, sans ROS. Les
textes de continuation (`fait` = fin du geste, `consigne`) sont GRAVÉS en dur (jamais recalculés
avec la fonction testée). T135 : la fin d'un geste est dite par le contrat (corps_etat.phrase_geste)."""
import pytest

from didier_vision.ai import move_task as move_task_module
from didier_vision.ai.move_task import CLOSE_FAILED_DIT, EARLY_REPLY_S, MoveTask
from theatre_contrats import corps_etat
from theatre_contrats.corps_etat import Geste

DEMANDE = "fais le tour de la place"
T0 = 100.0


TOUR_POUBELLE = {"cmd": "tour_de", "objet": "poubelle_tri", "sens": "gauche"}
AVANCER_3 = {"cmd": "avancer", "metres": 3}


# Consignes gravées (T135) : arrivée ; abandon ou refus qui poursuit ; abandon ou refus qui ferme.
def _tail_arrivee(demande=DEMANDE):
    return (f"Ta tâche, demandée par David : « {demande} ». Si elle n'est pas finie, fais le geste suivant. Si elle est finie, tout "
            "le monde l'a vu : ne l'annonce pas. Avec `dire` seul, une phrase courte à la personne, ou sur ce que tu vois vraiment.")


def _tail_echec(demande=DEMANDE):
    return (f"Ta tâche, demandée par David : « {demande} ». Dis-le en personnage, en une phrase : ne "
            "prétends JAMAIS l'avoir fait. Ne redemande pas ce geste-là ; si un autre geste sert la tâche, "
            "fais-le, sinon dis que tu ne peux pas, avec `dire` seul.")


def _tail_ferme(demande=DEMANDE):
    return (f"Ta tâche, demandée par David : « {demande} », s'arrête là. Dis-le en personnage, en une "
            "phrase : ne prétends JAMAIS l'avoir fait ; réponds avec `dire` seul.")


def _arrive(travelled=12.6, demande=TOUR_POUBELLE):
    """La fin d'un geste ARRIVÉ telle que corps/etat la porte (sélecteur, S4-b)."""
    return Geste(demande, "arrive", None, travelled)


def _abort(reason, travelled=0.4, demande=AVANCER_3):
    return Geste(demande, "abandonne", reason, travelled)


def _tache_ouverte(now=T0):
    task = MoveTask()
    task.gesture_emitted(DEMANDE, False, now)
    return task


def test_budget_grave():
    assert move_task_module.TASK_MAX_STEPS == 8
    assert move_task_module.TASK_MAX_S == 180.0


# --- Ouverture / continuation ------------------------------------------------

def test_sans_tache_aucune_continuation():
    task = MoveTask()
    assert task.on_fin_geste(_arrive(), T0) is None
    assert task.pop_suite() is None
    assert task.steps == 0


def test_tour_humain_ouvre_une_tache_et_l_arrivee_rend_la_continuation():
    task = _tache_ouverte()
    assert task.is_open() and task.steps == 1
    suite = task.on_fin_geste(_arrive(), T0 + 30)
    assert suite == move_task_module.Suite(
        "Ton dernier geste (faire le tour de « poubelle tri ») est fini : tu es arrivé après 12,6 m.",
        _tail_arrivee(), False)
    # Rangée dans l'emplacement, consommée une seule fois.
    assert task.pop_suite() == suite
    assert task.pop_suite() is None


def test_distance_illisible_ne_se_dit_pas():
    task = _tache_ouverte()
    assert task.on_fin_geste(_arrive(travelled=None), T0).fait == (
        "Ton dernier geste (faire le tour de « poubelle tri ») est fini : tu es arrivé.")


@pytest.mark.parametrize("reason, clair", [
    ("timeout", "il a duré trop longtemps"),
    ("stalled", "tu étais bloqué"),
    ("off_track", "tu étais sorti de ta route"),
    ("max_travel", "tu as fait trop de chemin sans arriver"),
    ("too_far", "c'est trop loin"),
])
def test_interruption_par_une_borne_poursuit_comme_un_echec_avec_la_raison_du_contrat(reason, clair):
    task = _tache_ouverte()
    suite = task.on_fin_geste(_abort(reason), T0 + 1)
    assert suite == move_task_module.Suite(
        f"Ton dernier geste (avancer de 3,0 m) a été abandonné après 0,4 m : {clair}.", _tail_echec(), True)
    assert task.is_open()
    assert task.pop_suite() == suite
    # Le dernier geste a échoué : une réplique sans geste ferme « échec », jamais « fini ».
    assert task.close_without_gesture() == "échec : geste refusé ou abandonné"


def test_continuation_compte_les_gestes_de_la_meme_tache():
    task = _tache_ouverte()
    task.on_fin_geste(_arrive(), T0 + 1)
    task.gesture_emitted("texte ignoré en continuation", True, T0 + 2)
    assert task.steps == 2
    # La demande d'origine reste celle de David.
    assert "« fais le tour de la place »" in task.on_fin_geste(_arrive(), T0 + 3).consigne


def test_nouveau_tour_humain_remplace_la_tache():
    task = _tache_ouverte()
    task.on_fin_geste(_arrive(), T0 + 1)
    task.gesture_emitted("va voir les anneaux", False, T0 + 2)
    assert task.steps == 1
    assert task.pop_suite() is None     # l'ancienne continuation tombe
    assert "« va voir les anneaux »" in task.on_fin_geste(_arrive(), T0 + 3).consigne


def test_continuation_sans_tache_ne_rouvre_rien():
    task = MoveTask()
    task.gesture_emitted("", True, T0)
    assert not task.is_open()
    assert task.on_fin_geste(_arrive(), T0) is None


def test_issue_sans_geste_en_vol_ignoree():
    # Continuation déjà rendue, aucun nouveau geste : une seconde issue
    # (doublon, geste d'avant) ne relance rien.
    task = _tache_ouverte()
    assert task.on_fin_geste(_arrive(), T0 + 1) is not None
    task.pop_suite()
    assert task.on_fin_geste(_arrive(), T0 + 2) is None
    assert task.is_open()


# --- La fin d'un AUTRE geste ----------------------------------------------------------

def test_fin_d_un_autre_geste_ignoree_la_tache_attend_la_sienne():
    task = MoveTask()
    task.gesture_emitted(DEMANDE, False, T0, gesture=dict(TOUR_POUBELLE, n=2))
    # Même demande, autre numéro (T105) : un geste antérieur identique ; puis un en cours, un refusé.
    for autre in (_arrive(demande=dict(TOUR_POUBELLE, n=1)), Geste(dict(TOUR_POUBELLE, n=2), "en_cours"),
                  Geste(dict(TOUR_POUBELLE, n=2), "refuse", "arrete", 0.0), None):
        assert task.on_fin_geste(autre, T0 + 1) is None
    assert task.is_open() and task.pop_suite() is None
    assert task.on_fin_geste(_arrive(demande=dict(TOUR_POUBELLE, n=2)), T0 + 2) is not None


# --- Défaut SÛR : un abandon d'une raison qui ne poursuit pas est DIT une fois (S4-b) ----

@pytest.mark.parametrize("raison, clair", [
    ("annule", "on t'a arrêté en route"),
    ("corps_sur", "ton corps est verrouillé par sécurité"),
    ("route_off_by_david", "David a coupé ta route"),
    ("raison_inventee_demain", "pour une raison que tu ne connais pas"),
    (None, "pour une raison que tu ne connais pas"),
])
def test_abandon_hors_bornes_dit_une_fois_puis_ferme_la_tache(raison, clair):
    task = _tache_ouverte()
    suite = task.on_fin_geste(_abort(raison), T0 + 1)
    assert suite == move_task_module.Suite(
        f"Ton dernier geste (avancer de 3,0 m) a été abandonné après 0,4 m : {clair}.", _tail_ferme(), True)
    assert not task.is_open() and task.pop_suite() == suite
    assert task.on_fin_geste(_abort(raison), T0 + 2) is None        # republié 2 s plus tard : rien
    assert task.on_fin_geste(_arrive(), T0 + 3) is None


ETAPE_BANC = {"cmd": "aller_voir", "objet": "le banc", "id": "carte/banc", "origine": "david", "n": 7}


@pytest.mark.parametrize("raison, clair", [
    ("timeout", "il a duré trop longtemps"),
    ("stalled", "tu étais bloqué"),
    ("off_track", "tu étais sorti de ta route"),
    ("max_travel", "tu as fait trop de chemin sans arriver"),
    ("too_far", "c'est trop loin"),
])
def test_etape_d_approche_abandonnee_ferme_la_tache(raison, clair):
    """Relecture Fable T115, point 1 (croisé avec le sélecteur, didier_jeu test_approche_par_etapes) :
    une ÉTAPE d'approche par étapes abandonnée par une borne de manœuvre arrive PRÉFIXÉE
    (corps_etat.raison_etape). Aucune de ces raisons ne poursuit la tâche : sans quoi le LLM
    réémettait « aller voir », ordre neuf pour le sélecteur, et la suite repartait seule."""
    task = MoveTask()
    task.gesture_emitted("rapproche-toi du banc", False, T0, ETAPE_BANC)
    code = corps_etat.raison_etape(raison)
    assert code == "etape_" + raison and code not in move_task_module.CONTINUE_REASONS
    suite = task.on_fin_geste(Geste(ETAPE_BANC, "abandonne", code, 14.0), T0 + 40)
    assert suite == move_task_module.Suite(
        f"Ton dernier geste (aller voir « le banc ») a été abandonné après 14,0 m : {clair}.",
        _tail_ferme("rapproche-toi du banc"), True)
    assert not task.is_open() and task.pop_suite() == suite


def test_abandon_sans_distance_connue():
    suite = _tache_ouverte().on_fin_geste(_abort("annule", travelled=None), T0 + 1)
    assert suite.fait == "Ton dernier geste (avancer de 3,0 m) a été abandonné : on t'a arrêté en route."


@pytest.mark.parametrize("demande, code, parcouru, fait", [
    ({"cmd": "aller_voir", "objet": "table_basse"}, "stalled", 12.5,
     "Ton dernier geste (aller voir « table basse ») a été abandonné après 12,5 m : tu étais bloqué."),
    ({"cmd": "tourner", "angle_deg": 180}, "stalled", 0.08,
     "Ton dernier geste (tourner de 180° à gauche) a été abandonné : tu étais bloqué."),
    ({"cmd": "avancer", "metres": 1}, "stalled", 0.21,
     "Ton dernier geste (avancer de 1,0 m) a été abandonné après 0,2 m : tu étais bloqué."),
])
def test_t135_abandon_stalled_dit_la_phrase_du_contrat_et_garde_la_tache_ouverte(demande, code, parcouru, fait):
    """Séances s2b : le pivot abandonné devenait « Voilà, je suis retourné ». Le `fait` est la phrase du
    contrat à l'octet ; la tâche reste ouverte, en échec (consigne des refus), et ferme « échec »."""
    task = MoveTask()
    task.gesture_emitted(DEMANDE, False, T0, demande)
    suite = task.on_fin_geste(Geste(demande, "abandonne", code, parcouru), T0 + 5)
    assert suite == move_task_module.Suite(fait, _tail_echec(), True)
    assert task.is_open()
    assert task.close_without_gesture() == "échec : geste refusé ou abandonné"


@pytest.mark.parametrize("code", ["etape_stalled", "etape_timeout"])
def test_t135_etape_abandonnee_a_zero_metre_ferme_la_tache(code):
    flaque = {"cmd": "aller_voir", "objet": "flaque", "origine": "david", "n": 3}
    task = MoveTask()
    task.gesture_emitted(DEMANDE, False, T0, flaque)
    suite = task.on_fin_geste(Geste(flaque, "abandonne", code, 0.0), T0 + 5)
    clair = {"etape_stalled": "tu étais bloqué", "etape_timeout": "il a duré trop longtemps"}[code]
    assert suite == move_task_module.Suite(
        f"Ton dernier geste (aller voir « flaque ») a été abandonné après 0,0 m : {clair}.", _tail_ferme(), True)
    assert not task.is_open()


def test_t135_aucune_continuation_ne_dit_interrompu_ni_termine():
    """Plus aucun des textes d'avant T135 : ni « s'est interrompu », ni « est terminé »."""
    for raison in sorted(move_task_module.CONTINUE_REASONS):
        suite = _tache_ouverte().on_fin_geste(_abort(raison), T0 + 1)
        assert "interrompu" not in suite.fait + suite.consigne
    suite = _tache_ouverte().on_fin_geste(_arrive(5.3), T0 + 1)
    assert "terminé" not in suite.fait + suite.consigne and suite.echec is False
    assert suite.consigne == _tail_arrivee()


# --- Budget ---------------------------------------------------------------------

def test_budget_huit_gestes():
    task = _tache_ouverte()
    for step in range(2, 9):
        assert task.on_fin_geste(_arrive(), T0 + step) is not None
        task.gesture_emitted("", True, T0 + step)
    assert task.steps == 8
    # Issue du 8e geste : budget épuisé, tâche close, rien à dire.
    assert task.on_fin_geste(_arrive(), T0 + 9) is None
    assert not task.is_open()


def test_septieme_geste_encore_dans_le_budget():
    task = _tache_ouverte()
    for step in range(2, 8):
        task.on_fin_geste(_arrive(), T0 + step)
        task.gesture_emitted("", True, T0 + step)
    assert task.steps == 7
    assert task.on_fin_geste(_arrive(), T0 + 8) is not None


def test_budget_180_s():
    task = _tache_ouverte()
    assert task.on_fin_geste(_arrive(), T0 + 179.9) is not None
    task.gesture_emitted("", True, T0 + 179.9)
    assert task.on_fin_geste(_arrive(), T0 + 180.0) is None
    assert not task.is_open()


# --- close ----------------------------------------------------------------------

def test_close_vide_l_emplacement_et_journalise(caplog):
    task = _tache_ouverte()
    task.on_fin_geste(_arrive(), T0 + 1)
    with caplog.at_level("INFO", logger="didier_vision.ai.move_task"):
        assert task.close("stop") is True
    assert task.pop_suite() is None
    assert task.steps == 0
    assert any("Tâche close (stop)" in r.message for r in caplog.records)


def test_close_sans_tache_silencieux(caplog):
    with caplog.at_level("INFO", logger="didier_vision.ai.move_task"):
        assert MoveTask().close("stop") is False
    assert caplog.records == []


# --- Geste refusé ou sans réponse (15/11, séance « fais le tour de l'éléphant ») ---
# Le régisseur refusait (no_tour) ou le sélecteur ne transmettait pas : la tâche
# restait ouverte et Didier affirmait le tour. Textes GRAVÉS en dur.

ELEPHANT = {"cmd": "tour_de", "objet": "elephant", "sens": "gauche"}
DEMANDE_ELEPHANT = "fais le tour de l'éléphant"
FAIT_NO_TOUR = (
    "Ton geste « faire le tour de elephant » n'a PAS eu lieu : impossible d'en faire le tour, il n'y a "
    "pas la place tout autour (eau, mur ou obstacle). Tu n'as pas bougé.")
ECHEC_NO_TOUR = move_task_module.Suite(FAIT_NO_TOUR, _tail_echec(DEMANDE_ELEPHANT), True)


def _reponse(effect, reason=None, demande=ELEPHANT, source="director"):
    return {"demande": demande, "effect": effect, "reason": reason, "source": source}


def _tache_elephant(now=T0):
    task = MoveTask()
    task.gesture_emitted(DEMANDE_ELEPHANT, False, now, gesture=dict(ELEPHANT))
    return task


def test_refus_no_tour_direction_d_echec_gravee():
    task = _tache_elephant()
    assert task.on_reply(_reponse("no_tour"), T0 + 0.1) == ECHEC_NO_TOUR
    assert task.pop_suite() == ECHEC_NO_TOUR
    # La tâche CONTINUE honnêtement (un autre geste peut la servir) : ouverte,
    # plus de geste en vol (une 2e réponse ne redit rien).
    assert task.is_open() and task.steps == 1
    assert task.on_reply(_reponse("no_tour"), T0 + 0.2) is None


def test_acceptation_puis_arrivee_inchangee():
    task = _tache_elephant()
    acceptee = dict(_reponse("accepted"), name="tour de elephant")    # nom de l'ORDRE parti
    assert task.on_reply(acceptee, T0 + 0.1) is None
    assert task.check_ack(T0 + 60.0) is None                  # accepté : seule l'issue le finit
    assert task.on_fin_geste(_arrive(9.4, demande=ELEPHANT), T0 + 60.0) == move_task_module.Suite(
        "Ton dernier geste (faire le tour de « elephant ») est fini : tu es arrivé après 9,4 m.",
        _tail_arrivee(DEMANDE_ELEPHANT), False)


@pytest.mark.parametrize("reponse,raison", [
    (_reponse("unknown"), "tu ne connais pas cet objet ici, tu ne le trouves pas"),
    (_reponse("no_position"), "tu ne sais pas exactement où il est"),
    (_reponse("too_far"), "c'est trop loin d'ici"),
    (_reponse("no_pose"), "tu ne sais pas où tu es en ce moment"),
    (_reponse("route_off_by_david"), "David a coupé ta route, tu ne bouges pas sans lui"),
    (_reponse("invalid", "recul"), "tu ne sais pas reculer"),
    (_reponse("invalid", "hors_bornes"), "c'est plus que ce que ton corps sait faire en un geste"),
    (_reponse("invalid", "sens"), "le sens du tour était incompréhensible"),
    (_reponse("invalid", "nouveau"), "ta demande de geste était incompréhensible"),
    # Lot S1 : trop_tot / fatigue retirés (un ordre de David n'est plus refusé pour ça) ; le
    # régisseur refuse un geste « didier » hors séance ou sous un arrêt de David.
    (_reponse("hors_seance"), "la séance n'est pas lancée, tu ne pars pas de toi-même"),
    (_reponse("dropped", "arrete", source="jeu"), "tu es arrêté jusqu'à ce qu'on te dise de repartir"),
    (_reponse("arret_de_david"), "David t'a arrêté, tu attends qu'il te relance"),
    # Régisseur, 28/11 : route_driver tué par une panne, pas encore rené.
    (_reponse("corps_indisponible"), "ton corps redémarre, il ne peut pas bouger pour l'instant"),
    (_reponse("dropped", "trop_tot", source="jeu"), "le geste n'a pas pu se faire"),   # code retiré : défaut sûr
    (_reponse("dropped", "degrade", source="jeu"), "ton corps ne répond qu'à « stop » et « go » en ce moment"),
    (_reponse("dropped", "lune", source="jeu"), "le geste n'a pas pu se faire"),
    (_reponse("no_reply", source="jeu"), "personne n'a donné suite"),
    (_reponse("inconnu_demain"), "le geste n'a pas pu se faire"),          # défaut SÛR : un échec
    (_reponse(["hostile"], {"x": 1}), "le geste n'a pas pu se faire"),
])
def test_raisons_en_clair_gravees(reponse, raison):
    suite = _tache_elephant().on_reply(reponse, T0 + 0.1)
    assert suite.fait.startswith(f"Ton geste « faire le tour de elephant » n'a PAS eu lieu : {raison}. "
                            "Tu n'as pas bougé.")


def test_reponse_d_un_autre_geste_ignoree():
    task = _tache_elephant()
    autre = {"cmd": "aller_voir", "objet": "flaque"}            # sélecteur ou console
    assert task.on_reply(_reponse("no_tour", demande=autre), T0 + 0.1) is None
    assert task.on_reply("illisible", T0 + 0.1) is None
    assert task.pop_suite() is None


def test_sans_reponse_echec_a_8_s_exactement():
    assert move_task_module.ACK_TIMEOUT_S == 8.0
    task = _tache_elephant()
    assert task.check_ack(T0 + 7.9) is None
    suite = task.check_ack(T0 + 8.0)
    assert suite.fait.startswith("Ton geste « faire le tour de elephant » n'a PAS eu lieu : personne n'a "
                            "donné suite. Tu n'as pas bougé.")
    assert task.check_ack(T0 + 20.0) is None                   # dit une seule fois


def test_reponse_arrivee_avant_la_notation_du_geste():
    """Le régisseur répond en quelques ms : la réponse peut devancer
    gesture_emitted (même thread de conversation que la publication)."""
    task = MoveTask()
    assert task.on_reply(_reponse("no_tour"), T0) is None
    task.gesture_emitted(DEMANDE_ELEPHANT, False, T0 + 0.05, gesture=dict(ELEPHANT))
    assert task.pop_suite() == ECHEC_NO_TOUR


@pytest.mark.parametrize("autre", [{"cmd": "curseur", "origine": "david"}, {"cmd": "halte", "origine": "didier"}],
                         ids=["curseur", "halte"])
def test_curseur_et_halte_n_effacent_pas_une_reponse_precoce(autre):
    """T192 : le régisseur dit le geste du curseur sur le même topic. Glissé entre la réponse et la notation du
    geste, il effaçait la réponse, et Didier disait 8 s plus tard « personne n'a donné suite »."""
    reponse = dict(_reponse("accepted", demande=autre), name=None)
    task = MoveTask()
    task.on_reply(_reponse("accepted"), T0)
    assert task.on_reply(reponse, T0 + 0.01) is None
    task.gesture_emitted(DEMANDE_ELEPHANT, False, T0 + 0.02, gesture=dict(ELEPHANT))
    assert task.check_ack(T0 + 9.0) is None and task.pop_suite() is None


def test_reponse_precoce_perimee_ou_autre_ignoree():
    assert move_task_module.EARLY_REPLY_S == 2.0
    task = MoveTask()
    task.on_reply(_reponse("no_tour"), T0)
    task.gesture_emitted(DEMANDE_ELEPHANT, False, T0 + 2.5, gesture=dict(ELEPHANT))
    assert task.pop_suite() is None
    task = MoveTask()
    task.on_reply(_reponse("no_tour", demande={"cmd": "avancer", "metres": 1}), T0)
    task.gesture_emitted(DEMANDE_ELEPHANT, False, T0 + 0.1, gesture=dict(ELEPHANT))
    assert task.pop_suite() is None


def test_refus_budget_epuise_dit_l_echec_et_ferme():
    task = _tache_elephant()
    acceptee = dict(_reponse("accepted"), name="tour de poubelle_tri")
    for k in range(2, move_task_module.TASK_MAX_STEPS + 1):     # gestes 2..8, tous arrivés
        task.on_reply(acceptee, T0 + k)
        assert task.on_fin_geste(_arrive(demande=ELEPHANT), T0 + k) is not None
        task.pop_suite()
        task.gesture_emitted(DEMANDE_ELEPHANT, True, T0 + k, gesture=dict(ELEPHANT))
    assert task.steps == 8
    assert task.on_reply(_reponse("no_tour"), T0 + 9.0) == move_task_module.Suite(
        FAIT_NO_TOUR, _tail_ferme(DEMANDE_ELEPHANT), True)
    assert not task.is_open()
    assert task.pop_suite() is not None                 # l'échec est QUAND MÊME servi


def test_close_oublie_le_geste_en_vol():
    task = _tache_elephant()
    task.close("stop")
    assert task.on_reply(_reponse("no_tour"), T0 + 0.1) is None
    assert task.check_ack(T0 + 30.0) is None
    assert task.pop_suite() is None


# --- Séance du 15/11 21:21 : l'arrivée d'un ANCIEN geste n'est jamais la fin du nouveau ---

AV_ELEPHANT = {"cmd": "aller_voir", "objet": "elephant"}
ARRIVEE_ANCIEN = Geste(AV_ELEPHANT, "arrive", None, 3.2)


def test_seance_2121_arrivee_de_l_ancien_aller_voir_jamais_terminee_pour_le_tour():
    """EXACTEMENT la séquence : aller_voir elephant accepté et en route ->
    David demande le tour (tour humain) -> tour_de émis -> l'ancien aller_voir
    arrive (« elephant », 3,2 m) -> le sélecteur répond « pas_retenu ».
    Avant : « Ton geste « elephant » est terminé (3.17 m parcourus) »."""
    task = MoveTask()
    task.gesture_emitted("va voir l'éléphant", False, T0, gesture=dict(AV_ELEPHANT))
    task.on_reply(_reponse("accepted", demande=AV_ELEPHANT) | {"name": "elephant"}, T0 + 0.01)
    task.close("tour humain")                                       # 21:21:16
    task.gesture_emitted(DEMANDE_ELEPHANT, False, T0 + 21.0, gesture=dict(ELEPHANT))   # 21:21:17
    assert task.on_fin_geste(ARRIVEE_ANCIEN, T0 + 23.0) is None        # 21:21:19 : pas la sienne
    assert task.pop_suite() is None
    suite = task.on_reply(_reponse("dropped", "pas_retenu", source="jeu"), T0 + 24.0)   # 21:21:20
    assert suite == move_task_module.Suite(
        "Ton geste « faire le tour de elephant » n'a PAS eu lieu : ton corps ne t'a pas suivi. Tu n'as pas "
        "bougé.", _tail_echec(DEMANDE_ELEPHANT), True)
    assert task.pop_suite() == suite and "terminé" not in suite.fait + suite.consigne


def test_fin_d_un_autre_geste_ignoree_apres_acceptation():
    task = _tache_elephant()
    task.on_reply(dict(_reponse("accepted"), name="tour de elephant"), T0 + 0.1)
    assert task.on_fin_geste(ARRIVEE_ANCIEN, T0 + 5.0) is None             # aller voir ≠ tour de
    assert task.on_fin_geste(_arrive(9.4, demande=ELEPHANT), T0 + 30.0).fait.startswith(
        "Ton dernier geste (faire le tour de « elephant ») est fini : tu es arrivé après 9,4 m.")


def test_pas_ici_dit_la_distance_et_le_cote():
    # Scène du 15/11 21:29 (lot O1) : « tour du banc » à 22,3 m devant, refusé (tableau des objets).
    banc = {"cmd": "tour_de", "objet": "banc", "sens": "gauche", "id": "carte/banc"}
    task = MoveTask()
    task.gesture_emitted("fais le tour du banc", False, T0, gesture=dict(banc))
    suite = task.on_reply({"demande": banc, "effect": "dropped", "reason": "pas_ici", "distance_m": 22.3,
                           "cote": "devant", "source": "jeu"}, T0 + 0.1)
    assert suite.fait.startswith("Ton geste « faire le tour de banc » n'a PAS eu lieu : il n'est pas ici : il est à "
                            "22 m devant toi, tu ne le vois pas d'où tu es. Tu n'as pas bougé.")
    sans = _tache_elephant().on_reply(_reponse("dropped", "pas_ici", source="jeu"), T0 + 0.1)
    assert sans.fait.startswith("Ton geste « faire le tour de elephant » n'a PAS eu lieu : il n'est pas ici, tu ne le "
                           "vois pas d'où tu es.")


def test_hors_atteinte_dit_la_distance():
    suite = _tache_elephant().on_reply(dict(_reponse("dropped", "hors_atteinte", source="chat"), distance_m=13.2,
                                            cote="devant"), T0 + 0.1)
    assert suite.fait.startswith("Ton geste « faire le tour de elephant » n'a PAS eu lieu : il est trop loin pour y "
                            "aller d'un seul geste (à 13 m devant toi).")
    sans = _tache_elephant().on_reply(dict(_reponse("dropped", "hors_atteinte"), cote="haut"), T0 + 0.1)
    assert "il est trop loin pour y aller d'un seul geste. Tu n'as pas bougé." in sans.fait


# --------------------------------------------------------------------------
# Lot « texte raccord » (séance du 18/11 21:35) : la continuation dit si le geste a ÉCHOUÉ, et
# une réplique sans geste ferme la tâche « échec : geste refusé ou abandonné », jamais « fini ».
# --------------------------------------------------------------------------

AV_BANC = {"cmd": "aller_voir", "objet": "banc"}
REFUS_BANC = {"demande": AV_BANC, "effect": "dropped", "reason": "pas_ici", "distance_m": 22.3,
              "cote": "devant", "source": "chat"}


def test_refus_suite_en_echec_puis_close_echec():
    task = MoveTask()
    task.gesture_emitted("il y a une lettre sur le banc", False, 0.0, gesture=dict(AV_BANC))
    assert task.on_reply(REFUS_BANC, 0.1) is not None
    suite = task.pop_suite()
    assert suite.echec is True and suite.fait.startswith("Ton geste « aller voir banc » n'a PAS eu lieu")
    assert task.pop_suite() is None
    assert task.close_without_gesture() == "échec : geste refusé ou abandonné"
    assert task.last_close == "échec : geste refusé ou abandonné" and not task.is_open()
    assert task.close_without_gesture() is None                 # plus de tâche


def test_arrivee_suite_sans_echec_puis_close_fini():
    task = MoveTask()
    task.gesture_emitted("va voir la table", False, 0.0)
    task.on_fin_geste(_arrive(4.0, demande={"cmd": "aller_voir", "objet": "table"}), 1.0)
    assert task.pop_suite().echec is False
    assert task.close_without_gesture() == "fini"


def test_geste_reussi_apres_un_echec_efface_l_echec():
    # Refus, puis un AUTRE geste de la même tâche, accepté et arrivé : la tâche finit « fini ».
    task = MoveTask()
    task.gesture_emitted("lettre", False, 0.0, gesture=dict(AV_BANC))
    task.on_reply(REFUS_BANC, 0.1)
    task.pop_suite()
    tourner = {"cmd": "tourner", "angle_deg": 10}
    task.gesture_emitted("lettre", True, 1.0, gesture=dict(tourner))
    task.on_reply({"demande": tourner, "effect": "accepted", "name": "tourner 10", "source": "director"}, 1.1)
    task.on_fin_geste(_arrive(0.0, demande=tourner), 2.0)
    assert task.pop_suite().echec is False
    assert task.close_without_gesture() == "fini"


# --- Refus déjà dit par l'appel 2 (lot « réglages de parole », 28/11) -----------------

_AV = {"cmd": "aller_voir", "objet": "banc", "origine": "david"}
_REFUS = {"demande": _AV, "effect": "dropped", "reason": "arrete", "source": "jeu"}


def _tache_en_vol():
    t = MoveTask()
    t.gesture_emitted("va voir le banc", False, 10.0, gesture=_AV)
    return t


def test_refus_deja_dit_ferme_sans_continuation():
    t = _tache_en_vol()
    t.refus_deja_dit(_REFUS, 10.1)
    assert t.on_reply(_REFUS, 10.1) is None
    assert t.pop_suite() is None and not t.is_open() and t.last_close == CLOSE_FAILED_DIT


def test_refus_deja_dit_avant_la_notation_du_geste():
    # Réponse précoce (le jeu répond avant que la bouche ait noté son geste).
    t = MoveTask()
    t.refus_deja_dit(_REFUS, 10.0)
    assert t.on_reply(_REFUS, 10.0) is None
    t.gesture_emitted("va voir le banc", False, 10.01, gesture=_AV)
    assert t.pop_suite() is None and t.last_close == CLOSE_FAILED_DIT


def test_refus_dit_pour_un_autre_geste_ou_perime_reste_une_continuation():
    autre = dict(_REFUS, demande={"cmd": "avancer", "metres": 3, "origine": "david"})
    for marque, instant in ((autre, 10.1), (_REFUS, 10.0 - EARLY_REPLY_S - 0.5)):
        t = _tache_en_vol()
        t.refus_deja_dit(marque, instant)
        suite = t.on_reply(_REFUS, 10.1)
        assert suite is not None and suite.fait.startswith("Ton geste « aller voir banc » n'a PAS eu lieu : "
                                                      "tu es arrêté jusqu'à ce qu'on te dise de repartir.")
        assert t.pop_suite().echec


# --- Lot S4-f (14/12, T118) : trajet très court, « aller voir » déjà à portée -------------------
# Séance du 14/12 : « aller voir » les Nefs arrivé après 0,24 m, Didier a dit « je suis tout contre
# le hangar ». Mutations : seuil corps_etat.PRESQUE_IMMOBILE_M ignoré, « avancer » compris, raison
# « deja_la » absente -> rougissent ci-dessous.
AV_NEFS = {"cmd": "aller_voir", "objet": "nefs", "id": "carte/nefs"}


def test_s4f_aller_voir_presque_immobile_jamais_dit_termine():
    task = MoveTask()
    task.gesture_emitted("va voir le hangar", False, T0, AV_NEFS)
    assert task.on_fin_geste(_arrive(travelled=0.2, demande=AV_NEFS), T0 + 3) == move_task_module.Suite(
        "Ton dernier geste (aller voir « nefs ») est fini : tu n'as presque pas bougé (0,2 m).",
        _tail_arrivee("va voir le hangar"), False)


@pytest.mark.parametrize("demande, travelled, tete", [
    (AV_NEFS, 0.3, "Ton dernier geste (aller voir « nefs ») est fini : tu es arrivé après 0,3 m."),
    ({"cmd": "avancer", "metres": 0.2}, 0.2, "Ton dernier geste (avancer de 0,2 m) est fini : tu es arrivé après 0,2 m."),
])
def test_s4f_trajet_normal_ou_avancer_court_reste_arrive(demande, travelled, tete):
    task = MoveTask()
    task.gesture_emitted("r", False, T0, demande)
    assert task.on_fin_geste(_arrive(travelled=travelled, demande=demande), T0 + 1).fait == tete


def test_s4f_deja_la_raison_en_clair():
    assert move_task_module.refusal_reason({"effect": "deja_la", "distance_m": 1.5}) == (
        "tu y es déjà, tu n'avais pas à bouger")


def test_s4f_bord_du_chemin_dit_tel_quel():
    """Relecture adverse B1 : arrêté au bord du chemin (couloir du tracé), l'objet encore à 2 m. Mutant :
    `reste` ignoré -> « est terminé », rougit."""
    task = MoveTask()
    task.gesture_emitted("r", False, T0, AV_NEFS)
    assert task.on_fin_geste(Geste(AV_NEFS, "arrive", None, 4.9, 2.0), T0 + 1).fait == (
        "Ton dernier geste (aller voir « nefs ») est fini : tu t'es arrêté au bord du chemin après 4,9 m, "
        "il est encore à 2,0 m.")


def test_t132_avancer_au_bord_du_chemin_dit_ce_qui_manquait_et_son_refus():
    """T132 : « avancer 1 m » raccourci après 0,3 m, `reste` = les mètres non faits (« il te manquait »,
    comme corps_etat), et le refus invalid / bord_du_chemin en clair."""
    av = {"cmd": "avancer", "metres": 1.0}
    task = MoveTask()
    task.gesture_emitted("r", False, T0, av)
    assert task.on_fin_geste(Geste(av, "arrive", None, 0.3, 0.7), T0 + 1).fait == (
        "Ton dernier geste (avancer de 1,0 m) est fini : tu t'es arrêté au bord du chemin après 0,3 m, "
        "il te manquait 0,7 m.")
    assert move_task_module.refusal_reason({"effect": "invalid", "reason": "bord_du_chemin"}) == (
        "tu es au bord du chemin : tu ne vas pas plus loin par là")


def test_t166_objet_en_travers_nomme_a_la_bouche():
    assert move_task_module.refusal_reason({"effect": "obstacle", "obstacle": "table_basse"}) == (
        "« table basse » est en travers du chemin, et tu ne sais pas contourner")


def test_suite_permise_jusqu_a_180_s_puis_la_tache_se_ferme():
    # Revue externe 6.5 : la suite rangée à 179 s attendait la voix et le LLM, et son geste partait à 201 s.
    task = MoveTask()
    task.gesture_emitted("fais le tour", False, 1000.0)
    assert task.suite_permise(1179.9) is True
    assert task.suite_permise(1180.0) is False
    assert not task.is_open() and task.last_close == "budget"

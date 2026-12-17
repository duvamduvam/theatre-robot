"""Tests de didier_vision/ai/move_task.py (lot M4, 01/11, dadou_robot_ros/docs/
spec-aller-voir.md §9.1) — tâche en cours : ouverture, continuation, budget
8 gestes / 180 s, fin d'un autre geste ignorée, défaut SÛR des raisons inconnues
(dites une fois puis tâche close, lot S4-b). Depuis S4-b (T91) la fin d'un geste est
lue dans corps/etat (corps_etat.Geste), plus dans route_goto_result.
Horloge injectée (`now`) : tout se joue à la seconde près, sans ROS. Les
textes de continuation sont GRAVÉS en dur (jamais recalculés avec la
fonction testée)."""
import pytest

from didier_vision.ai import move_task as move_task_module
from didier_vision.ai.move_task import CLOSE_FAILED_DIT, EARLY_REPLY_S, MoveTask
from theatre_contrats import corps_etat
from theatre_contrats.corps_etat import Geste

DEMANDE = "fais le tour de la place"
T0 = 100.0


TOUR_POUBELLE = {"cmd": "tour_de", "objet": "poubelle_tri", "sens": "gauche"}
AVANCER_3 = {"cmd": "avancer", "metres": 3}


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
    assert task.pop_continuation() is None
    assert task.steps == 0


def test_tour_humain_ouvre_une_tache_et_l_arrivee_rend_la_continuation():
    task = _tache_ouverte()
    assert task.is_open() and task.steps == 1
    texte = task.on_fin_geste(_arrive(), T0 + 30)
    assert texte == (
        "Ton geste « faire le tour de poubelle_tri » est terminé (12.6 m parcourus). "
        "Ta tâche, demandée par David : « fais le tour de la place ». Si elle n'est pas "
        "finie, dis où tu en es en quelques mots et fais le geste suivant ; si elle est "
        "finie, dis-le en une phrase, avec `dire` seul.")
    # Rangée dans l'emplacement, consommée une seule fois.
    assert task.pop_continuation() == texte
    assert task.pop_continuation() is None


def test_distance_entiere_et_illisible():
    task = _tache_ouverte()
    assert task.on_fin_geste(_arrive(travelled=3.0), T0).startswith(
        "Ton geste « faire le tour de poubelle_tri » est terminé (3 m parcourus). ")
    task.gesture_emitted("", True, T0)
    assert task.on_fin_geste(_arrive(travelled=None), T0).startswith(
        "Ton geste « faire le tour de poubelle_tri » est terminé (? m parcourus). ")


@pytest.mark.parametrize("reason, clair", [
    ("timeout", "trop long"),
    ("stalled", "bloqué"),
    ("off_track", "sorti de sa trajectoire"),
    ("max_travel", "trop de chemin parcouru"),
    ("too_far", "trop loin"),
])
def test_interruption_par_une_borne_poursuit_avec_la_raison_en_clair(reason, clair):
    task = _tache_ouverte()
    assert task.on_fin_geste(_abort(reason), T0 + 1) == (
        f"Ton geste « avancer de 3 m » s'est interrompu ({clair}). "
        "Ta tâche, demandée par David : « fais le tour de la place ». Si elle n'est pas "
        "finie, dis où tu en es en quelques mots et fais le geste suivant ; si elle est "
        "finie, dis-le en une phrase, avec `dire` seul.")
    assert task.is_open()


def test_continuation_compte_les_gestes_de_la_meme_tache():
    task = _tache_ouverte()
    task.on_fin_geste(_arrive(), T0 + 1)
    task.gesture_emitted("texte ignoré en continuation", True, T0 + 2)
    assert task.steps == 2
    # La demande d'origine reste celle de David.
    assert "« fais le tour de la place »" in task.on_fin_geste(_arrive(), T0 + 3)


def test_nouveau_tour_humain_remplace_la_tache():
    task = _tache_ouverte()
    task.on_fin_geste(_arrive(), T0 + 1)
    task.gesture_emitted("va voir les anneaux", False, T0 + 2)
    assert task.steps == 1
    assert task.pop_continuation() is None     # l'ancienne continuation tombe
    assert "« va voir les anneaux »" in task.on_fin_geste(_arrive(), T0 + 3)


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
    task.pop_continuation()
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
    assert task.is_open() and task.pop_continuation() is None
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
    texte = task.on_fin_geste(_abort(raison), T0 + 1)
    assert texte == (
        f"Ton geste « avancer de 3 m » a été abandonné après 0.4 m : {clair}. Ta tâche, demandée par "
        "David : « fais le tour de la place », s'arrête là. Dis-le en personnage, en une phrase : ne "
        "prétends JAMAIS l'avoir fini ; réponds avec `dire` seul.")
    assert not task.is_open() and task.pop_suite() == move_task_module.Suite(texte, True)
    assert task.on_fin_geste(_abort(raison), T0 + 2) is None        # republié 2 s plus tard : rien
    assert task.on_fin_geste(_arrive(), T0 + 3) is None


ETAPE_BANC = {"cmd": "aller_voir", "objet": "le banc", "id": "carte/banc", "origine": "david", "n": 7}


@pytest.mark.parametrize("raison", sorted(move_task_module.CONTINUE_REASONS))
def test_etape_d_approche_abandonnee_ferme_la_tache(raison):
    """Relecture Fable T115, point 1 (croisé avec le sélecteur, didier_jeu test_approche_par_etapes) :
    une ÉTAPE d'approche par étapes abandonnée par une borne de manœuvre arrive PRÉFIXÉE
    (corps_etat.raison_etape). Aucune de ces raisons ne poursuit la tâche : sans quoi le LLM
    réémettait « aller voir », ordre neuf pour le sélecteur, et la suite repartait seule."""
    task = MoveTask()
    task.gesture_emitted("rapproche-toi du banc", False, T0, ETAPE_BANC)
    code = corps_etat.raison_etape(raison)
    assert code == "etape_" + raison and code not in move_task_module.CONTINUE_REASONS
    texte = task.on_fin_geste(Geste(ETAPE_BANC, "abandonne", code, 14.0), T0 + 40)
    assert texte == (
        f"Ton geste « aller voir le banc » a été abandonné après 14 m : {corps_etat.raison_dite(raison)}. "
        "Ta tâche, demandée par David : « rapproche-toi du banc », s'arrête là. Dis-le en personnage, en une "
        "phrase : ne prétends JAMAIS l'avoir fini ; réponds avec `dire` seul.")
    assert not task.is_open() and task.pop_suite() == move_task_module.Suite(texte, True)
    # Le texte dit la raison d'origine (« tu étais bloqué »), pas « une raison inconnue ».
    assert corps_etat.raison_dite("etape_stalled") == "tu étais bloqué"


def test_abandon_sans_distance_connue():
    texte = _tache_ouverte().on_fin_geste(_abort("annule", travelled=None), T0 + 1)
    assert texte.startswith("Ton geste « avancer de 3 m » a été abandonné : on t'a arrêté en route.")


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
    assert task.pop_continuation() is None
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
ECHEC_NO_TOUR = (
    "Ton geste « faire le tour de elephant » n'a PAS eu lieu : impossible d'en faire le tour, il n'y a "
    "pas la place tout autour (eau, mur ou obstacle). Tu n'as pas bougé. Ta tâche, demandée par David : "
    "« fais le tour de l'éléphant ». Dis-le en personnage, en une phrase : ne prétends JAMAIS l'avoir "
    "fait. Ne redemande pas ce geste-là ; si un autre geste sert la tâche, fais-le, sinon dis que tu ne "
    "peux pas, avec `dire` seul.")


def _reponse(effect, reason=None, demande=ELEPHANT, source="director"):
    return {"demande": demande, "effect": effect, "reason": reason, "source": source}


def _tache_elephant(now=T0):
    task = MoveTask()
    task.gesture_emitted(DEMANDE_ELEPHANT, False, now, gesture=dict(ELEPHANT))
    return task


def test_refus_no_tour_direction_d_echec_gravee():
    task = _tache_elephant()
    assert task.on_reply(_reponse("no_tour"), T0 + 0.1) == ECHEC_NO_TOUR
    assert task.pop_continuation() == ECHEC_NO_TOUR
    # La tâche CONTINUE honnêtement (un autre geste peut la servir) : ouverte,
    # plus de geste en vol (une 2e réponse ne redit rien).
    assert task.is_open() and task.steps == 1
    assert task.on_reply(_reponse("no_tour"), T0 + 0.2) is None


def test_acceptation_puis_arrivee_inchangee():
    task = _tache_elephant()
    acceptee = dict(_reponse("accepted"), name="tour de elephant")    # nom de l'ORDRE parti
    assert task.on_reply(acceptee, T0 + 0.1) is None
    assert task.check_ack(T0 + 60.0) is None                  # accepté : seule l'issue le finit
    assert task.on_fin_geste(_arrive(9.4, demande=ELEPHANT), T0 + 60.0) == (
        "Ton geste « faire le tour de elephant » est terminé (9.4 m parcourus). Ta tâche, demandée par David : "
        "« fais le tour de l'éléphant ». Si elle n'est pas finie, dis où tu en es en quelques mots et fais "
        "le geste suivant ; si elle est finie, dis-le en une phrase, avec `dire` seul.")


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
    texte = _tache_elephant().on_reply(reponse, T0 + 0.1)
    assert texte.startswith(f"Ton geste « faire le tour de elephant » n'a PAS eu lieu : {raison}. "
                            "Tu n'as pas bougé.")


def test_reponse_d_un_autre_geste_ignoree():
    task = _tache_elephant()
    autre = {"cmd": "aller_voir", "objet": "flaque"}            # sélecteur ou console
    assert task.on_reply(_reponse("no_tour", demande=autre), T0 + 0.1) is None
    assert task.on_reply("illisible", T0 + 0.1) is None
    assert task.pop_continuation() is None


def test_sans_reponse_echec_a_8_s_exactement():
    assert move_task_module.ACK_TIMEOUT_S == 8.0
    task = _tache_elephant()
    assert task.check_ack(T0 + 7.9) is None
    texte = task.check_ack(T0 + 8.0)
    assert texte.startswith("Ton geste « faire le tour de elephant » n'a PAS eu lieu : personne n'a "
                            "donné suite. Tu n'as pas bougé.")
    assert task.check_ack(T0 + 20.0) is None                   # dit une seule fois


def test_reponse_arrivee_avant_la_notation_du_geste():
    """Le régisseur répond en quelques ms : la réponse peut devancer
    gesture_emitted (même thread de conversation que la publication)."""
    task = MoveTask()
    assert task.on_reply(_reponse("no_tour"), T0) is None
    task.gesture_emitted(DEMANDE_ELEPHANT, False, T0 + 0.05, gesture=dict(ELEPHANT))
    assert task.pop_continuation() == ECHEC_NO_TOUR


def test_reponse_precoce_perimee_ou_autre_ignoree():
    assert move_task_module.EARLY_REPLY_S == 2.0
    task = MoveTask()
    task.on_reply(_reponse("no_tour"), T0)
    task.gesture_emitted(DEMANDE_ELEPHANT, False, T0 + 2.5, gesture=dict(ELEPHANT))
    assert task.pop_continuation() is None
    task = MoveTask()
    task.on_reply(_reponse("no_tour", demande={"cmd": "avancer", "metres": 1}), T0)
    task.gesture_emitted(DEMANDE_ELEPHANT, False, T0 + 0.1, gesture=dict(ELEPHANT))
    assert task.pop_continuation() is None


def test_refus_budget_epuise_dit_l_echec_et_ferme():
    task = _tache_elephant()
    acceptee = dict(_reponse("accepted"), name="tour de poubelle_tri")
    for k in range(2, move_task_module.TASK_MAX_STEPS + 1):     # gestes 2..8, tous arrivés
        task.on_reply(acceptee, T0 + k)
        assert task.on_fin_geste(_arrive(demande=ELEPHANT), T0 + k) is not None
        task.pop_continuation()
        task.gesture_emitted(DEMANDE_ELEPHANT, True, T0 + k, gesture=dict(ELEPHANT))
    assert task.steps == 8
    assert task.on_reply(_reponse("no_tour"), T0 + 9.0) == (
        "Ton geste « faire le tour de elephant » n'a PAS eu lieu : impossible d'en faire le tour, il n'y a "
        "pas la place tout autour (eau, mur ou obstacle). Tu n'as pas bougé. Ta tâche, demandée par David : "
        "« fais le tour de l'éléphant », s'arrête là. Dis-le en personnage, en une phrase : ne prétends "
        "JAMAIS l'avoir fait ; réponds avec `dire` seul.")
    assert not task.is_open()
    assert task.pop_continuation() is not None                 # l'échec est QUAND MÊME servi


def test_close_oublie_le_geste_en_vol():
    task = _tache_elephant()
    task.close("stop")
    assert task.on_reply(_reponse("no_tour"), T0 + 0.1) is None
    assert task.check_ack(T0 + 30.0) is None
    assert task.pop_continuation() is None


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
    assert task.pop_continuation() is None
    texte = task.on_reply(_reponse("dropped", "pas_retenu", source="jeu"), T0 + 24.0)   # 21:21:20
    assert texte == (
        "Ton geste « faire le tour de elephant » n'a PAS eu lieu : ton corps ne t'a pas suivi. Tu n'as pas "
        "bougé. Ta tâche, demandée par David : « fais le tour de l'éléphant ». Dis-le en personnage, en une "
        "phrase : ne prétends JAMAIS l'avoir fait. Ne redemande pas ce geste-là ; si un autre geste sert la "
        "tâche, fais-le, sinon dis que tu ne peux pas, avec `dire` seul.")
    assert task.pop_continuation() == texte and "terminé" not in texte


def test_fin_d_un_autre_geste_ignoree_apres_acceptation():
    task = _tache_elephant()
    task.on_reply(dict(_reponse("accepted"), name="tour de elephant"), T0 + 0.1)
    assert task.on_fin_geste(ARRIVEE_ANCIEN, T0 + 5.0) is None             # aller voir ≠ tour de
    assert task.on_fin_geste(_arrive(9.4, demande=ELEPHANT), T0 + 30.0).startswith(
        "Ton geste « faire le tour de elephant » est terminé (9.4 m parcourus).")


def test_pas_ici_dit_la_distance_et_le_cote():
    # Scène du 15/11 21:29 (lot O1) : « tour du banc » à 22,3 m devant, refusé (tableau des objets).
    banc = {"cmd": "tour_de", "objet": "banc", "sens": "gauche", "id": "carte/banc"}
    task = MoveTask()
    task.gesture_emitted("fais le tour du banc", False, T0, gesture=dict(banc))
    texte = task.on_reply({"demande": banc, "effect": "dropped", "reason": "pas_ici", "distance_m": 22.3,
                           "cote": "devant", "source": "jeu"}, T0 + 0.1)
    assert texte.startswith("Ton geste « faire le tour de banc » n'a PAS eu lieu : il n'est pas ici : il est à "
                            "22 m devant toi, tu ne le vois pas d'où tu es. Tu n'as pas bougé.")
    sans = _tache_elephant().on_reply(_reponse("dropped", "pas_ici", source="jeu"), T0 + 0.1)
    assert sans.startswith("Ton geste « faire le tour de elephant » n'a PAS eu lieu : il n'est pas ici, tu ne le "
                           "vois pas d'où tu es.")


def test_hors_atteinte_dit_la_distance():
    texte = _tache_elephant().on_reply(dict(_reponse("dropped", "hors_atteinte", source="chat"), distance_m=13.2,
                                            cote="devant"), T0 + 0.1)
    assert texte.startswith("Ton geste « faire le tour de elephant » n'a PAS eu lieu : il est trop loin pour y "
                            "aller d'un seul geste (à 13 m devant toi).")
    sans = _tache_elephant().on_reply(dict(_reponse("dropped", "hors_atteinte"), cote="haut"), T0 + 0.1)
    assert "il est trop loin pour y aller d'un seul geste. Tu n'as pas bougé." in sans


# --------------------------------------------------------------------------
# Lot « texte raccord » (séance du 18/11 21:35) : la continuation dit si le geste a ÉCHOUÉ, et
# une réplique sans geste ferme la tâche « échec : geste refusé », jamais « fini ».
# --------------------------------------------------------------------------

AV_BANC = {"cmd": "aller_voir", "objet": "banc"}
REFUS_BANC = {"demande": AV_BANC, "effect": "dropped", "reason": "pas_ici", "distance_m": 22.3,
              "cote": "devant", "source": "chat"}


def test_refus_suite_en_echec_puis_close_echec():
    task = MoveTask()
    task.gesture_emitted("il y a une lettre sur le banc", False, 0.0, gesture=dict(AV_BANC))
    assert task.on_reply(REFUS_BANC, 0.1) is not None
    suite = task.pop_suite()
    assert suite.echec is True and suite.texte.startswith("Ton geste « aller voir banc » n'a PAS eu lieu")
    assert task.pop_suite() is None
    assert task.close_without_gesture() == "échec : geste refusé"
    assert task.last_close == "échec : geste refusé" and not task.is_open()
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
        texte = t.on_reply(_REFUS, 10.1)
        assert texte is not None and texte.startswith("Ton geste « aller voir banc » n'a PAS eu lieu : "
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
    assert task.on_fin_geste(_arrive(travelled=0.2, demande=AV_NEFS), T0 + 3) == (
        "Ton geste « aller voir nefs » est fini, mais tu n'as presque pas bougé (0.2 m parcourus). "
        "Ta tâche, demandée par David : « va voir le hangar ». Si elle n'est pas finie, dis où tu en es "
        "en quelques mots et fais le geste suivant ; si elle est finie, dis-le en une phrase, avec `dire` seul.")


@pytest.mark.parametrize("demande, travelled, tete", [
    (AV_NEFS, 0.3, "Ton geste « aller voir nefs » est terminé (0.3 m parcourus)."),
    ({"cmd": "avancer", "metres": 0.2}, 0.2, "Ton geste « avancer de 0.2 m » est terminé (0.2 m parcourus)."),
])
def test_s4f_trajet_normal_ou_avancer_court_reste_termine(demande, travelled, tete):
    texte = move_task_module.continuation_text(demande, True, None, travelled, "r")
    assert texte.split(" Ta tâche")[0] == tete


def test_s4f_deja_la_raison_en_clair():
    assert move_task_module.refusal_reason({"effect": "deja_la", "distance_m": 1.5}) == (
        "tu y es déjà, tu n'avais pas à bouger")


def test_s4f_bord_du_chemin_dit_tel_quel():
    """Relecture adverse B1 : arrêté au bord du chemin (couloir du tracé), l'objet encore à 2 m. Mutant :
    `reste` ignoré -> « est terminé », rougit."""
    texte = move_task_module.continuation_text(AV_NEFS, True, None, 4.9, "r", 2.0)
    assert texte.split(" Ta tâche")[0] == (
        "Ton geste « aller voir nefs » est fini : tu t'es arrêté au bord du chemin (4.9 m parcourus), "
        "il est encore à 2 m.")


def test_t132_avancer_au_bord_du_chemin_dit_ce_qui_manquait_et_son_refus():
    """T132 : « avancer 1 m » raccourci après 0,3 m, `reste` = les mètres non faits (« il te manquait »,
    comme corps_etat), et le refus invalid / bord_du_chemin en clair. Mutants : phrase d'« aller voir »
    gardée, clé de refus absente -> rougissent."""
    texte = move_task_module.continuation_text({"cmd": "avancer", "metres": 1.0}, True, None, 0.3, "r", 0.7)
    assert texte.split(" Ta tâche")[0] == (
        "Ton geste « avancer de 1.0 m » est fini : tu t'es arrêté au bord du chemin (0.3 m parcourus), "
        "il te manquait 0.7 m.")
    assert move_task_module.refusal_reason({"effect": "invalid", "reason": "bord_du_chemin"}) == (
        "tu es au bord du chemin : tu ne vas pas plus loin par là")

"""Le regard demandé passe par le sélecteur, seul auteur (lot S4-b, 09/12, étude S4 §6, T95, T100).

Avant S4-b : la bouche publiait elle-même le `look` d'un côté, et le sélecteur répondait à la même
pause, sans objet, par son regard « devant » qui pouvait arriver après et l'écraser (T100) ; un
objet derrière lui n'était jamais regardé (T95, la tête ne tourne que de ±36°) ; une séquence
d'ennui avalait le regard en silence (T94). Désormais :
- `cote` de la pause : gauche/droite à ±regard.cote_deg, « personne » vers la piste vue ;
- objet au-delà de regard.course_cou_deg : un `tourner_vers` d'origine « david » (règles T90-a),
  la réponse « accepted » porte ce geste, aucun `look` ;
- séquence lancée par le sélecteur : coupée (animation False), le `look` attend sa fin ;
  séquence de spectacle : refus « sequence » ; parole (« parle ») : le regard part tout de suite.
Valeurs et instants GRAVÉS (ticks de 0,1 s, réglages réels).

Mutations vérifiées (doivent rougir) :
  - côté ignoré (regard devant)                     -> test_cote_gauche_droite_regarde_de_ce_cote
  - course du cou ignorée (pas de pivot)            -> test_objet_derriere_le_corps_pivote_sans_look
  - pivot sans refus d'emblée du corps sûr          -> test_objet_derriere_pivot_refuse_par_le_corps_sur
  - séquence de spectacle non refusée               -> test_sequence_de_spectacle_refuse_le_regard
  - look publié sans attendre la fin de SA séquence -> test_sa_sequence_d_ennui_est_coupee_et_le_regard_attend
  - « parle » traitée comme un spectacle            -> test_pendant_la_parole_le_regard_part_tout_de_suite
  - piste périmée prise pour vue (« regarde-moi »)  -> test_regarde_moi_personne_sortie_du_champ_du_buste_refuse
  - garde « origine != david » de _pause_pivot      -> test_c3_objet_derriere_pause_d_origine_didier_aucun_pivot
  - refus « sans_superviseur » du pivot retiré      -> test_c3_objet_derriere_sans_superviseur_refuse
"""
from conftest import fabriquer

from test_pause_regard import TABLEAU, avec_tableau, looks, scene, stops_gos
from test_reponse_bouche import bouche, jouer_regisseur, regisseur_2121, reponses
from test_selecteur import STOP_DIDIER, journal, marche, moves

from theatre_contrats.corps_etat import CorpsSur


def pause(**champs):
    return dict({"cmd": "pause", "origine": "david"}, **champs)


def test_cote_gauche_droite_regarde_de_ce_cote():
    for cote, angle in (("gauche", 60.0), ("droite", -60.0), ("devant", 0.0)):
        out = scene([(2.0, bouche(pause(cote=cote)))])
        # UN seul regard (T100 : plus de « devant » qui écrase le côté), et l'arrêt de la pause.
        assert looks(out) == [(2.0, {"angle_deg": angle, "hold_ms": 3000, "demande": True})], cote
        assert stops_gos(out)[0] == (2.0, STOP_DIDIER)
        assert reponses(out) == [(2.0, {"demande": pause(cote=cote), "effect": "accepted", "reason": None,
                                        "source": "jeu"})]


def test_regarde_moi_vers_la_piste_vue_sinon_refuse():
    boites = [(round(1.0 + k / 10, 1), lambda s, t: s.sur_person_box(-0.5, 0.4, 0.9, t)) for k in range(11)]
    vu = scene(boites + [(2.0, bouche(pause(cote="personne")))])
    # Azimut -0,5 (à gauche dans l'image) × demi-champ 30° -> +15° (gauche).
    # (À 1,3 s le sélecteur a regardé la piste de lui-même ; seul compte le regard demandé à 2 s.)
    assert [x for x in looks(vu) if x[0] == 2.0] == [(2.0, {"angle_deg": 15.0, "hold_ms": 3000, "demande": True})]
    personne = scene([(2.0, bouche(pause(cote="personne")))])
    assert looks(personne) == [] and stops_gos(personne) == []
    assert reponses(personne) == [(2.0, {"demande": pause(cote="personne"), "effect": "dropped",
                                         "reason": "personne_absente", "source": "jeu"})]


def test_regarde_moi_personne_sortie_du_champ_du_buste_refuse():
    """Décision du 09/12 : « regarde-moi » = la tête vers la personne VUE. La caméra est sur le
    BUSTE : une personne sortie de son champ (plus de boîte depuis plus de pistes.perte_s = 0,6 s)
    n'est pas vue, même si la tête pourrait se tourner vers elle — refus « personne_absente »,
    ni regard ni arrêt. Vue jusqu'à 2,0 s, demandé à 2,7 s (0,7 s sans boîte)."""
    boites = [(round(1.0 + k / 10, 1), lambda s, t: s.sur_person_box(-0.5, 0.4, 0.9, t)) for k in range(11)]
    out = scene(boites + [(2.7, bouche(pause(cote="personne")))])
    assert [x for x in looks(out) if x[0] >= 2.7] == [] and stops_gos(out) == []
    assert reponses(out) == [(2.7, {"demande": pause(cote="personne"), "effect": "dropped",
                                    "reason": "personne_absente", "source": "jeu"})]


PIVOT_ELEPHANT = {"cmd": "tourner_vers", "objet": "elephant", "id": "carte/elephant", "origine": "david", "n": 7}


def test_objet_derriere_le_corps_pivote_sans_look():
    # L'éléphant à 72,5° (> 36,4° de course du cou) : la tête n'y suffit pas, le corps pivote.
    out = scene([(0.5, avec_tableau), (2.0, bouche(pause(objet="Éléphant", n=7)))])
    assert looks(out) == []
    assert moves(out) == [(2.0, PIVOT_ELEPHANT)]
    assert reponses(out)[0] == (2.0, {"demande": pause(objet="Éléphant", n=7), "effect": "accepted",
                                      "reason": None, "source": "jeu", "geste": PIVOT_ELEPHANT})
    assert [p["pourquoi"] for _, p in journal(out, "pause_regard")] == [
        "« regarde » vers « elephant » (72.5°) : hors de la course du cou → il pivote pour lui faire face"]
    # Le banc, à 6,4° : la tête suffit (aucun pivot).
    out = scene([(0.5, avec_tableau), (2.0, bouche(pause(objet="banc")))])
    assert looks(out) == [(2.0, {"angle_deg": 6.4, "hold_ms": 3000, "demande": True})]
    assert [m for _, m in moves(out) if m.get("cmd") == "tourner_vers"] == []


def test_objet_derriere_pivot_refuse_par_le_corps_sur():
    # T90-a : zone ARRET sans pivot possible -> refus d'emblée, ni pivot ni regard.
    def corps_coince(sel, t):
        sel.sur_corps_sur({"etat": "ARME", "zone": "ARRET", "pivot_possible": False}, t)
    out = scene([(0.5, avec_tableau), (0.5, corps_coince), (2.0, bouche(pause(objet="elephant")))])
    assert looks(out) == []
    assert [m for _, m in moves(out) if m.get("cmd") == "tourner_vers"] == []
    assert reponses(out) == [(2.0, {"demande": pause(objet="elephant"), "effect": "dropped",
                                    "reason": "corps_sur_attente", "source": "jeu"})]
    # Verrou de David : « arrete », avec son genre.
    out = scene([(0.5, avec_tableau), (1.0, bouche("stop")), (2.0, bouche(pause(objet="elephant")))])
    assert reponses(out)[-1] == (2.0, {"demande": pause(objet="elephant"), "effect": "dropped", "reason": "arrete",
                                       "source": "jeu", "verrou": "voix"})


def test_c3_objet_derriere_pause_d_origine_didier_aucun_pivot():
    # Relecture Fable de S4-b (C3) : seul un ordre de David fait pivoter le corps ; une pause
    # d'origine « didier » (réflexion, lubie) vers un objet derrière lui ne bouge rien.
    didier = dict(pause(objet="elephant"), origine="didier")
    out = scene([(0.5, avec_tableau), (2.0, bouche(didier))])
    assert [m for _, m in moves(out) if m.get("cmd") == "tourner_vers"] == []
    assert looks(out) == [] and reponses(out) == []
    assert [p["pourquoi"] for _, p in journal(out, "refus")] == [
        "« regarde » vers « elephant » derrière lui, d'origine 'didier' : pas de pivot (seul un ordre "
        "de David fait pivoter)"]


def test_c3_objet_derriere_sans_superviseur_refuse():
    out = jouer_regisseur(fabriquer({"superviseur.mode": "exigeant"}, pools={}), 4.0,
                          [(0.0, marche), (0.5, avec_tableau), (2.0, bouche(pause(objet="elephant")))],
                          regisseur_2121)
    assert [m for _, m in moves(out) if m.get("cmd") == "tourner_vers"] == []
    assert reponses(out) == [(2.0, {"demande": pause(objet="elephant"), "effect": "dropped",
                                    "reason": "sans_superviseur", "source": "jeu"})]


def _sequence(nom):
    return lambda s, t: s.sur_animation_state(nom, t)


def test_sequence_de_spectacle_refuse_le_regard():
    out = scene([(1.0, _sequence("danse")), (2.0, bouche(pause(cote="gauche")))])
    assert looks(out) == [] and stops_gos(out) == []
    assert reponses(out) == [(2.0, {"demande": pause(cote="gauche"), "effect": "dropped", "reason": "sequence",
                                    "source": "jeu"})]


def test_pendant_la_parole_le_regard_part_tout_de_suite():
    # T94 : gaze_follower laisse passer le regard au-dessus de « parle » (décision du 08/12).
    out = scene([(1.0, _sequence("parle")), (2.0, bouche(pause(cote="droite")))])
    assert looks(out) == [(2.0, {"angle_deg": -60.0, "hold_ms": 3000, "demande": True})]
    assert [o for o in out if o[1] == "animation"] == []


def test_sa_sequence_d_ennui_est_coupee_et_le_regard_attend():
    from didier_jeu.scores import Candidat
    from didier_jeu.selecteur import Engagement

    def ennui_en_cours(sel, t):
        c = Candidat("spontanee", None, None, "ennui", {"sequence": "spont-a"})
        sel.en_cours = Engagement(c, t, t + 6.0, "didier")
        sel.sur_animation_state("spont-a", t)

    # Fin de séquence vue à 2,3 s : le regard part à ce moment-là, pas avant.
    out = scene([(1.0, ennui_en_cours), (2.0, bouche(pause(cote="gauche"))), (2.3, _sequence(""))])
    assert [(o[0], o[2]) for o in out if o[1] == "animation"] == [(2.0, False)]
    assert looks(out) == [(2.3, {"angle_deg": 60.0, "hold_ms": 3000, "demande": True})]
    assert reponses(out)[0][1]["effect"] == "accepted"
    # Fin jamais vue : il part quand même à 2,0 + 1,0 s, journalisé.
    out = scene([(1.0, ennui_en_cours), (2.0, bouche(pause(cote="gauche")))])
    assert looks(out) == [(3.0, {"angle_deg": 60.0, "hold_ms": 3000, "demande": True})]
    assert [p["pourquoi"] for _, p in journal(out, "pause_regard")][-1] == (
        "la séquence coupée joue encore (spont-a) : le regard part quand même")

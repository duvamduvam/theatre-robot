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
                          [(0.0, marche), (0.0, lambda s, t: s.sur_route_state("off", t)), (0.5, avec_tableau),
                           (2.0, bouche(pause(objet="elephant")))],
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
        sel._sa_sequence = "spont-a"          # ce que fait _executer en la lançant (T110)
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


# --- T110 (S4-c, relecture Fable de S4-b) : SA séquence, même quand animation_state est en retard ------
# Mutations (doivent rougir) :
#  - règle « pas encore dite » retirée de regard.tete      -> test_t110_regard_pendant_le_lancement_de_sa_sequence
#  - `_sa_sequence` pas posée au lancement (_executer)    -> les deux premiers
#  - `_sa_sequence` jamais oubliée (sur_animation_state)  -> test_t110_sa_sequence_finie_et_dite_finie_la_tete_est_libre

def _lance_ennui(s, t):
    """Le sélecteur lance LUI-MÊME une séquence d'ennui (chemin réel : _executer) ; le répertoire
    n'existe que le temps de ce lancement (sinon l'arbre en relancerait d'autres pendant le test)."""
    from didier_jeu.repertoire import Sequence
    from didier_jeu.scores import Candidat
    pools, s.pools = s.pools, {"spontanee": [Sequence("spont-a", ("random",), 4.0, "s1.json", False, True)]}
    assert s._executer(Candidat("spontanee", None, None, "ennui", {}), t, "didier")
    s.pools = pools


def _animations(out):
    return [(o[0], o[2]) for o in out if o[1] == "animation"]


def test_t110_regard_pendant_le_lancement_de_sa_sequence():
    # Lancée à 1,0 s, animation_state ne la dit qu'à 1,1 s : la pause tombe entre les deux. Avant :
    # tête jugée libre, `look` à 1,0 s, puis la séquence partait et gaze_follower le coupait.
    out = scene([(1.0, _lance_ennui), (1.0, bouche(pause(cote="gauche"))), (1.1, _sequence("spont-a")),
                 (1.2, _sequence(""))])
    assert _animations(out) == [(1.0, "spont-a"), (1.0, False)]
    assert looks(out) == [(1.2, {"angle_deg": 60.0, "hold_ms": 3000, "demande": True})]
    assert reponses(out)[0] == (1.0, {"demande": pause(cote="gauche"), "effect": "accepted", "reason": None,
                                      "source": "jeu"})


def test_t110_sa_sequence_finie_pour_lui_mais_pas_pour_animation_state():
    # Lancée à 1,0 s (4 s + marge 2 s) : finie pour lui à 7,0 s, animation_state la dit encore. Avant :
    # refus « sequence », comme pour un spectacle de David.
    out = scene([(1.0, _lance_ennui), (1.1, _sequence("spont-a")), (7.5, bouche(pause(cote="gauche"))),
                 (7.6, _sequence(""))])
    assert [(t, p["pourquoi"]) for t, p in journal(out, "fin")] == [(7.0, "une expression spontanée : c'est fini")]
    assert _animations(out) == [(1.0, "spont-a"), (7.5, False)]
    assert looks(out) == [(7.6, {"angle_deg": 60.0, "hold_ms": 3000, "demande": True})]
    assert reponses(out)[0][1]["effect"] == "accepted"


def test_t110_sa_sequence_finie_et_dite_finie_la_tete_est_libre():
    out = scene([(1.0, _lance_ennui), (1.1, _sequence("spont-a")), (2.0, _sequence("")),
                 (3.0, bouche(pause(cote="gauche")))])
    assert _animations(out) == [(1.0, "spont-a")]
    assert looks(out) == [(3.0, {"angle_deg": 60.0, "hold_ms": 3000, "demande": True})]


# --- T131 (18/12) : « regarde-moi » vers le partenaire du tableau quand personne n'est vu (sim) -------
# Séance synthétique s1 du 17/12 : « viens par ici » le rejoignait, « regarde-moi » était refusé
# « personne_absente » (en sim, aucune piste). Le partenaire est regardé comme un objet nommé.
# Mutation vérifiée (doit rougir) : repli sur le partenaire retiré de regard.cible
#   -> test_t131_cible_partenaire_dans_la_course_du_cou, test_t131_regarde_moi_partenaire_devant_la_tete_suffit,
#      test_t131_regarde_moi_partenaire_derriere_le_corps_pivote

from didier_jeu import regard
from theatre_contrats.objets import Objet, Tableau

from test_pause_regard import BANC

R_REGARD = {"regard.demi_champ_deg": 30.0, "regard.course_cou_deg": 36.4, "regard.cote_deg": 60.0}
DAVID_DEVANT = Objet(id="partenaire", nom="David", distance_m=3.0, azimut_deg=20.0, cote="devant", x=1.0, y=1.0)
DAVID_DERRIERE = Objet(id="partenaire", nom="David", distance_m=4.2, azimut_deg=-135.0, cote="droite",
                       x=-3.0, y=-3.0)
DAVID_SANS_AZIMUT = Objet(id="partenaire", nom="David")


class _Piste:
    id, azimut = "p1", -0.5


def test_t131_cible_partenaire_dans_la_course_du_cou():
    c = regard.cible(None, "personne", Tableau((BANC, DAVID_DEVANT)), None, R_REGARD)
    assert c == regard.Cible(angle_deg=20.0)
    c = regard.cible(None, "personne", Tableau((DAVID_DERRIERE,)), None, R_REGARD)
    assert c == regard.Cible(angle_deg=-135.0, objet=DAVID_DERRIERE)


def test_t131_cible_sans_partenaire_situe_personne_absente():
    for tableau in (Tableau(), Tableau((BANC,)), Tableau((DAVID_SANS_AZIMUT,))):
        assert regard.cible(None, "personne", tableau, None, R_REGARD) == regard.Cible(code="personne_absente")


def test_t131_cible_la_piste_vue_gagne_sur_le_partenaire():
    c = regard.cible(None, "personne", Tableau((DAVID_DEVANT,)), _Piste(), R_REGARD)
    assert c == regard.Cible(angle_deg=15.0, piste="p1")


def test_t131_regarde_moi_partenaire_devant_la_tete_suffit():
    out = scene([(0.5, lambda s, t: s.sur_tableau(Tableau((DAVID_DEVANT,)), t)),
                 (2.0, bouche(pause(cote="personne")))])
    assert looks(out) == [(2.0, {"angle_deg": 20.0, "hold_ms": 3000, "demande": True})]
    assert [m for _, m in moves(out) if m.get("cmd") == "tourner_vers"] == []
    assert reponses(out) == [(2.0, {"demande": pause(cote="personne"), "effect": "accepted", "reason": None,
                                    "source": "jeu"})]


def test_t131_regarde_moi_partenaire_derriere_le_corps_pivote():
    pivot = {"cmd": "tourner_vers", "objet": "David", "id": "partenaire", "origine": "david", "n": 4}
    out = scene([(0.5, lambda s, t: s.sur_tableau(Tableau((DAVID_DERRIERE,)), t)),
                 (2.0, bouche(pause(cote="personne", n=4)))])
    assert looks(out) == []
    assert moves(out) == [(2.0, pivot)]
    assert reponses(out)[0] == (2.0, {"demande": pause(cote="personne", n=4), "effect": "accepted",
                                      "reason": None, "source": "jeu", "geste": pivot})

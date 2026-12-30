"""« S'arrêter », la proposition du régisseur (lot S4-d, T111 ; décision du 09/12 sur E5).

Séance du 06/12 : « je n'y vais pas, mon patron me le reprocherait », et la route continuait dans
la flaque. Décidé le 09/12 : un refus de passer arrête Didier par une action « s'arrêter » du
régisseur (jeu/proposition), pas par `s_arreter` en tour spontané ni par une reprise qui
contourne. Le sélecteur la relaie comme un « stop » d'origine « didier » (sans verrou, LA
reprise s'arme) — un ARRÊT, jamais un départ. Valeurs et instants GRAVÉS, ticks de 0,1 s
(silence de reprise tiré : 17,1 s avec la graine des tests).

Mutations (doivent rougir) :
  - proposition jamais relayée                       -> test_route_qui_roule_stop_didier_puis_reprise
  - relayée d'origine « david » (verrou posé)         -> idem (STOP_DIDIER gravé, pas de verrou)
  - un autre `quoi` qui fait bouger                   -> test_autre_proposition_refusee_aucun_mouvement
  - relayée hors route (le « go » de la reprise
    LANCERAIT alors un mouvement)                     -> test_route_arretee_rien_ne_part_jamais
  - relayée par-dessus un arrêt de David              -> test_deja_arrete_par_david_rien
  - relayée pendant un ordre de David                 -> test_ordre_de_david_en_cours_pas_coupe
  - relayée hors séance                               -> test_hors_seance_rien
  - pas comptée comme arrêt de Didier                 -> test_compte_comme_arret_de_didier
  - délai de 120 s ignoré (T161)                      -> test_deux_arrets_en_moins_de_120_s_le_second_refuse
  - objet loin, derrière ou pas situé accepté (T130)   -> test_objet_que_le_public_ne_relie_pas_a_l_arret_refuse
"""
import json

from conftest import fabriquer

from test_reponse_bouche import AV_ELEPHANT, bouche, jouer_regisseur, regisseur_2121
from test_selecteur import GO_DIDIER, STOP_DAVID, STOP_DIDIER, journal, moves
from test_selecteur import marche as marche_seule
from theatre_contrats import impro
from theatre_contrats.objets import Objet, Tableau
from didier_jeu.scores import ARRET_DIDIER

ARRETE_TOI = impro.encoder_proposition("s_arreter", "flaque", "il refuse de passer dans la flaque")


def objet(distance_m, azimut_deg, cote):
    return Objet(id="carte/flaque", nom="flaque", distance_m=distance_m, azimut_deg=azimut_deg, cote=cote)


def marche(sel, t):
    """En séance, la route roule, la flaque à 3 m devant (T161 : un objet loin n'arrête plus Didier)."""
    marche_seule(sel, t)
    sel.sur_tableau(Tableau((objet(3.0, 0.0, "devant"),)), t)


def propose(raw):
    return lambda s, t: s.sur_proposition(raw, t)


def scene(evenements, t1=40.0, debut=marche):
    evs = ([(0.0, debut)] if debut else []) + evenements
    return jouer_regisseur(fabriquer(pools={}), t1, evs, regisseur_2121)


def test_contrat_la_seule_proposition_retenue_est_un_arret():
    assert impro.PROPOSITION_ARRET == "s_arreter"


def test_route_qui_roule_stop_didier_puis_reprise():
    out = scene([(2.0, propose(ARRETE_TOI))])
    # Le stop part au tick de la réception ; la reprise de la route (la même que pour tout arrêt
    # de Didier) après 17,1 s de silence : 2,0 + 17,1 = 19,1 s.
    assert moves(out) == [(2.0, STOP_DIDIER), (19.1, GO_DIDIER)]
    assert [(t, p["pourquoi"]) for t, p in journal(out, "arret_didier")] == [
        (2.0, "le régisseur l'arrête (il refuse de passer dans la flaque)")]
    assert [p["source"] for _, p in journal(out, "relais_stop")] == ["regisseur"]


def test_sans_verrou_david_peut_toujours_le_relancer():
    sel = fabriquer(pools={})
    marche(sel, 0.0)
    sel.sur_proposition(ARRETE_TOI, 1.0)
    assert not sel.verrou_david and sel.reprise is not None


def test_autre_proposition_refusee_aucun_mouvement():
    for quoi in ("aller_voir", "lubie", "repartir", "go", "avancer"):
        out = scene([(2.0, propose(impro.encoder_proposition(quoi, "flaque", "x")))], t1=5.0)
        assert moves(out) == [], quoi
        assert [p["pourquoi"] for _, p in journal(out, "refus")] == [
            f"proposition du régisseur « {quoi} » : inconnue, seule « s_arreter » est retenue"]


def test_proposition_illisible_ignoree():
    for raw in ("", "s_arreter", "{", json.dumps({"cible": "flaque"}), None):
        out = scene([(2.0, propose(raw))], t1=5.0)
        assert moves(out) == [], raw
        assert len(journal(out, "refus")) == 1


def test_route_arretee_rien_ne_part_jamais():
    # Route jamais lancée : ni stop, ni (surtout) le « go » d'une reprise qui ferait PARTIR Didier.
    def seance_sans_route(sel, t):
        marche(sel, t)
        sel.sur_route_state("off", t)
    out = scene([(2.0, propose(ARRETE_TOI))], debut=seance_sans_route)
    assert moves(out) == []
    assert [p["pourquoi"] for _, p in journal(out, "refus")] == [
        "le régisseur propose de s'arrêter (il refuse de passer dans la flaque) : la route ne roule pas (off) → rien"]


def test_manoeuvre_en_cours_rien():
    def en_manoeuvre(sel, t):
        marche(sel, t)
        sel.sur_route_state("goto", t)
    out = scene([(2.0, propose(ARRETE_TOI))], t1=5.0, debut=en_manoeuvre)
    assert moves(out) == [(1.1, {"cmd": "stop", "origine": "didier"})]      # aucun ordre ne l'explique : arrêtée (T270)
    assert journal(out, "arret_didier") == [] and journal(out, "reprise_armee") == []


def test_deja_arrete_par_david_rien():
    out = scene([(1.0, bouche("stop")), (2.0, propose(ARRETE_TOI))])
    assert moves(out) == [(1.0, STOP_DAVID)]
    assert [p["pourquoi"] for _, p in journal(out, "refus")] == [
        "le régisseur propose de s'arrêter (il refuse de passer dans la flaque) : il est déjà arrêté → rien"]


def test_ordre_de_david_en_cours_pas_coupe():
    out = scene([(1.0, bouche(AV_ELEPHANT)), (2.0, propose(ARRETE_TOI))], t1=5.0)
    assert [m for _, m in moves(out) if m.get("cmd") == "stop"] == []
    assert [p["pourquoi"] for _, p in journal(out, "refus")][-1] == (
        "le régisseur propose de s'arrêter (il refuse de passer dans la flaque) : un ordre de David est en cours"
        " → rien")


def test_hors_seance_rien():
    def route_sans_seance(sel, t):
        sel.sur_route_state("on", t)
    out = scene([(2.0, propose(ARRETE_TOI))], t1=5.0, debut=route_sans_seance)
    assert moves(out) == []
    assert [p["pourquoi"] for _, p in journal(out, "refus")] == [
        "le régisseur propose de s'arrêter (il refuse de passer dans la flaque) : hors séance → rien"]


def test_compte_comme_arret_de_didier():
    sel = fabriquer(pools={})
    marche(sel, 0.0)
    sel.sur_proposition(ARRETE_TOI, 2.5)
    assert sel.derniers[ARRET_DIDIER] == 2.5


def test_mode_degrade_ignore_la_proposition():
    from didier_jeu.relais import RelaisSeul
    r = RelaisSeul("test")
    r.vider_sorties()
    r.sur_proposition(ARRETE_TOI, 1.0)
    assert r.vider_sorties() == []


# ------------------------------------------------------------------ T161 / T130 (séances du 17 et du 25/12)
def propose_avec(o):
    def evenement(sel, t):
        sel.sur_tableau(Tableau((o,) if o else ()), t)
        sel.sur_proposition(ARRETE_TOI, t)
    return evenement


def test_objet_que_le_public_ne_relie_pas_a_l_arret_refuse():
    # Pigeon à 17 m (25/12), éléphant dépassé de 6 m (17/12), objet absent du tableau, côté ou distance inconnus.
    for o in (objet(17.0, 0.0, "devant"), objet(6.0, 170.0, "derriere"), None, objet(3.0, None, None),
              objet(None, 0.0, "devant")):
        out = scene([(2.0, propose_avec(o))], t1=5.0)
        assert moves(out) == [], o
        assert [p["pourquoi"] for _, p in journal(out, "refus")] == [
            "le régisseur propose de s'arrêter (il refuse de passer dans la flaque) : « flaque » est trop loin, "
            "derrière lui ou pas situé → rien"], o


def test_objet_a_portee_devant_ou_a_cote_arrete():
    for o in (objet(10.0, 0.0, "devant"), objet(2.0, 90.0, "gauche"), objet(2.0, -90.0, "droite")):
        assert moves(scene([(2.0, propose_avec(o))], t1=5.0)) == [(2.0, STOP_DIDIER)], o


def test_sans_objet_l_arret_reste_permis():
    seul = impro.encoder_proposition("s_arreter", None, "il boude")
    assert moves(scene([(2.0, propose(seul))], t1=5.0)) == [(2.0, STOP_DIDIER)]


def test_deux_arrets_en_moins_de_120_s_le_second_refuse():
    for ecoule, stop in ((119.9, False), (120.0, True)):
        sel = fabriquer(pools={})
        marche(sel, 200.0)
        sel.derniers[ARRET_DIDIER] = 200.0 - ecoule
        sel.vider_sorties()
        sel.sur_proposition(ARRETE_TOI, 200.0)
        sorties = sel.vider_sorties()
        assert [s[1] for s in sorties if s[0] == "chat_move"] == ([STOP_DIDIER] if stop else []), ecoule
        if not stop:
            assert sel.reprise is None and sel.derniers[ARRET_DIDIER] == 200.0 - ecoule

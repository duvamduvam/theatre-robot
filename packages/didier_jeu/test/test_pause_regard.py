"""« Regarde ça » = s'arrêter, regarder, repartir (lot « texte raccord », séance du 18/11 21:35).

Séance : « il y a une lettre sur le banc, tu pourrais regarder » -> la bouche demandait « aller voir
banc » (20 m, refusé) et le corps continuait sa route pendant que Didier parlait de l'enveloppe.
Désormais la bouche demande une PAUSE (chat_move "pause") : le sélecteur relaie « stop » tout de
suite, sans verrou, puis « go » par LA reprise (lot S1 : silence tiré, 17,1 s avec la graine des
tests ; la parole le remet à zéro — avant S1, 6 s fixes et la parole sans effet). Le stop et le
go sont d'origine « didier » (règle R1 du 25/11 : c'est lui qui relance ce qu'il a arrêté).
Valeurs et instants GRAVÉS, ticks de 0,1 s.

Mutations (doivent rougir) :
  - pause jamais armée (pas de reprise)        -> test_pause_en_marche_stop_tout_de_suite_puis_go_au_silence
  - reprise annulée par route_state « on »     -> idem (la pause garde la route « on »)
  - stop de David qui ne désarme pas la pause  -> test_stop_de_david_pendant_la_pause_ne_repart_pas
  - pause qui pose le verrou                   -> test_pause_sans_verrou_un_geste_peut_suivre
  - pause qui relance un Didier déjà arrêté    -> test_pause_deja_arrete_ne_repart_jamais
  - pause sans `look` du corps (fumée du 28/11, D4 rouge : le regard ne venait que de la bouche,
    3,1 s après, au gré du LLM)                -> test_pause_le_corps_regarde_dans_le_meme_tick
  - objet de la pause ignoré (regard devant)   -> test_pause_avec_objet_regarde_son_azimut
  - objet inconnu qui fait regarder ailleurs   -> test_pause_objet_non_situe_regarde_devant
"""
from conftest import fabriquer

from test_reponse_bouche import AV_ELEPHANT, bouche, jouer_regisseur, regisseur_2121
from test_selecteur import GO_DIDIER, STOP_DAVID, STOP_DIDIER, journal, marche, moves

PAUSE_DAVID = {"cmd": "pause", "origine": "david"}


def scene(evenements, t1=40.0):
    return jouer_regisseur(fabriquer(pools={}), t1, [(0.0, marche)] + evenements, regisseur_2121)


def stops_gos(out):
    return [(t, m) for t, m in moves(out) if isinstance(m, dict) and m.get("cmd") in ("stop", "go")]


def test_pause_en_marche_stop_tout_de_suite_puis_go_au_silence():
    out = scene([(2.0, bouche(PAUSE_DAVID))] + [(float(k), lambda s, t: s.sur_parole("il parle", t))
                                               for k in range(3, 9)])
    # Dernière parole à 8 s : go à 8 + 17,1 = 25,1 s (une seule reprise, lot S1).
    # Le stop de la pause est de Didier (R1 du 25/11) : c'est lui qui le relance.
    assert stops_gos(out) == [(2.0, STOP_DIDIER), (25.1, GO_DIDIER)]
    assert [(t, p["pourquoi"]) for t, p in journal(out, "pause_regard")] == [
        (2.0, "« regarde » → il s'arrête et regarde, il repartira seul")]
    assert [(t, p["pourquoi"]) for t, p in journal(out, "reprise")] == [
        (25.1, "reprise : il repart de lui-même (regard terminé, après 17,1 s de silence)")]


def test_pause_sans_verrou_un_geste_peut_suivre():
    sel = fabriquer(pools={})
    marche(sel, 0.0)
    sel.sur_chat_move_bouche("pause", 1.0)
    assert not sel.verrou_david


def test_stop_de_david_pendant_la_pause_ne_repart_pas():
    out = scene([(2.0, bouche("pause")), (4.0, lambda s, t: s.sur_console({"cmd": "stop"}, t))])
    assert stops_gos(out) == [(2.0, STOP_DIDIER), (4.0, STOP_DAVID)]
    assert [(t, p["pourquoi"]) for t, p in journal(out, "reprise_annulee")] == [
        (4.0, "stop de David → il ne repartira pas de lui-même")]


def test_route_off_par_david_pendant_la_pause_ne_repart_pas():
    out = scene([(2.0, bouche("pause")), (3.0, lambda s, t: s.sur_route_cause("cmd", t))])
    assert stops_gos(out) == [(2.0, STOP_DIDIER)]


def test_pause_deja_arrete_ne_repart_jamais():
    out = scene([(1.0, bouche("stop")), (2.0, bouche("pause"))])
    assert stops_gos(out) == [(1.0, STOP_DAVID)]
    assert [p["pourquoi"] for _, p in journal(out, "pause_regard")] == [
        "« regarde » : il est déjà arrêté → il regarde sans repartir de lui-même"]


def test_pause_hors_route_regarde_sur_place():
    out = jouer_regisseur(fabriquer(pools={}), 10.0, [(1.0, bouche("pause"))], regisseur_2121)
    assert stops_gos(out) == []
    assert [p["pourquoi"] for _, p in journal(out, "pause_regard")] == [
        "« regarde » : il n'est pas en route (inconnu) → il regarde sur place"]


def test_pause_pendant_un_aller_voir_l_annule_puis_rejoint_la_route():
    # aller_voir parti à 1,0 s (un ordre, lot S1), « regarde » à 3 s : l'aller_voir est annulé
    # (le stop du régisseur annule aussi sa manœuvre), puis « go » à 3 + 17,1 = 20,1 s.
    out = scene([(1.0, bouche(AV_ELEPHANT)), (3.0, bouche("pause"))])
    assert [(t, m) for t, m in moves(out)] == [(1.0, AV_ELEPHANT), (3.0, STOP_DIDIER), (20.1, GO_DIDIER)]
    assert [(t, p["pourquoi"]) for t, p in journal(out, "annulation")] == [
        (3.0, "« regarde » : il s'arrête pour regarder → il arrête de faire ce qu'il a dit "
              "(aller voir « elephant »)")]


REGARD_DEVANT = {"angle_deg": 0.0, "hold_ms": 3000}   # durees_s.regarder = 3,0 s


def looks(out):
    return [(o[0], o[2]) for o in out if o[1] == "look"]


def test_pause_le_corps_regarde_dans_le_meme_tick():
    # En marche : le look part au tick du stop (2,0 s), pas « quand le LLM y pense ».
    en_marche = scene([(2.0, bouche(PAUSE_DAVID))])
    assert looks(en_marche) == [(2.0, REGARD_DEVANT)]
    assert stops_gos(en_marche)[0] == (2.0, STOP_DIDIER)
    # Déjà arrêté : il regarde aussi (sans repartir).
    deja_arrete = scene([(1.0, bouche("stop")), (2.0, bouche(PAUSE_DAVID))])
    assert looks(deja_arrete) == [(2.0, REGARD_DEVANT)]
    # Hors route : il regarde sur place.
    hors_route = jouer_regisseur(fabriquer(pools={}), 10.0, [(1.0, bouche(PAUSE_DAVID))], regisseur_2121)
    assert looks(hors_route) == [(1.0, REGARD_DEVANT)]


def test_mode_degrade_la_pause_est_un_stop():
    from didier_jeu.relais import RelaisSeul
    r = RelaisSeul("test")
    r.vider_sorties()
    r.sur_chat_move_bouche("pause", 1.0)
    assert [s for s in r.vider_sorties() if s[0] == "chat_move"] == [("chat_move", STOP_DAVID)]
    assert r.verrou_david


# Champ « objet » de la pause (lot « réglages de parole », 28/11, fumée conversation scène D :
# « une lettre sur le banc » regardait devant). Tableau vu de x = 14 (valeurs de
# test_lettre_sur_le_banc) : le banc LOIN (22,3 m, hors champ, azimut 6,4°), un éléphant à gauche.
from theatre_contrats.objets import Objet, Tableau

BANC = Objet(id="carte/banc", nom="banc", distance_m=22.3, azimut_deg=6.4, cote="devant", x=36.2, y=2.5)
ELEPHANT = Objet(id="carte/elephant", nom="elephant", alias=("éléphant",), distance_m=6.0, azimut_deg=72.5,
                 cote="gauche", x=16.0, y=6.0, en_vue=True, atteignable=True)
SANS_AZIMUT = Objet(id="carte/grue", nom="grue")
TABLEAU = Tableau((BANC, ELEPHANT, SANS_AZIMUT))


def pause_vers(objet):
    return {"cmd": "pause", "origine": "david", "objet": objet}


def avec_tableau(sel, t):
    sel.sur_tableau(TABLEAU, t)


def test_pause_avec_objet_regarde_son_azimut():
    # Loin et hors champ (le banc) : on le regarde quand même, c'est un regard, pas un déplacement.
    out = scene([(0.5, avec_tableau), (2.0, bouche(pause_vers("banc")))])
    assert looks(out) == [(2.0, {"angle_deg": 6.4, "hold_ms": 3000})]
    assert stops_gos(out)[0] == (2.0, STOP_DIDIER)
    # Nom normalisé par la règle unique (alias, casse, accents) : l'éléphant, à gauche.
    out = scene([(0.5, avec_tableau), (2.0, bouche(pause_vers("Éléphant")))])
    assert looks(out) == [(2.0, {"angle_deg": 72.5, "hold_ms": 3000})]


def test_pause_objet_non_situe_regarde_devant():
    for objet in ("licorne", "grue"):          # inconnu ; connu mais sans azimut
        out = scene([(0.5, avec_tableau), (2.0, bouche(pause_vers(objet)))])
        assert looks(out) == [(2.0, REGARD_DEVANT)], objet
        assert [p["pourquoi"] for _, p in journal(out, "pause_regard")] == [
            f"« regarde » vers « {objet} » : objet non situé dans le tableau → il regarde devant",
            "« regarde » → il s'arrête et regarde, il repartira seul"], objet
    # Sans tableau reçu (ou périmé) : devant aussi.
    out = scene([(2.0, bouche(pause_vers("banc")))])
    assert looks(out) == [(2.0, REGARD_DEVANT)]


def test_pause_sans_objet_rien_ne_change_meme_avec_un_tableau():
    out = scene([(0.5, avec_tableau), (2.0, bouche(PAUSE_DAVID))])
    assert looks(out) == [(2.0, REGARD_DEVANT)]
    assert [p["pourquoi"] for _, p in journal(out, "pause_regard")] == [
        "« regarde » → il s'arrête et regarde, il repartira seul"]


def test_pause_avec_objet_reponse_a_l_identique_et_meme_reprise():
    # La réponse rend la demande TELLE QUELLE (la bouche apparie par égalité), et l'objet ne
    # change ni l'arrêt ni la reprise (17,1 s de silence, graine des tests).
    out = scene([(0.5, avec_tableau), (2.0, bouche(pause_vers("banc")))])
    assert stops_gos(out) == [(2.0, STOP_DIDIER), (19.1, GO_DIDIER)]
    reponses = [o[2] for o in out if o[1] == "chat_move_reply"]
    assert reponses == [{"demande": pause_vers("banc"), "effect": "accepted", "reason": None, "source": "jeu"}]


def test_mode_degrade_la_pause_avec_objet_reste_un_stop():
    from didier_jeu.relais import RelaisSeul
    r = RelaisSeul("test")
    r.vider_sorties()
    r.sur_chat_move_bouche(pause_vers("banc"), 1.0)
    assert [s for s in r.vider_sorties() if s[0] == "chat_move"] == [("chat_move", STOP_DAVID)]

"""Reprise de route APRÈS UN GESTE de la bouche (David, 15/11 21:35 : « il faut
que la route se remette automatiquement quand besoin ») — valeurs et instants
GRAVÉS (ticks de 0,1 s ; graine des tests : durées tirées 17,1 s puis 26,3 s).

Séance : après chaque geste demandé, Didier restait planté (route_driver
« route : disabled »). Lot S1 (25/11) : c'est LA reprise unique (silence tiré dans
[10, 40] s) qui le relance ; la parole remet le silence à zéro (règle du 02/11,
étendue aux gestes par la spec S1 — avant, 10 s fixes, parole sans effet).

Mutations (doivent rougir) :
  - reprise jamais armée dans _finir -> test_aller_voir_arrivee_repart_au_silence_tire
  - stop de David qui ne désarme pas -> test_stop_de_david_ne_repart_pas
  - « go » de David repassé par le score -> test_en_route_dit_par_david_repart_tout_de_suite
  - « goto » du geste fini pris pour une route repartie (T77) -> test_t77_issue_avant_l_etat_arrived_repart_quand_meme
"""
from conftest import fabriquer

from test_reponse_bouche import AV_ELEPHANT, ELEPHANT, bouche, jouer_regisseur, regisseur_2121
from test_selecteur import GO_DAVID, GO_DIDIER, jouer, journal, marche, moves
from test_tableau_objets import scene_x14

ARRIVEE = {"name": "elephant", "result": "arrived", "reason": "arrived", "travelled": 3.17}


def arrivee(s, t):
    s.sur_route_state("arrived", t)
    s.sur_goto_result(ARRIVEE, t)


def parle_chaque_seconde(debut, fin):
    return [(float(k), lambda s, t: s.sur_parole("il parle", t)) for k in range(debut, fin + 1)]


def scene(evenements, t1=30.0):
    return jouer_regisseur(fabriquer(pools={}), t1, [(0.0, marche), (1.0, bouche(AV_ELEPHANT)), (5.0, arrivee)]
                           + evenements, regisseur_2121)


def gos(out):
    return [(t, m) for t, m in moves(out) if m in (GO_DAVID, GO_DIDIER)]


def test_aller_voir_arrivee_repart_au_silence_tire():
    out = scene([])
    assert gos(out) == [(22.1, GO_DIDIER)]                       # arrivée 5,0 + 17,1 s
    assert [(t, p["pourquoi"]) for t, p in journal(out, "reprise")] == [
        (22.1, "reprise : il repart de lui-même (geste terminé, après 17,1 s de silence)")]


def test_parole_continue_repousse_la_reprise():
    out = scene(parle_chaque_seconde(5, 30), t1=60.0)
    assert gos(out) == [(47.1, GO_DIDIER)]                       # dernière parole 30,0 + 17,1 s


def test_stop_de_david_ne_repart_pas():
    out = scene([(8.0, lambda s, t: s.sur_console({"cmd": "stop"}, t))], t1=60.0)
    assert gos(out) == []
    assert [(t, p["pourquoi"]) for t, p in journal(out, "reprise_annulee")] == [
        (8.0, "stop de David → il ne repartira pas de lui-même")]


def test_stop_vocal_ne_repart_pas():
    out = scene([(8.0, bouche("stop"))], t1=60.0)               # mot d'arrêt : « david »
    assert gos(out) == []


def test_route_off_par_david_ne_repart_pas():
    out = scene([(8.0, lambda s, t: s.sur_route_cause("cmd", t))], t1=60.0)
    assert gos(out) == []
    assert [t for t, _ in journal(out, "reprise_annulee")] == [8.0]


def test_nouveau_geste_echoue_re_arme_la_reprise():
    # Tour (refusé, no_tour) demandé à 12 s : il part à la réception (ordre), le refus tombe à
    # 12,1 s hors de la route (« arrived ») -> nouvelle reprise, 2e tirage : 12,1 + 26,3 = 38,4 s.
    out = scene([(12.0, bouche(ELEPHANT))], t1=45.0)
    assert [t for t, m in moves(out) if m == ELEPHANT] == [12.0]
    assert gos(out) == [(38.4, GO_DIDIER)]
    assert [p["pourquoi"] for _, p in journal(out, "reprise")] == [
        "reprise : il repart de lui-même (geste échoué, après 26,3 s de silence)"]


def test_en_route_dit_par_david_repart_tout_de_suite():
    # 1 s après l'arrivée, David dit « en route » (ancienne forme : « david ») : go immédiat.
    out = scene([(6.0, bouche("go"))])
    assert gos(out) == [(6.0, GO_DAVID)]
    assert journal(out, "reprise") == []                       # la reprise auto est caduque


def test_geste_refuse_sans_quitter_la_route_pas_de_go():
    out = jouer_regisseur(fabriquer(pools={}), 40.0, [(0.0, marche), (1.0, bouche(ELEPHANT))], regisseur_2121)
    assert gos(out) == []                                       # route_state « on » : déjà en route


def test_t77_issue_avant_l_etat_arrived_repart_quand_meme():
    """T77 (fumée de nuit du 06/12, 01:59, épreuve conversation B4) : route_driver publie
    route_goto_result PUIS route_state « arrived » (0,7 ms plus tard). Si le tick du jeu passe
    entre les deux, l'état vaut encore « goto » : la reprise armée par l'arrivée était jetée en
    silence (« la route a repris sans lui »), aucun « go » ne partait, Didier restait planté.
    Désormais elle attend la fin du « goto », puis part au silence tiré."""
    out = jouer_regisseur(fabriquer(pools={}), 30.0, [
        (0.0, marche), (1.0, bouche(AV_ELEPHANT)), (1.1, lambda s, t: s.sur_route_state("goto", t)),
        (5.0, lambda s, t: s.sur_goto_result(ARRIVEE, t)),            # l'issue d'abord, tick…
        (5.1, lambda s, t: s.sur_route_state("arrived", t))], regisseur_2121)   # …puis l'état
    assert gos(out) == [(22.1, GO_DIDIER)]                       # arrivée 5,0 + 17,1 s
    assert journal(out, "reprise_annulee") == []


def test_route_repartie_sans_lui_la_reprise_tombe_et_le_dit():
    out = scene([(8.0, lambda s, t: s.sur_route_state("on", t))])
    assert gos(out) == []
    assert [(t, p["pourquoi"]) for t, p in journal(out, "reprise_annulee")] == [
        (8.0, "la route a repris sans lui → rien à relancer")]


# --- relecture Fable de S4-b (C1) ------------------------------------------------------------
# Mutations (doivent rougir) :
#  - désarmement retiré de _executer_ordre -> test_c1_va_la_console_apres_un_geste_ne_repart_pas_seul
#  - borne REPRISE_GOTO_MAX_S retirée de _reprise_due -> test_c1_goto_fige_la_reprise_tombe_et_le_dit

AV_TABLE = {"cmd": "aller_voir", "objet": "table_basse", "id": "carte/table_basse"}
VA_BANC = {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "david"}


def _accepte(demande, nom):
    return lambda s, t: s.sur_move_reply({"demande": demande, "effect": "accepted", "reason": None, "name": nom,
                                          "source": "director"}, t)


def _arrive(nom):
    def f(s, t):
        s.sur_goto_result({"name": nom, "result": "arrived", "reason": "arrived", "travelled": 3.0}, t)
        s.sur_route_state("arrived", t)
    return f


def _goto(s, t):
    s.sur_route_state("goto", t)


def test_c1_va_la_console_apres_un_geste_ne_repart_pas_seul():
    """Geste de la bouche arrivé à 3 s (reprise armée, 17,1 s), puis « va là banc » de la console
    à 5 s, arrivé à 30 s. Avant : à l'arrivée au banc, la reprise du premier geste (silence déjà
    écoulé) lançait aussitôt un « go » didier, et Didier quittait le banc où David l'avait mis."""
    out = jouer(fabriquer(pools={}), 0.0, 60.0, [
        (0.0, scene_x14), (1.0, bouche(AV_TABLE)), (1.1, _goto), (1.1, _accepte(AV_TABLE, "table_basse")),
        (3.0, _arrive("table_basse")),
        (5.0, lambda s, t: s.sur_console({"cmd": "va_la", "cible": "le banc"}, t)),
        (5.1, _goto), (5.1, _accepte(VA_BANC, "banc")), (30.0, _arrive("banc"))])
    assert [m for _, m in moves(out)] == [AV_TABLE, VA_BANC]
    assert gos(out) == []
    assert [(t, p["pourquoi"]) for t, p in journal(out, "reprise_annulee")] == [
        (5.0, "David donne un nouvel ordre de déplacement → il ne repartira pas de lui-même")]


def test_c1_goto_fige_la_reprise_tombe_et_le_dit():
    """L'issue arrive à 3 s mais route_state reste « goto » (route_driver muet) : la reprise
    attend 2 s (T77), puis tombe en le disant — avant, elle restait armée sans fin."""
    out = jouer(fabriquer(pools={}), 0.0, 40.0, [
        (0.0, scene_x14), (1.0, bouche(AV_TABLE)), (1.1, _goto), (1.1, _accepte(AV_TABLE, "table_basse")),
        (3.0, lambda s, t: s.sur_goto_result({"name": "table_basse", "result": "arrived", "reason": "arrived",
                                               "travelled": 3.0}, t))])
    assert gos(out) == []
    assert [(t, p["pourquoi"]) for t, p in journal(out, "reprise_annulee")] == [
        (5.1, "la route reste en manœuvre 2 s après la fin du geste → il ne repartira pas de lui-même")]

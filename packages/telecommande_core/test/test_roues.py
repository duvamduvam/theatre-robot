"""Le chemin roues (spec L4 décisions 17 à 22 bis, lot L4b ; décisions 27 et 28, lot L4d-1a) : armement,
Twist plafonné, les huit causes de désarmement, les faders. Valeurs GRAVÉES (jamais recalculées par la logique), horloge injectée,
bornes à leur limite ; chaque règle est contrôlée par mutation (rapportée dans la PR).

Au désarmement, la forme attendue est toujours la même : CINQ Twist nuls, puis `jeu/console` stop
(décision 20 ; le STOP envoie le sien après `animation` false), puis plus RIEN sur `cmd_vel_remote`.
"""
import json

import pytest

from telecommande_core import logique
from telecommande_core.pilotes import sim

CONFIG = {"ecran": {"png": ""}, "rendu_ms": 200,
          "manche": {"modele": "boitier", "lineaire_max": 0.25}}
# D46 (spec L4 décision 68) : la rotation maximale est DÉRIVÉE, 2 × 0,25 / 0,58 (la voie de wheels.py),
# gravée en littéral. Jusqu'à c-2, c'était un réglage indépendant à 1,0 rad/s (décision 17).
OMEGA = 0.8620689655172414
FADERS = dict(CONFIG, manche=dict(CONFIG["manche"], modele="faders"))
ZERO = ("cmd_vel_remote", (0.0, 0.0), 0)
STOP_CONSOLE = ("jeu/console", {"cmd": "stop"}, 0)
DESARME = [ZERO] * 5 + [STOP_CONSOLE]
CORPS = json.dumps({"v": 2, "t_ms": 0, "marche": "en_route", "cause": "aucune", "qui_relance": None,
                    "repart_dans_s": None, "geste": None, "ici": {"sur": None, "proches": []}, "phrase": "ok"})


def faire(config=CONFIG, corps_ms=1000, battement_ms=1000):
    """Robot vivant : `roues/battement` à 5 Hz jusqu'à `battement_ms` (trois battements, à -400, -200 et
    0 ms : armer en exige trois dans la seconde, décision 62 ; liaison ok 1 s après le dernier, puis
    chaque `tic` en apporte un), corps/etat reçu à `corps_ms` (jeu ok 3 s), séance lancée, onglet Conduire."""
    sorties = []
    pilotes = sim.fabrique(config)
    tc = logique.Telecommande(pilotes, config, lambda t, v, d=0: sorties.append((t, v, d)),
                              heure=lambda t_ms: "20:31")
    if battement_ms is not None:
        for t in (battement_ms - 400, battement_ms - 200, battement_ms):
            tc.battement(t)
    if corps_ms is not None:
        tc.corps(CORPS, corps_ms)
        tc.seance(json.dumps({"seance": "en_cours"}), corps_ms)
    tc.action("onglet", "ecran", "conduire", 0)
    return tc, sorties, pilotes


def roues(sorties):
    """Ce qui compte pour les roues : les Twist et les `cmd` de jeu/console."""
    return [s for s in sorties if s[0] == "cmd_vel_remote" or (s[0] == "jeu/console" and "cmd" in s[1])]


def tic(tc, pilotes, t, position=(0.0, 0.0), battement=True):
    """Un tic à `t` ; `position` = ce que le manche rend à ce tic (None : rien, il se tait) ;
    `battement` : le robot a battu juste avant (faux : il se tait)."""
    if battement:
        tc.battement(t)
    if position is not None:
        pilotes.manche.injecter(*position)
    tc.tic(t)


def arme(config=CONFIG, t=1000):
    """Armée à `t` (tic à `t` : manche lu au centre, écran rendu) ; sorties vidées."""
    tc, sorties, pilotes = faire(config)
    tic(tc, pilotes, t)
    assert tc.action("armer", "ecran", None, t) == ""
    sorties.clear()
    return tc, sorties, pilotes


# ---------------------------------------------------------------- armer (décision 18)
def test_armer_puis_un_twist_nul_a_chaque_tic_au_centre():
    tc, sorties, pilotes = arme()
    assert tc.etat(1000)[0][1] == {"nom": "manche", "type": "temoin", "valeur": True, "sante": "ok"}
    for t in (1050, 1100, 1150):
        tic(tc, pilotes, t)
    assert roues(sorties) == [ZERO] * 3
    vue = tc.vue(1150)
    assert vue["ecran"] == "conduite" and vue["flash"] == "manche armé"
    assert vue["pied"] == {"classe": "manuel", "etat": "Manuel", "texte": "manche armé", "bouton": "stop"}


def test_armer_refuse_liaison_perdue_et_rien_ne_part():
    """Liaison perdue d'abord, puis faible (décision 62) : à 1,000 s du dernier battement la liaison est
    encore `ok`, mais un seul battement dans la seconde ne suffit plus pour armer."""
    tc, sorties, pilotes = faire()                               # battements à 600, 800 et 1000
    tic(tc, pilotes, 2000, battement=False)
    assert tc._liaison(2000) == "ok"
    assert tc.action("armer", "ecran", None, 2000) == "refusé : liaison trop faible pour armer"
    tc, sorties, pilotes = faire()
    tic(tc, pilotes, 2001, battement=False)                      # 1,001 s : perdue
    assert tc.action("armer", "ecran", None, 2001) == "refusé : liaison perdue"
    assert tc._refus["code"] == "liaison_perdue" and tc._arme is False
    tic(tc, pilotes, 2050, battement=False)
    assert roues(sorties) == []


# ---------------------------------------------------------------- trois battements pour armer (décision 62, T22)
def _battu(instants):
    """Le robot a battu aux `instants` (ms), plus rien ensuite ; manche lu au centre et rendu à 1000."""
    tc, sorties, pilotes = faire(battement_ms=None)
    for t in instants:
        tc.battement(t)
    tic(tc, pilotes, 1000, battement=False)
    return tc, sorties, pilotes


def test_trois_battements_dans_la_seconde_pour_armer_a_1_ms_pres():
    tc, _, _ = _battu((0, 400, 800))
    assert tc.action("armer", "ecran", None, 1000) == "" and tc._arme
    tc, _, _ = _battu((0, 400, 800))
    assert tc.action("armer", "ecran", None, 1001) == "refusé : liaison trop faible pour armer"
    assert tc._refus["code"] == "liaison_faible" and tc._arme is False
    assert logique.BATTEMENTS_POUR_ARMER == 3


def test_deux_battements_ne_suffisent_pas_la_liaison_reste_ok():
    tc, sorties, _ = _battu((600, 800))
    assert tc._liaison(1000) == "ok" and tc.etat(1000)[0][0]["valeur"] is True    # le témoin : un battement
    assert tc.action("armer", "ecran", None, 1000) == "refusé : liaison trop faible pour armer"
    assert roues(sorties) == []


def test_arme_la_regle_des_trois_ne_desarme_pas_un_battement_suffit():
    """Pour ARMER seulement : armé, un battement par seconde garde la liaison et le manche ; désarmé à
    1 001 ms du dernier (8e cause), comme avant la décision 62."""
    tc, sorties, pilotes = _battu((600, 800, 1000))
    assert tc.action("armer", "ecran", None, 1000) == ""
    sorties.clear()
    tic(tc, pilotes, 1900, battement=False)
    tc.battement(1950)                                          # un seul battement en une seconde
    for t in (2000, 2400, 2800):
        tic(tc, pilotes, t, battement=False)
        assert tc._arme
    tic(tc, pilotes, 2950, battement=False)
    assert tc._arme
    tic(tc, pilotes, 2951, battement=False)
    assert tc._arme is False and tc.vue(2951)["flash"] == "manche désarmé : liaison perdue"


def test_armer_refuse_liaison_absente():
    """Décision 27 (T2) : jamais aucun battement — un robot sans L4d-1a, ou pas de robot — refuse comme
    une liaison perdue, même avec `corps/etat` frais."""
    tc, sorties, pilotes = faire(battement_ms=None)
    tic(tc, pilotes, 1000, battement=False)
    assert tc.action("armer", "ecran", None, 1000) == "refusé : aucun retour du robot"
    assert tc._refus["code"] == "liaison_absente" and tc._arme is False
    tic(tc, pilotes, 1050, (0.0, 1.0), battement=False)
    assert roues(sorties) == []


def test_armer_accepte_sans_jeu():
    """Le vrai robot depuis L4d-1a : il bat, mais pas de corps/etat (pas de didier_jeu) — la conduite y
    est apportée (spec §10) : armer ne dépend pas du jeu."""
    tc, _, pilotes = faire(corps_ms=None)
    tic(tc, pilotes, 1000)
    assert tc.action("armer", "ecran", None, 1000) == ""


def test_armer_ne_depend_pas_du_jeu_perdu():
    tc, _, pilotes = faire()                                     # corps/etat à 1000 : jeu perdu à 4001
    for t in (3601, 3801, 4001):                                 # le robot bat toujours
        tic(tc, pilotes, t)
    assert tc._jeu(4001) == "perdu" and tc.action("armer", "ecran", None, 4001) == ""


def test_armer_refuse_manche_muet_a_200_ms_pres():
    tc, _, pilotes = faire()
    tic(tc, pilotes, 1000, position=None)
    assert tc.action("armer", "ecran", None, 1000) == "refusé : manche muet"      # jamais rien lu
    tic(tc, pilotes, 1050)                                                         # lu à 1050
    assert tc.action("armer", "ecran", None, 1251) == "refusé : manche muet"      # 201 ms : muet
    assert tc._refus["code"] == "manche_muet"
    assert tc.action("armer", "ecran", None, 1250) == ""                          # 200 ms : vivant


def test_armer_refuse_hors_de_la_zone_morte_de_dix_pour_cent():
    tc, _, pilotes = faire()
    tic(tc, pilotes, 1000, position=(0.0, 0.11))
    assert tc.action("armer", "ecran", None, 1000) == "refusé : manche pas au centre"
    assert tc._refus["code"] == "manche_pas_au_centre"
    tic(tc, pilotes, 1050, position=(-0.1, 0.1))                                  # au bord : au centre
    assert tc.action("armer", "ecran", None, 1050) == ""


def test_armer_refuse_hors_de_l_onglet_conduire():
    tc, _, pilotes = faire()
    tc.action("onglet", "ecran", "jeu", 1000)
    tic(tc, pilotes, 1000)
    assert tc.action("armer", "ecran", None, 1000) == "refusé : onglet Conduire seulement"
    assert tc._arme is False


def test_armer_seulement_depuis_l_ecran():
    """Spec décision 17 : « armé depuis l'écran » — ni le gant ni une autre origine."""
    tc, _, pilotes = faire()
    tic(tc, pilotes, 1000)
    assert tc.action("armer", "gant", None, 1000) == "refusé : on arme depuis l'écran"
    assert tc._refus["code"] == "armer_hors_ecran" and tc._arme is False


def test_armer_deux_fois_ne_change_rien():
    tc, sorties, _ = arme()
    assert tc.action("armer", "ecran", None, 1010) == "" and tc._arme and roues(sorties) == []


# ---------------------------------------------------------------- le Twist (décision 17) et son plafond
@pytest.mark.parametrize("vitesse, position, twist", [
    (60, (0.0, 1.0), (0.15, 0.0)),            # 60 % (défaut) du plafond 0,25 m/s
    (100, (0.0, 1.0), (0.25, 0.0)),           # le plafond de la conf
    (100, (0.0, -1.0), (-0.25, 0.0)),         # recul
    (100, (1.0, 0.0), (0.0, -OMEGA)),         # x à droite : z négatif (REP 103, horaire)
    (100, (-1.0, 0.0), (0.0, OMEGA)),
    (20, (0.5, 0.5), (0.025, -0.08620689655172414)),
    (100, (0.0, 0.1), (0.0, 0.0)),            # dans la zone morte : nul
])
def test_twist_boitier_grave(vitesse, position, twist):
    tc, sorties, pilotes = arme()
    tc.vitesse = vitesse
    tic(tc, pilotes, 1050, position)
    assert roues(sorties)[-1][1] == pytest.approx(twist, abs=1e-12)


@pytest.mark.parametrize("position", [(0.0, 7.0), (-9.0, 0.0), (5.0, 5.0)])
def test_rien_ne_depasse_le_plafond_ni_une_position_hors_course(position):
    """Un pilote qui rendrait hors de [-1, 1] (le réel, L4d) : la consigne est bornée AVANT, le Twist
    APRÈS toute mise à l'échelle — même une vitesse manuelle aberrante n'y change rien."""
    tc, sorties, pilotes = arme()
    tc.vitesse = 400
    pilotes.manche.injecter(*position)
    tc.tic(1050)
    lin, ang = roues(sorties)[-1][1]
    assert abs(lin) <= 0.25 and abs(ang) <= OMEGA
    assert (abs(lin), abs(ang)) in ((0.25, 0.0), (0.0, OMEGA), (0.25, OMEGA))


def test_une_position_non_finie_vaut_zero():
    tc, sorties, pilotes = arme()
    pilotes.manche.injecter(float("nan"), float("inf"))
    tc.tic(1050)
    assert roues(sorties) == [ZERO]


# ---------------------------------------------------------------- les sept causes (décision 19)
def test_cause_lacher():
    tc, sorties, pilotes = arme()
    tic(tc, pilotes, 1050, (0.0, 1.0))
    sorties.clear()
    assert tc.action("lacher", "ecran", None, 1060) == ""
    assert roues(sorties) == DESARME and tc._arme is False
    assert tc.vue(1060)["flash"] == "manche désarmé : lâché" and tc.vue(1060)["ecran"] == "armer"
    for t in range(1100, 2000, 50):                             # manche toujours poussé : plus rien
        tic(tc, pilotes, t, (0.0, 1.0))
    assert roues(sorties) == DESARME


def test_cause_stop_desarme_en_premier_puis_le_stop_de_la_page_scene():
    tc, sorties, pilotes = arme()
    tic(tc, pilotes, 1050, (0.0, 1.0))
    sorties.clear()
    tc.action("stop", "gant", None, 1060)
    assert sorties == [ZERO] * 5 + [("animation", False, 0), STOP_CONSOLE, ("audio", "stop", 0)]
    tic(tc, pilotes, 1100, (0.0, 1.0))
    assert roues(sorties) == [ZERO] * 5 + [STOP_CONSOLE]


def test_cause_onglet_quitte():
    tc, sorties, pilotes = arme()
    tc.action("onglet", "ecran", "conduire", 1010)              # le même onglet : rien
    assert roues(sorties) == [] and tc._arme
    tc.action("onglet", "ecran", "jeu", 1020)
    assert roues(sorties) == DESARME and tc.vue(1020)["flash"] == "manche désarmé : onglet quitté"
    tc.action("onglet", "ecran", "maison", 1030)                # refusé : rien de plus
    assert roues(sorties) == DESARME


def test_cause_dix_secondes_au_centre():
    tc, sorties, pilotes = arme()                               # armé au centre à 1000
    for t in range(1050, 11000, 50):
        tic(tc, pilotes, t)
    assert tc._arme and set(roues(sorties)) == {ZERO}
    assert tc.vue(10950)["corps"]["compte"] == "au centre : désarmé dans 1 s"
    sorties.clear()
    tic(tc, pilotes, 11000)                                     # 10,000 s : désarmé
    assert roues(sorties) == DESARME and tc.vue(11000)["flash"] == "manche désarmé : 10 s au centre"


def test_dix_secondes_au_centre_repartent_de_zero_quand_on_pousse():
    tc, sorties, pilotes = arme()
    for t in range(1050, 5000, 50):
        tic(tc, pilotes, t)
    tic(tc, pilotes, 5000, (0.0, 0.5))                          # poussé : compte remis à zéro
    assert tc.vue(5000)["corps"]["compte"] == ""
    for t in range(5050, 15050, 50):                            # au centre depuis 5050
        tic(tc, pilotes, t)
    assert tc._arme
    tic(tc, pilotes, 15050)
    assert tc._arme is False


def test_cause_rendu_bloque_plus_d_une_seconde():
    tc, sorties, pilotes = arme()                               # rendu à 1000
    tic(tc, pilotes, 1200, (0.0, 1.0))                          # rendu à 1200
    sorties.clear()
    tic(tc, pilotes, 2201, (0.0, 1.0))                          # 1,001 s sans rendu : figé
    assert roues(sorties) == DESARME                            # aucun Twist poussé avant les zéros
    assert tc.vue(2201)["flash"] == "manche désarmé : écran figé"


def test_rendu_vieux_d_une_seconde_tout_juste_ne_desarme_pas():
    tc, sorties, pilotes = arme()
    tic(tc, pilotes, 1200, (0.0, 1.0))
    sorties.clear()
    tic(tc, pilotes, 2200, (0.0, 1.0))                          # 1,000 s : encore vivant
    assert tc._arme and roues(sorties) == [("cmd_vel_remote", (0.15, 0.0), 0)]


def test_le_twist_part_avant_le_rendu_et_le_tic_suivant_desarme():
    """Le rendu qui bloque ne retient aucune consigne : elle est partie avant lui, fraîche."""
    tc, sorties, pilotes = arme()
    ordre = []
    pilotes.ecran.afficher = lambda vue: ordre.append(("rendu", len(roues(sorties))))
    tic(tc, pilotes, 1200, (0.0, 1.0))
    assert ordre == [("rendu", 1)] and roues(sorties) == [("cmd_vel_remote", (0.15, 0.0), 0)]


# L4d-1c décision 48 : écran OU toucher en panne = « écran figé » (sans toucher, ni « Lâcher » ni le
# STOP de l'écran) ; pas de neuvième cause, pas de refus neuf.
POUSSE = ("cmd_vel_remote", (0.15, 0.0), 0)


@pytest.mark.parametrize("famille, sante", [("ecran", "erreur"), ("ecran", "absent"), ("toucher", "absent")])
def test_ecran_ou_toucher_en_panne_desarme_en_une_seconde(famille, sante):
    """Armé à 1000 (dernier rendu compté) ; la panne arrive : les rendus de 1200 à 2000 ne comptent plus,
    le Twist part jusqu'à 2000 (1,000 s), 2050 désarme « écran figé »."""
    tc, sorties, pilotes = arme()
    getattr(pilotes, famille).sante = lambda: sante
    for t in range(1050, 2001, 50):
        tic(tc, pilotes, t, (0.0, 1.0))
    assert tc._arme and roues(sorties) == [POUSSE] * 20
    sorties.clear()
    tic(tc, pilotes, 2050, (0.0, 1.0))
    assert roues(sorties) == DESARME and tc.vue(2050)["flash"] == "manche désarmé : écran figé"


@pytest.mark.parametrize("famille, sante", [("ecran", "erreur"), ("toucher", "absent")])
def test_armer_ecran_ou_toucher_en_panne_defait_au_meme_tic_avant_tout_twist(famille, sante):
    """Jamais de rendu compté : l'armement est ACCEPTÉ (aucun refus neuf), puis défait au même tic,
    avant tout Twist ; le manche poussé ensuite ne fait rien partir. L'armement arrive par la porte
    `action` : écran en `erreur`, un TOUCHER n'agit plus du tout (D45, test_d45_*)."""
    tc, sorties, pilotes = faire()
    getattr(pilotes, famille).sante = lambda: sante
    tic(tc, pilotes, 1000)
    sorties.clear()
    tc.action("armer", "ecran", None, 1000)                     # « Armer », manche au centre
    tic(tc, pilotes, 1050)
    assert roues(sorties) == DESARME and tc._arme is False
    assert tc.vue(1050)["flash"] == "manche désarmé : écran figé"
    tic(tc, pilotes, 1100, (0.0, 1.0))
    assert roues(sorties) == DESARME


def test_ecran_et_toucher_ok_le_rendu_compte_de_nouveau():
    """La panne passée, le rendu suivant compte : armer tient."""
    tc, sorties, pilotes = faire()
    pilotes.toucher.sante = lambda: "absent"
    tic(tc, pilotes, 1000)
    pilotes.toucher.sante = lambda: "ok"
    tic(tc, pilotes, 1200)
    assert tc.action("armer", "ecran", None, 1200) == ""
    sorties.clear()
    tic(tc, pilotes, 1250, (0.0, 1.0))
    assert roues(sorties) == [POUSSE] and tc._arme


def test_cause_manche_muet_a_200_ms_pres():
    tc, sorties, pilotes = arme()
    tic(tc, pilotes, 1050, (0.0, 1.0))                          # dernière position à 1050
    tic(tc, pilotes, 1250, None)                                # 200 ms : la dernière consigne tient
    assert roues(sorties) == [("cmd_vel_remote", (0.15, 0.0), 0)] * 2
    sorties.clear()
    tic(tc, pilotes, 1251, None)                                # 201 ms : muet
    assert roues(sorties) == DESARME and tc.vue(1251)["flash"] == "manche désarmé : manche muet"


def test_cause_arret_du_noeud_et_rien_au_demarrage():
    tc, sorties, _ = faire()
    tc.repos()                                                  # démarrage : désarmé, rien
    assert sorties == []
    tc, sorties, _ = arme()
    tc.repos()
    assert roues(sorties) == DESARME and tc._arme is False


def test_la_telecommande_qui_tombe_a_deja_envoye_puis_le_repos_met_a_zero():
    """Un rendu qui lève : l'exception sort du tic (le gabarit met au repos puis sort en code 1)."""
    tc, sorties, pilotes = arme()

    def casse(vue):
        raise RuntimeError("écran mort")
    pilotes.ecran.afficher = casse
    with pytest.raises(RuntimeError):
        tic(tc, pilotes, 1200, (0.0, 1.0))
    tc.repos()
    assert roues(sorties) == [("cmd_vel_remote", (0.15, 0.0), 0)] + DESARME


def test_manche_coince_une_fois_arme_seuls_stop_ou_l_onglet_l_arretent():
    """Décision 22, limite assumée par David le 29/11 : sans homme-mort, une minute poussée = une
    minute de Twist ; ni le temps ni la vitesse ne désarment."""
    tc, sorties, pilotes = arme()
    for t in range(1050, 61050, 50):
        tic(tc, pilotes, t, (0.0, 1.0))
    assert tc._arme and len(roues(sorties)) == 1200
    assert set(roues(sorties)) == {("cmd_vel_remote", (0.15, 0.0), 0)}


# ---------------------------------------------------------------- 8e cause : liaison perdue (décision 28)
def test_cause_liaison_perdue_a_1000_ms_pres():
    """Armé, manche poussé, le robot se tait : armé à 1,000 s du dernier battement, désarmé à 1,001 s
    (les zéros, jeu/console stop, le bandeau), puis plus rien sur cmd_vel_remote."""
    tc, sorties, pilotes = arme()
    for t in range(1050, 2100, 50):                             # dernier battement à 1050 ; rendus, manche
        tic(tc, pilotes, t, (0.0, 1.0), battement=(t == 1050))
    assert tc._arme and roues(sorties) == [("cmd_vel_remote", (0.15, 0.0), 0)] * 21   # 2050 : 1,000 s
    sorties.clear()
    tic(tc, pilotes, 2051, (0.0, 1.0), battement=False)         # 1,001 s : désarmé
    assert roues(sorties) == DESARME and tc._arme is False
    assert tc.vue(2051)["flash"] == "manche désarmé : liaison perdue"
    assert tc.etat(2051)[0][:2] == [{"nom": "liaison", "type": "temoin", "valeur": False, "sante": "ok"},
                                    {"nom": "manche", "type": "temoin", "valeur": False, "sante": "ok"}]
    for t in range(2100, 4000, 50):
        tic(tc, pilotes, t, (0.0, 1.0), battement=False)
    assert roues(sorties) == DESARME


def test_le_lien_revient_rien_ne_rearme_seul():
    """Le lien revient, manche toujours poussé : aucun Twist non nul ; David ramène au centre et arme."""
    tc, sorties, pilotes = arme()
    tic(tc, pilotes, 1050, (0.0, 1.0))
    tic(tc, pilotes, 2100, (0.0, 1.0), battement=False)         # désarmé : liaison perdue
    assert tc.action("armer", "ecran", None, 2100) == "refusé : arrêté à l'instant, retouche dans 1 s"
    tic(tc, pilotes, 2500, (0.0, 1.0), battement=False)
    assert tc.action("armer", "ecran", None, 3200) == "refusé : liaison perdue"
    sorties.clear()
    for t in range(3200, 6200, 50):                             # le lien revient, manche poussé
        tic(tc, pilotes, t, (0.0, 1.0))
    assert tc._arme is False and roues(sorties) == []
    assert tc.etat(6150)[0][0]["valeur"] is True                # témoin `liaison` revenu
    assert tc.action("armer", "ecran", None, 6150) == "refusé : manche pas au centre"
    tic(tc, pilotes, 6200)                                      # au centre : armer à la main
    assert tc.action("armer", "ecran", None, 6200) == ""
    tic(tc, pilotes, 6250, (0.0, 1.0))
    assert roues(sorties)[-1] == ("cmd_vel_remote", (0.15, 0.0), 0)


def test_ordre_des_causes_fige_puis_muet_puis_liaison():
    """La cause la plus proche est dite la première : écran figé, puis manche muet, puis liaison perdue
    (« 10 s au centre » vient après : la liaison tombe à 1 s, bien avant)."""
    tc, _, pilotes = arme()                                     # rendu, manche, battement à 1000
    tic(tc, pilotes, 2001, None, battement=False)               # figé, muet ET liaison perdue
    assert tc.vue(2001)["flash"] == "manche désarmé : écran figé"
    tc, _, pilotes = arme()
    for t in range(1050, 2050, 50):                             # rendus frais ; manche tu après 1800
        tic(tc, pilotes, t, None if t > 1800 else (0.0, 0.0), battement=(t == 1050))
    tc.tic(2051)                                                # muet (251 ms) ET liaison perdue (1 001 ms)
    assert tc.vue(2051)["flash"] == "manche désarmé : manche muet"


# ---------------------------------------------------------------- les faders (décision 22 bis)
@pytest.mark.parametrize("position, twist", [
    ((1.0, 1.0), (0.25, 0.0)),                # les deux en avant : tout droit, au plafond
    ((-1.0, -1.0), (-0.25, 0.0)),
    ((1.0, -1.0), (0.0, -OMEGA)),             # gauche en avant, droite en arrière : sur place, à droite
    ((-1.0, 1.0), (0.0, OMEGA)),
    ((0.5, 0.0), (0.0625, -0.21551724137931033)),   # la gauche seule : avance et tourne à droite
    ((0.05, 1.0), (0.125, 0.43103448275862066)),    # la gauche dans sa zone morte : nulle
])
def test_twist_faders_grave(position, twist):
    tc, sorties, pilotes = arme(FADERS)
    tc.vitesse = 100
    tic(tc, pilotes, 1050, position)
    assert roues(sorties)[-1][1] == pytest.approx(twist, abs=1e-12)


def test_faders_un_fader_hors_course_est_borne_avant_le_melange():
    """(3, -1) : borné à (1, -1), c'est un demi-tour sur place ; sans la borne, la moyenne (1) ferait
    avancer au plafond alors que les faders disent « tourne »."""
    tc, sorties, pilotes = arme(FADERS)
    tc.vitesse = 100
    pilotes.manche.injecter(3.0, -1.0)
    tc.tic(1050)
    assert roues(sorties)[-1][1] == (0.0, -OMEGA)


@pytest.mark.parametrize("position", [(0.5, 0.0), (0.0, 0.5), (0.5, -0.5), (0.3, 0.3)])
def test_faders_armer_exige_les_deux_au_centre(position):
    """Un fader ne revient pas au centre tout seul ; (0,5, -0,5) a une avance nulle mais n'est pas au
    centre : chaque fader est vérifié, pas leur somme."""
    tc, sorties, pilotes = faire(FADERS)
    tic(tc, pilotes, 1000, position)
    assert tc.action("armer", "ecran", None, 1000) == "refusé : faders pas au centre"
    assert tc._arme is False and roues(sorties) == []
    assert tc.vue(1000)["flash"] == "refusé : faders pas au centre"


def test_faders_laisses_en_avant_au_lacher_le_rearmement_attend_le_centre():
    tc, sorties, pilotes = arme(FADERS)
    tic(tc, pilotes, 1050, (0.6, 0.6))
    tc.action("lacher", "ecran", None, 1060)
    sorties.clear()
    for t in (1700, 1900):                                      # le robot bat toujours
        tic(tc, pilotes, t, (0.6, 0.6))
    for t in range(2100, 2300, 50):                             # après l'anti-rebond, faders en avant
        tic(tc, pilotes, t, (0.6, 0.6))
        assert tc.action("armer", "ecran", None, t) == "refusé : faders pas au centre"
    tic(tc, pilotes, 2300, (0.0, 0.6))                          # un seul revenu : toujours refusé
    assert tc.action("armer", "ecran", None, 2300) == "refusé : faders pas au centre"
    assert roues(sorties) == []
    tic(tc, pilotes, 2350, (0.0, 0.0))                          # les deux au centre : armé
    assert tc.action("armer", "ecran", None, 2350) == ""


def test_faders_l_ecran_armer_le_dit():
    tc, _, _ = faire(FADERS)
    assert tc.vue(1000)["corps"]["textes"][2] == "Pour armer : les deux faders au centre."
    tc, _, _ = faire()
    assert tc.vue(1000)["corps"]["textes"][2] == "Pour armer : le manche au centre."


# ---------------------------------------------------------------- la vue conduite
def test_vue_conduite_axes_et_compte():
    tc, _, pilotes = arme()
    assert tc.vue(1000)["corps"] == {"avance": 0, "droite": 0, "compte": "au centre : désarmé dans 10 s",
                                     "bouton": "Lâcher", "aide": "désarme le manche"}
    assert tc.vue(1999)["corps"]["compte"] == "au centre : désarmé dans 10 s"
    assert tc.vue(2000)["corps"]["compte"] == "au centre : désarmé dans 9 s"
    tic(tc, pilotes, 1050, (-0.3, 0.6))
    assert tc.vue(1050)["corps"] == {"avance": 60, "droite": -30, "compte": "", "bouton": "Lâcher",
                                     "aide": "désarme le manche"}


def test_lacher_au_toucher_de_l_ecran():
    """« Lâcher » touché une fois DESSINÉ (D45 : le doigt vise la vue affichée, rendue à 1200)."""
    tc, sorties, pilotes = arme()
    tic(tc, pilotes, 1200)
    sorties.clear()
    pilotes.toucher.injecter(400, 150)                          # la zone « Lâcher »
    tic(tc, pilotes, 1250)
    assert roues(sorties) == DESARME


# ---------------------------------------------------------------- les entrées de sim
def test_manche_sim_valide_ses_entrees_selon_le_modele():
    tc, _, pilotes = faire()
    tc.manche_sim({"x": -1, "y": 0.5}, 1000)
    assert pilotes.manche.lire() == [(-1, 0.5)]
    for faux in ({"x": 1.01, "y": 0}, {"x": 0, "y": -1.5}, {"x": True, "y": 0}, {"x": "0", "y": 0},
                 {"x": float("nan"), "y": 0}, {"gauche": 0, "droite": 0}, {"x": 0}, None):
        assert tc.manche_sim(faux, 1000) != "" and pilotes.manche.lire() == []
    assert tc._refus["code"] == "manche_illisible"
    tc, _, pilotes = faire(FADERS)
    tc.manche_sim({"gauche": 0.2, "droite": -0.2}, 1000)
    assert pilotes.manche.lire() == [(0.2, -0.2)]
    assert tc.manche_sim({"x": 0, "y": 0}, 1000) != "" and pilotes.manche.lire() == []


def test_figer_sim_valide_ses_entrees():
    tc, _, pilotes = faire()
    tc.figer_sim({"ms": 1500}, 1000)
    assert pilotes.ecran._fige_ms == 1500
    for faux in ({"ms": 0}, {"ms": 5001}, {"ms": 1.5}, {"ms": True}, {"duree": 10}, 10):
        assert tc.figer_sim(faux, 1000) != ""
    assert tc._refus["code"] == "figer_illisible"


# ---------------------------------------------------------------- anti-rebond (relecture adverse de L4b)
@pytest.mark.parametrize("cause", ["lacher", "stop", "onglet"])
def test_apres_un_desarmement_armer_est_refuse_999_ms_et_permis_a_1000(cause):
    tc, sorties, pilotes = arme()
    tic(tc, pilotes, 1050)
    {"lacher": lambda: tc.action("lacher", "ecran", None, 1100),
     "stop": lambda: tc.action("stop", "ecran", None, 1100),
     "onglet": lambda: (tc.action("onglet", "ecran", "jeu", 1100), tc.action("onglet", "ecran", "conduire", 1100))}[cause]()
    for t in (1700, 1900):                                      # le robot bat toujours
        tic(tc, pilotes, t)
    tic(tc, pilotes, 2099)
    assert tc.action("armer", "ecran", None, 2099) == "refusé : arrêté à l'instant, retouche dans 1 s"
    assert tc._refus["code"] == "rebond" and tc._arme is False
    assert tc.vue(2099)["flash"] == "refusé : arrêté à l'instant, retouche dans 1 s"
    tic(tc, pilotes, 2100)
    assert tc.action("armer", "ecran", None, 2100) == "" and tc._arme


def test_un_rebond_sur_lacher_ne_rearme_pas():
    """Le scénario du relecteur : deux contacts en (350, 120), manche au centre ; le premier sur
    « Lâcher » dessiné (rendu à 1200), le second après le rendu suivant (1400), sur l'écran Armer."""
    tc, sorties, pilotes = arme()
    tic(tc, pilotes, 1200)
    sorties.clear()
    pilotes.toucher.injecter(350, 120)
    tic(tc, pilotes, 1250)
    tic(tc, pilotes, 1400)
    pilotes.toucher.injecter(350, 120)
    tic(tc, pilotes, 1450)
    assert tc._arme is False and roues(sorties) == DESARME
    tic(tc, pilotes, 1500, (0.0, 1.0))
    assert roues(sorties) == DESARME                            # manche poussé : rien ne part


def test_apres_stop_go_est_refuse_999_ms_et_permis_a_1000():
    """Le pied passe de STOP à GO au même endroit : un second contact n'envoie pas GO."""
    tc, sorties, pilotes = faire()
    tc.action("stop", "ecran", None, 1500)
    sorties.clear()
    tc.battement(2400)                                          # le robot bat toujours
    assert tc.action("go", "ecran", None, 2499) == "refusé : arrêté à l'instant, retouche dans 1 s"
    assert sorties == []
    assert tc.action("go", "ecran", None, 2500) == ""
    assert ("jeu/console", {"cmd": "go"}, 0) in sorties


def test_ecran_en_erreur_le_pied_desarme_le_manche_puis_stop():
    """Décision 72 : écran en `erreur`, manche armé ; un contact ailleurs ne fait rien (le Twist nul
    continue) ; un contact dans la bande du pied suit le chemin du STOP : désarmement d'abord (décision 12)."""
    tc, sorties, pilotes = arme()
    pilotes.ecran.sante = lambda: "erreur"
    pilotes.toucher.injecter(165, 120)
    tic(tc, pilotes, 1050)
    assert tc._arme is True and roues(sorties) == [ZERO]
    sorties.clear()
    pilotes.toucher.injecter(10, 300)
    tic(tc, pilotes, 1100)
    assert tc._arme is False
    assert sorties == [ZERO] * 5 + [("animation", False, 0), STOP_CONSOLE, ("audio", "stop", 0)]


def test_go_n_est_pas_retenu_sans_stop_ni_desarmement():
    tc, sorties, _ = faire()
    assert tc.action("go", "ecran", None, 1001) == ""


# ---------------------------------------------------------------- positions illisibles
@pytest.mark.parametrize("illisible", [(None, 0.5), (0.5, None), (True, 0.0), ("0", 0.0), (0.1,), None])
def test_une_position_illisible_ne_compte_pas_le_manche_devient_muet(illisible):
    """Un pilote réel qui rend None (fader débranché) : ni exception qui tuerait le nœud, ni
    consigne ; le manche est muet et désarme au bout de 200 ms."""
    tc, sorties, pilotes = arme(FADERS)
    tic(tc, pilotes, 1050, (0.0, 0.0))                          # dernière position lisible à 1050
    pilotes.manche._file.append(illisible)
    tc.tic(1250)
    assert tc._arme and roues(sorties) == [ZERO, ZERO]
    pilotes.manche._file.append(illisible)
    tc.tic(1251)
    assert roues(sorties) == [ZERO, ZERO] + DESARME
    assert tc.vue(1251)["flash"] == "manche désarmé : manche muet"


# ---------------------------------------------------------------- un signal au milieu des envois
def test_desarmement_interrompu_le_repos_refait_tout():
    """Le gabarit lève KeyboardInterrupt n'importe où (signal pris par Python) : si c'est au milieu
    des cinq zéros, le manche est encore armé et le repos renvoie les zéros et le stop."""
    tc, sorties, pilotes = arme()
    envoyes = []

    def publier(topic, valeur, duree_ms=0):
        if len(envoyes) == 2:
            raise KeyboardInterrupt
        envoyes.append((topic, valeur, duree_ms))
    tc.publier = publier
    with pytest.raises(KeyboardInterrupt):
        tc.action("lacher", "ecran", None, 1060)
    assert tc._arme
    tc.publier = lambda t, v, d=0: sorties.append((t, v, d))
    tc.repos()
    assert roues(sorties) == DESARME and tc._arme is False


def test_stop_interrompu_le_repos_refait_tout():
    tc, sorties, pilotes = arme()
    compte = []

    def publier(topic, valeur, duree_ms=0):
        compte.append(topic)
        if topic == "animation":
            raise KeyboardInterrupt
    tc.publier = publier
    with pytest.raises(KeyboardInterrupt):
        tc.action("stop", "ecran", None, 1060)
    assert tc._arme
    tc.publier = lambda t, v, d=0: sorties.append((t, v, d))
    tc.repos()
    assert roues(sorties) == DESARME

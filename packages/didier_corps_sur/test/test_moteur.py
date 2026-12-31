"""moteur : le corps sûr assemblé — séquence des appels, ZÉRO ANTICIPÉ, état, diagnostics (A0-4).

Configurations RÉELLES des machines (machines/sim/robot/corps_sur.yaml, machines/robot/corps_sur.yaml).
Attendus écrits EN DUR. Balayages synthétiques : 500 rayons, rayon 0 = devant (angle 0),
pas 0,72° ; horloge du nœud injectée ; un balayage toutes les 0,1 s, stamp = instant de réception
moins 0,02 s (âge 20 ms, sous la borne de 0,25 s).
"""
import copy
import dataclasses
import json
import math

import pytest
import yaml

from conftest import MONO
from didier_corps_sur.moteur import CorpsSur, Sortie, arrondir_d_min
from didier_corps_sur.reglages import reglages_depuis

SIM_YAML = MONO / "machines" / "sim" / "robot" / "corps_sur.yaml"
ROBOT_YAML = MONO / "machines" / "robot" / "corps_sur.yaml"
N = 500
INC = 2 * math.pi / N


def donnees(chemin):
    return yaml.safe_load(chemin.read_text(encoding="utf-8"))


def corps(chemin=SIM_YAML, **surcharges):
    """Corps du fichier d'une machine, lidar ramené en (0,33 ; 0), la pose du package : toutes les
    distances de ces épreuves sont écrites pour elle (la sim l'a en 0,19 depuis T206)."""
    data = copy.deepcopy(donnees(chemin))
    data["lidar"]["x"] = 0.33
    for cle, valeur in surcharges.items():
        noeud = data
        *tete, fin = cle.split("__")
        for c in tete:
            noeud = noeud[c]
        noeud[fin] = valeur
    return CorpsSur(reglages_depuis(data, "43"))


def balayage(c, t, points=()):
    """Un balayage reçu à t ; `points` = [(indice de rayon, distance)]. Une seule horloge (comme
    en sim) : heure du nœud = horloge des délais."""
    d = [math.inf] * N
    for i, r in points:
        d[i] = r
    return c.balayage(t, t - 0.02, 0.0, INC, d, heure_s=t)


def armer(c, de=0.0, a=1.0):
    """Balayages vides à 10 Hz de `de` à `a` inclus : sain depuis `de`, ARME à `de` + 1,0."""
    for k in range(round(de * 10), round(a * 10) + 1):
        balayage(c, k / 10)


# Un point à 0,56 m devant le lidar (0,33 ; 0) : (0,89 ; 0), à 0,59 m de la caisse → ARRET.
DEVANT_0_59 = [(0, 0.56)]


def test_demarrage_refuse_tout():
    c = corps()
    assert c.consigne("follow", 0.0, 0.3, 0.0) == [Sortie("follow", 0.0, 0.0, "DEMARRAGE")]
    assert c.etat(0.0)["etat"] == "DEMARRAGE"
    assert c.etat(0.0)["cause"] == "capteur_absent"


def test_arme_apres_une_seconde_saine_puis_laisse_passer():
    c = corps()
    armer(c, 0.0, 0.9)
    assert c.etat(0.9)["etat"] == "DEMARRAGE"
    balayage(c, 1.0)
    assert c.etat(1.0)["etat"] == "ARME"
    assert c.consigne("follow", 1.05, 0.3, 0.0) == [Sortie("follow", 0.3, 0.0, None)]


def test_zero_anticipe_sur_les_seuls_canaux_actifs():
    c = corps()
    c.consigne("web", 0.0, 0.2, 0.0)            # vieille de 1,1 s au moment de l'arrêt : muette
    armer(c)
    c.consigne("follow", 1.05, 0.3, 0.0)
    c.consigne("anim", 1.06, 0.4, 0.0)
    # Le balayage qui voit l'obstacle publie LUI-MÊME le zéro, sans attendre la source.
    assert balayage(c, 1.1, DEVANT_0_59) == [Sortie("anim", 0.0, 0.0, "ARRET"),
                                             Sortie("follow", 0.0, 0.0, "ARRET")]
    # Une seule fois : au passage en blocage, pas à chaque balayage.
    assert balayage(c, 1.2, DEVANT_0_59) == []
    assert c.consigne("follow", 1.25, 0.3, 0.0) == [Sortie("follow", 0.0, 0.0, "ARRET")]


def test_canal_actif_jusqu_a_une_seconde():
    c = corps()
    armer(c)
    c.consigne("follow", 1.0, 0.3, 0.0)
    for k in range(11, 20):
        balayage(c, k / 10)
    # 0,99 s après la dernière demande : encore actif (fenêtre = 2 × le délai du mux).
    assert balayage(c, 1.99, DEVANT_0_59) == [Sortie("follow", 0.0, 0.0, "ARRET")]
    d = corps()
    armer(d)
    d.consigne("follow", 1.0, 0.3, 0.0)
    for k in range(11, 21):
        balayage(d, k / 10)
    # 1,01 s après : muet, aucun zéro (le mux l'a déjà oublié depuis 0,5 s).
    assert balayage(d, 2.01, DEVANT_0_59) == []


def test_reprise_apres_trois_balayages_degages():
    c = corps()
    armer(c)
    balayage(c, 1.1, DEVANT_0_59)
    balayage(c, 1.2)
    balayage(c, 1.3)
    assert c.consigne("follow", 1.35, 0.3, 0.0) == [Sortie("follow", 0.0, 0.0, "ARRET")]
    balayage(c, 1.4)
    assert c.consigne("follow", 1.45, 0.3, 0.0) == [Sortie("follow", 0.3, 0.0, None)]


def test_ralenti_puis_plafond():
    c = corps()
    armer(c)
    # 0,57 m devant le lidar + 0,33 : (1,20 ; 0) → 0,90 m de la caisse : RALENTI.
    balayage(c, 1.1, [(0, 0.87)])
    assert c.consigne("follow", 1.15, 0.3, 0.0) == [Sortie("follow", 0.15, 0.0, None)]
    assert c.consigne("follow", 1.16, 0.8, 0.0) == [Sortie("follow", 0.25, 0.0, None)]


def test_capteur_perdu_au_tic_zero_et_verrou():
    c = corps()
    armer(c)
    c.consigne("follow", 1.05, 0.3, 0.0)
    assert c.tic(1.25) == []
    assert c.tic(1.35) == [Sortie("follow", 0.0, 0.0, "VERROU")]
    assert (c.etat(1.35)["etat"], c.etat(1.35)["cause"]) == ("VERROU", "capteur_perdu")


def test_verrou_ne_se_leve_que_par_rearmement():
    c = corps()
    armer(c)
    c.tic(1.35)
    armer(c, 2.0, 3.5)
    assert c.etat(3.5)["etat"] == "VERROU"
    assert c.consigne("follow", 3.55, 0.3, 0.0) == [Sortie("follow", 0.0, 0.0, "VERROU")]
    assert c.rearmer(3.56) == (True, "réarmé", [])
    assert c.consigne("follow", 3.57, 0.3, 0.0) == [Sortie("follow", 0.3, 0.0, None)]


def test_rearmement_refuse_capteur_sain_depuis_0_9_s():
    c = corps()
    armer(c)
    c.tic(1.35)
    armer(c, 2.0, 2.9)
    assert c.rearmer(2.9) == (False, "capteur sain depuis moins de 1.0 s", [])


def test_e_stop_zero_verrou_puis_rearmement_apres_relache():
    c = corps()
    armer(c)
    c.consigne("web", 1.05, 0.2, 0.0)
    assert c.e_stop(True, 1.06) == [Sortie("web", 0.0, 0.0, "VERROU")]
    assert c.etat(1.06)["cause"] == "e_stop"
    assert c.rearmer(1.07) == (False, "cause présente : e_stop", [])
    c.e_stop(False, 1.08)
    assert c.consigne("web", 1.09, 0.2, 0.0) == [Sortie("web", 0.0, 0.0, "VERROU")]
    assert c.rearmer(1.09) == (True, "réarmé", [])


def test_le_zero_part_aux_autres_canaux_quand_le_blocage_nait_pendant_une_demande():
    c = corps()
    armer(c)
    c.consigne("anim", 1.05, 0.4, 0.0)
    # Le capteur est périmé quand la demande follow arrive : le tic de la demande verrouille,
    # anim reçoit son zéro AVANT la sortie (nulle) de follow.
    assert c.consigne("follow", 1.35, 0.3, 0.0) == [Sortie("anim", 0.0, 0.0, "VERROU"),
                                                    Sortie("follow", 0.0, 0.0, "VERROU")]


def test_balayage_fige_ne_nourrit_pas_le_capteur():
    """Un republieur figé (même stamp, reçu de plus en plus tard) ne prouve pas que le lidar vit."""
    c = corps()
    armer(c)                                   # dernier balayage valide : reçu 1,0, stamp 0,98
    c.consigne("follow", 1.05, 0.3, 0.0)
    for t in (1.1, 1.2):
        c.balayage(t, 0.98, 0.0, INC, [math.inf] * N, heure_s=t)
    assert c.tic(1.25) == []
    assert c.tic(1.35) == [Sortie("follow", 0.0, 0.0, "VERROU")]
    assert c.etat(1.35)["cause"] == "capteur_perdu"


def test_un_stamp_d_une_heure_d_avance_ne_bloque_que_son_balayage():
    """T89 : refusé « futur », il n'est pas retenu ; les balayages justes qui suivent nourrissent."""
    c = corps()
    armer(c)                                   # sain jusqu'à 1,0
    c.balayage(1.1, 3601.1, 0.0, INC, [math.inf] * N, heure_s=1.1)
    for t in (1.2, 1.3, 1.4, 1.5):
        balayage(c, t)
        assert c.tic(t) == []
    assert c.etat(1.5)["etat"] == "ARME"


def test_balayage_trop_vieux_ne_nourrit_pas_mais_arrete():
    """Invalide (âge 0,30 s > 0,25) : ne nourrit pas le chien de garde, mais l'obstacle qu'il
    montre fait ENTRER en ARRET (zéro anticipé)."""
    c = corps()
    armer(c)
    c.consigne("follow", 1.05, 0.3, 0.0)
    d = [math.inf] * N
    d[0] = 0.56
    assert c.balayage(1.1, 0.80, 0.0, INC, d, heure_s=1.1) == [Sortie("follow", 0.0, 0.0, "ARRET")]
    # 1,35 − 1,0 > 0,30 : le balayage trop vieux n'a rien nourri, VERROU. Le point (0,89 ; 0) est à
    # 0,79 m de l'essieu : l'ARRET laissait encore passer un pivot (cercle libre, T90-a) ; le VERROU
    # aggrave le blocage, d'où un SECOND zéro (le premier ne coupait que l'avance).
    assert c.tic(1.35) == [Sortie("follow", 0.0, 0.0, "VERROU")]
    assert c.etat(1.35)["etat"] == "VERROU"


def test_l_age_a_la_reception_se_lit_a_l_heure_du_noeud_pas_a_la_monotone():
    """T18 (L5-1) : hors sim, t est la monotone (quelques centaines de secondes depuis le démarrage),
    le `stamp` une heure système. L'âge compare le stamp à `heure_s` : frais à 0,02 s, il nourrit le
    capteur ; vieux de 0,26 s (> 0,25), il ne nourrit rien — son stamp est pourtant postérieur au
    précédent, l'âge est la SEULE cause du refus. La péremption, elle, suit t."""
    c = corps()
    heure = 1_700_000_000.0
    for k in range(11):                                     # t = 500,0 … 501,0 ; frais
        t = 500.0 + k / 10
        c.balayage(t, heure + k / 10 - 0.02, 0.0, INC, [math.inf] * N, heure_s=heure + k / 10)
    assert c.etat(501.0)["etat"] == "ARME"
    c.consigne("follow", 501.05, 0.3, 0.0)
    # Reçu à 501,25 (heure + 1,25), stamp heure + 0,99 > heure + 0,98 : croissant, mais trop vieux.
    c.balayage(501.25, heure + 0.99, 0.0, INC, [math.inf] * N, heure_s=heure + 1.25)
    assert c.tic(501.25) == []
    assert c.tic(501.35) == [Sortie("follow", 0.0, 0.0, "VERROU")]   # 501,35 − 501,0 > 0,30


def test_pause_duree_zero_anticipe_aux_autres_canaux():
    c = corps(ROBOT_YAML)
    armer(c)
    for k in range(0, 58):
        t = round(1.03 + 0.07 * k, 2)
        balayage(c, t)
        c.consigne("follow", t, 0.2, 0.0)
    # Dernière demande follow à 5,02 (3,99 s de mouvement) ; web demande au même instant.
    assert c.consigne("web", 5.02, 0.1, 0.0) == [Sortie("web", 0.1, 0.0, None)]
    # Le tic du balayage de 5,09 voit 4,06 s de mouvement : zéro anticipé sur les DEUX canaux actifs.
    assert balayage(c, 5.09) == [Sortie("follow", 0.0, 0.0, "PAUSE_DUREE"),
                                 Sortie("web", 0.0, 0.0, "PAUSE_DUREE")]
    assert c.consigne("follow", 5.09, 0.2, 0.0) == [Sortie("follow", 0.0, 0.0, "PAUSE_DUREE")]


def test_consigne_non_finie():
    c = corps()
    armer(c)
    assert c.consigne("follow", 1.05, math.nan, 0.0) == [Sortie("follow", 0.0, 0.0, "consigne_invalide")]
    assert c.consigne("follow", 1.06, 0.1, math.inf) == [Sortie("follow", 0.0, 0.0, "consigne_invalide")]


def test_canal_inconnu_refuse():
    with pytest.raises(ValueError):
        corps().consigne("remote", 0.0, 0.1, 0.0)


def test_sim_recul_refuse_tour_tolere():
    c = corps()
    armer(c)
    assert c.consigne("anim", 1.05, -0.4, 0.0) == [Sortie("anim", 0.0, 0.0, "recul_aveugle")]
    # Tour toléré en sim (décision du 18/11) : plafonné à min(3,2 ; w_max_aveugle 1,0).
    assert c.consigne("anim", 1.06, 0.4, 2.0) == [Sortie("anim", 0.2, 1.0, None)]


def test_robot_tour_refuse_vitesse_plafonnee():
    c = corps(ROBOT_YAML)
    armer(c)
    assert c.consigne("follow", 1.05, 0.0, 0.3) == [Sortie("follow", 0.0, 0.0, "tour_aveugle")]
    assert c.consigne("follow", 1.06, 0.4, 0.0) == [Sortie("follow", 0.25, 0.0, None)]


def test_arriere_vu_obstacle_derriere_pendant_le_recul():
    """CS5, seconde moitié, au niveau du moteur : la pose A de la sim ne voit pas l'arrière."""
    c = corps(lidar__masques_deg=[])
    assert c.vue == {"avant": True, "arriere": True, "flanc_g": True, "flanc_d": True}
    armer(c)
    assert c.consigne("anim", 1.05, -0.4, 0.0) == [Sortie("anim", -0.4, 0.0, None)]
    # Rayon 250 = angle π : (0,33 − 1,40 ; 0) = (−1,07 ; 0), à 0,50 m de l'arrière de la caisse.
    assert balayage(c, 1.1, [(250, 1.40)]) == [Sortie("anim", 0.0, 0.0, "ARRET")]


def test_pause_duree_robot():
    """Durée bornée 4,0 s (robot) : demandes et balayages toutes les 0,07 s à partir de 1,03
    (aucun instant pile sur le seuil) ; la sortie part à 1,03, la pause tombe à 1,03 + 4,06."""
    c = corps(ROBOT_YAML)
    armer(c)
    sorties = []
    for k in range(0, 62):
        t = round(1.03 + 0.07 * k, 2)
        balayage(c, t)
        sorties.append((t, c.consigne("follow", t, 0.2, 0.0)[-1]))
    passes = [t for t, s in sorties if s.v == 0.2]
    coupees = [t for t, s in sorties if s.motif == "PAUSE_DUREE"]
    assert (passes[0], passes[-1], coupees[0], len(passes)) == (1.03, 5.02, 5.09, 58)
    assert c.etat(5.1)["zone"] == "PAUSE_DUREE"
    # Reprise : toutes les entrées nulles pendant 1,0 s (pause_s), pas avant.
    t = 5.40
    for k in range(0, 16):
        t = round(5.40 + 0.07 * k, 2)
        balayage(c, t)
        c.consigne("follow", t, 0.0, 0.0)
    assert t == 6.45
    balayage(c, 6.46)
    assert c.consigne("follow", 6.46, 0.2, 0.0) == [Sortie("follow", 0.2, 0.0, None)]


def test_etat_publie_sim_arme():
    c = corps()
    armer(c)
    assert json.loads(c.etat_json(1.0)) == {
        "etat": "ARME", "cause": "", "zone": "LIBRE", "d_min_m": None,
        "vue": {"avant": True, "arriere": False, "flanc_g": False, "flanc_d": False},
        "superviseur": "non_exige", "temoin": "non_exige", "terrain": "sim", "pivot_possible": True}
    balayage(c, 1.1, [(0, 0.87)])
    assert c.etat(1.1)["d_min_m"] == 0.9
    assert c.etat(1.1)["zone"] == "RALENTI"


def test_arrondi_d_min_a_5_cm():
    assert [arrondir_d_min(d) for d in (0.72, 0.738, 0.59, 0.0, math.inf)] == [0.7, 0.75, 0.6, 0.0, None]


def test_diagnostics_niveaux():
    sim = corps()
    assert sim.diagnostic(0.0, None).niveau == 1            # DEMARRAGE : WARN
    armer(sim)
    d = sim.diagnostic(1.0, 0.0021)
    assert (d.niveau, d.message) == (0, "ARME, zone LIBRE")
    valeurs = dict(d.valeurs)
    assert (valeurs["rayons"], valeurs["points_valides"], valeurs["duree_rappel_scan_max_ms"]) == ("500", "0", "2.10")
    sim.consigne("anim", 1.05, -0.4, 0.0)
    assert dict(sim.diagnostic(1.05, None).valeurs)["refus_anim"] == "recul_aveugle"
    sim.tic(1.4)
    assert sim.diagnostic(1.4, None).niveau == 2            # VERROU : ERROR
    robot = corps(ROBOT_YAML)
    armer(robot)
    d = robot.diagnostic(1.0, None)
    assert (d.niveau, d.message) == (1, "ARME, zone LIBRE ; non exigé(s) : superviseur, temoin")


def test_superviseur_exige_battement_coupe():
    c = corps(ROBOT_YAML, superviseur__exige=True)
    armer(c)
    assert (c.etat(1.0)["etat"], c.etat(1.0)["cause"]) == ("DEMARRAGE", "superviseur_absent")
    for k in range(11, 21):
        c.battement(k / 10)
        balayage(c, k / 10)
    assert c.etat(2.0)["etat"] == "ARME"
    # Battement coupé à 2,0 : le capteur vit, la source demande ; présent jusqu'à 3,0 inclus.
    # L'horloge ne fait qu'avancer (avant T82, la boucle allait à 3,0 puis le tic reculait à 2,95).
    for k in range(21, 30):
        balayage(c, k / 10)
        c.consigne("follow", k / 10, 0.2, 0.0)
    assert c.tic(2.95) == []
    assert c.etat(3.0)["superviseur"] == "present"
    assert c.etat(3.05)["superviseur"] == "absent"
    assert c.tic(3.05) == [Sortie("follow", 0.0, 0.0, "VERROU")]
    assert (c.etat(3.05)["etat"], c.etat(3.05)["cause"]) == ("VERROU", "superviseur_perdu")


# --- T69 (T60 suite, 06/12) : survivants de la mutation de moteur.py ----------------------------

def test_sortie_et_diagnostic_figes():
    with pytest.raises(dataclasses.FrozenInstanceError):
        Sortie("follow", 0.0, 0.0, None).v = 0.5
    with pytest.raises(dataclasses.FrozenInstanceError):
        corps().diagnostic(0.0, None).niveau = 0


def test_canal_inconnu_message():
    with pytest.raises(ValueError) as e:
        corps().consigne("remote", 0.0, 0.1, 0.0)
    assert str(e.value) == "corps_sur : canal inconnu 'remote'"


def test_canal_actif_borne_exacte_une_seconde_pile():
    # Demande à 1,0, blocage à 2,0 : 1,0 s PILE, le canal n'est plus actif (« moins de 1,0 s »).
    c = corps()
    armer(c)
    c.consigne("follow", 1.0, 0.3, 0.0)
    for k in range(11, 20):
        balayage(c, k / 10)
    assert balayage(c, 2.0, DEVANT_0_59) == []


def _rouler(c, de_k, a_k, v=0.2, w=0.0, canal="follow"):
    """Balayage vide puis consigne toutes les 0,07 s à partir de 1,03 (k de `de_k` à `a_k`
    inclus) → [(t, sortie, zone publiée après la consigne)]."""
    suite = []
    for k in range(de_k, a_k + 1):
        t = round(1.03 + 0.07 * k, 2)
        balayage(c, t)
        s = c.consigne(canal, t, v, w)[-1]
        suite.append((t, s, c.etat(t)["zone"]))
    return suite


def test_sortie_nulle_arrete_le_compte_de_duree():
    # Une consigne nulle (donc une sortie nulle) n'est pas du mouvement : 2 s de marche puis 3 s
    # de zéros ne font jamais PAUSE_DUREE (4,0 s), et la marche reprend aussitôt.
    c = corps(duree__duree_max_mouvement_s=4.0)
    armer(c)
    marche = _rouler(c, 0, 28)                                 # 1,03 → 2,99
    assert {(s, z) for _, s, z in marche} == {(Sortie("follow", 0.2, 0.0, None), "LIBRE")}
    arret = _rouler(c, 29, 71, v=0.0)                          # 3,06 → 6,00
    assert {(s, z) for _, s, z in arret} == {(Sortie("follow", 0.0, 0.0, None), "LIBRE")}
    assert _rouler(c, 72, 72)[0][1:] == (Sortie("follow", 0.2, 0.0, None), "LIBRE")


def test_un_tour_sur_place_compte_comme_mouvement():
    # Sim : le tour est toléré (w plafonné) ; v nul, w non nul = mouvement, la durée DE PIVOT le
    # borne (T90-a) — posée ici à 4,0 s pour garder les chiffres d'A0-4.
    c = corps(duree__duree_max_mouvement_s=4.0, duree__duree_max_pivot_s=4.0)
    armer(c)
    suite = _rouler(c, 0, 61, v=0.0, w=0.5)
    passes = [t for t, s, _ in suite if s == Sortie("follow", 0.0, 0.5, None)]
    coupees = [t for t, s, _ in suite if s.motif == "PAUSE_DUREE"]
    assert (passes[0], passes[-1], coupees[0], len(passes)) == (1.03, 5.02, 5.09, 58)


def test_le_zero_anticipe_compte_comme_sortie_nulle():
    # 3,85 s de marche, ARRET à 4,95 : le zéro anticipé est noté comme sortie NULLE ; à 5,1 la zone
    # publiée reste ARRET (pas PAUSE_DUREE : à l'arrêt, la durée ne coupe rien).
    # Revue Fable C1 (07/12), CHANGÉ en connaissance de cause : ce zéro ne remet PLUS le compte à
    # zéro. Avant, toute reprise après lui recommençait 4 s neuves : une zone qui oscille laissait
    # rouler (ou tourner) sans fin. Le compte ne repart qu'après pause_s (1,0 s) immobile ; une
    # reprise à 5,25 (voie libre au 3e balayage) est donc à 4,22 s du début : PAUSE_DUREE.
    c = corps(duree__duree_max_mouvement_s=4.0)
    armer(c)
    _rouler(c, 0, 55)                                          # 1,03 → 4,88
    assert balayage(c, 4.95, DEVANT_0_59) == [Sortie("follow", 0.0, 0.0, "ARRET")]
    assert c.tic(5.1) == []
    assert c.etat(5.1)["zone"] == "ARRET"
    for t in (5.0, 5.1, 5.2):
        balayage(c, t)
    # La consigne relance le compte de durée, déjà à 4,22 s : un zéro la REMPLACE (revue externe 1.7 ;
    # avant, l'avance partait, puis son zéro).
    assert c.consigne("follow", 5.25, 0.2, 0.0) == [Sortie("follow", 0.0, 0.0, "PAUSE_DUREE")]


def test_un_balayage_date_du_futur_ne_condamne_pas_les_suivants():
    """T309 : son stamp était retenu, tous les vrais balayages devenaient « non croissants » : VERROU."""
    c = corps()
    armer(c)
    assert c.balayage(1.05, 9999.0, 0.0, INC, [math.inf] * N, heure_s=1.05) == []
    for t in (1.1, 1.2, 1.3, 1.4, 1.5):
        balayage(c, t)
        assert c.etat(t)["etat"] == "ARME"


def test_c1_zone_qui_oscille_le_pivot_reste_borne_a_12_s():
    """Revue Fable C1 : obstacle tantôt à 0,55 m (ARRET, cercle libre), tantôt à 0,87 m (RALENTI),
    toutes les 4 s ; pivot pur demandé sans arrêt (robot, pivots ouverts). Chaque entrée en ARRET
    émet un zéro anticipé, suivi de la reprise à la consigne d'après : ce zéro ne relance pas le
    compte. Pause au-delà de 12 s du début (1,03 + 12,04 = 13,07). Avant : 1013° en 60 s (relecture,
    oscillation de 8 s) ; ici, sans la correction, aucune pause avant 21,96."""
    c = corps(ROBOT_YAML, couverture__angulaire_aveugle_autorise=True)
    armer(c)
    coupees, zeros = [], 0
    for k in range(0, 300):                                    # 1,03 → 21,96
        t = round(1.03 + 0.07 * k, 2)
        proche = int((t - 1.03) // 4) % 2 == 0
        z = balayage(c, t, [(0, 0.52)] if proche else [(0, 0.84)])
        zeros += len(z) if t < 13.07 else 0
        s = c.consigne("follow", t, 0.0, 0.3)[-1]
        if s.motif == "PAUSE_DUREE":
            coupees.append(t)
    assert zeros == 1                                          # l'entrée en ARRET de 9,08, pivot actif
    assert coupees[0] == 13.07


def test_temoin_exige_absent_puis_ok_a_la_borne_puis_perdu():
    # Témoin dans le masque arrière (rayons 249-251, autour de 180°) à 0,30 m ; 3 points exigés.
    c = corps(lidar__temoin__exige=True, lidar__temoin__secteur_deg=[170.0, 190.0],
              lidar__temoin__distance_m=[0.2, 0.4], lidar__temoin__points_min=3)
    assert c.etat(0.0)["temoin"] == "absent"                   # aucun balayage encore
    balayage(c, 0.0, [(249, 0.3), (250, 0.3)])
    assert c.etat(0.0)["temoin"] == "absent"                   # 2 points < 3
    balayage(c, 0.1, [(249, 0.3), (250, 0.3), (251, 0.3)])
    assert c.etat(0.1)["temoin"] == "ok"                       # 3 points pile
    balayage(c, 0.2)
    assert c.etat(0.2)["temoin"] == "absent"                   # perdu de nouveau


VUE_SIM = '{"avant": true, "arriere": false, "flanc_g": false, "flanc_d": false}'


def test_diagnostic_complet_avant_tout_balayage():
    d = corps().diagnostic(0.0, None)
    assert (d.niveau, d.message) == (1, "DEMARRAGE capteur_absent, zone ARRET")   # ARRET avant tout balayage
    assert d.valeurs == (
        ("etat", '"DEMARRAGE"'), ("cause", '"capteur_absent"'), ("zone", '"ARRET"'),
        ("d_min_m", "null"), ("vue", VUE_SIM), ("superviseur", '"non_exige"'),
        ("temoin", '"non_exige"'), ("terrain", '"sim"'), ("pivot_possible", "false"),
        ("age_dernier_balayage_s", "null"), ("rayons", "0"), ("points_valides", "0"),
        ("motifs_balayage", '["aucun_balayage"]'), ("duree_rappel_scan_max_ms", "null"),
        ("refus_anim", ""), ("refus_follow", ""), ("refus_web", ""))


def test_diagnostic_complet_arme():
    c = corps()
    armer(c)
    c.consigne("anim", 1.05, -0.4, 0.0)                        # refusé : recul_aveugle
    # Un point à 2,00 m devant le lidar : (2,33 ; 0), à 2,03 m de la caisse → 2,05 publié.
    balayage(c, 1.1, [(0, 2.0)])
    d = c.diagnostic(1.25, 0.5)
    assert (d.niveau, d.message) == (0, "ARME, zone LIBRE")
    assert d.valeurs == (
        ("etat", '"ARME"'), ("cause", '""'), ("zone", '"LIBRE"'),
        ("d_min_m", "2.05"), ("vue", VUE_SIM), ("superviseur", '"non_exige"'),
        ("temoin", '"non_exige"'), ("terrain", '"sim"'), ("pivot_possible", "true"),
        ("age_dernier_balayage_s", "0.150"), ("rayons", "500"), ("points_valides", "1"),
        ("motifs_balayage", "[]"), ("duree_rappel_scan_max_ms", "500.00"),
        ("refus_anim", "recul_aveugle"), ("refus_follow", ""), ("refus_web", ""))


def test_une_consigne_refusee_ne_compte_pas_comme_mouvement():
    # Recul demandé 5 s (refusé en sim : arrière non vu) : la sortie est NULLE alors que l'entrée
    # insiste ; ce n'est pas du mouvement, aucune PAUSE_DUREE, la marche avant passe aussitôt.
    c = corps(duree__duree_max_mouvement_s=4.0)
    armer(c)
    refus = _rouler(c, 0, 71, v=-0.4, canal="anim")            # 1,03 → 6,00
    assert {(s, z) for _, s, z in refus} == {(Sortie("anim", 0.0, 0.0, "recul_aveugle"), "LIBRE")}
    assert _rouler(c, 72, 72, v=0.4, canal="anim")[0][1:] == (Sortie("anim", 0.4, 0.0, None), "LIBRE")


# --- T69, compléments de la relecture (06/12) : flux répétés -------------------------------------

def test_second_arret_second_zero_anticipe():
    c = corps()
    armer(c)
    for debut in (1.1, 1.5):
        c.consigne("follow", round(debut - 0.05, 2), 0.3, 0.0)
        assert balayage(c, debut, DEVANT_0_59) == [Sortie("follow", 0.0, 0.0, "ARRET")]
        for k in (1, 2, 3):                                     # trois balayages dégagés
            balayage(c, round(debut + k / 10, 1))
        assert c.consigne("follow", round(debut + 0.35, 2), 0.3, 0.0) == [Sortie("follow", 0.3, 0.0, None)]


def test_seconde_bascule_en_verrou_second_zero_anticipe():
    c = corps()
    armer(c)
    for perte, reprise in ((1.0, 2.0), (3.0, 4.0)):
        c.consigne("follow", perte + 0.05, 0.3, 0.0)
        assert c.tic(perte + 0.35) == [Sortie("follow", 0.0, 0.0, "VERROU")]
        armer(c, reprise, reprise + 1.0)
        assert c.rearmer(reprise + 1.0) == (True, "réarmé", [])
        assert c.etat(reprise + 1.0)["etat"] == "ARME"


def test_le_battement_rend_ses_zeros_anticipes():
    # Le battement réévalue la garde : si c'est lui qui voit le capteur périmé, SON appel porte
    # le zéro anticipé (le nœud le publie), sans attendre le tic.
    c = corps(superviseur__exige=True)
    for k in range(0, 11):
        c.battement(k / 10)
        balayage(c, k / 10)
    assert c.etat(1.0)["etat"] == "ARME"
    c.consigne("follow", 1.05, 0.3, 0.0)
    assert c.battement(1.35) == [Sortie("follow", 0.0, 0.0, "VERROU")]
    assert c.etat(1.35)["cause"] == "capteur_perdu"


# --- T82 / T83 (06/12) : horloge des délais qui recule, zéro du réarmement ---------------------

def test_t82_horloge_qui_recule_verrouille_capteur_mort():
    # Sim : /clock remis à zéro sans relancer corps_sur, lidar mort. Le dernier balayage (10,0)
    # est daté dans le FUTUR de l'horloge revenue à 0,5 : capteur perdu, zéro et verrou.
    c = corps()
    armer(c, 9.0, 10.0)
    c.consigne("follow", 10.0, 0.3, 0.0)
    assert c.tic(0.5) == [Sortie("follow", 0.0, 0.0, "VERROU")]
    assert (c.etat(0.5)["etat"], c.etat(0.5)["cause"]) == ("VERROU", "capteur_perdu")


def test_t83_rearmement_qui_voit_le_capteur_perime_rend_son_zero():
    # Aucun tic entre 1,05 et 1,35 : c'est le réarmement qui voit le capteur périmé ; son zéro
    # anticipé part tout de suite (avant T83, il était jeté et la consigne 0,3 restait au mux).
    c = corps()
    armer(c)
    c.consigne("follow", 1.05, 0.3, 0.0)
    assert c.rearmer(1.35) == (False, "cause présente : capteur_perdu",
                               [Sortie("follow", 0.0, 0.0, "VERROU")])
    assert c.etat(1.35)["etat"] == "VERROU"


def test_t82_recul_d_horloge_verrou_puis_retablissement_complet():
    # B1/C2 (relecture) : sim, ARME jusqu'à 10,0 ; /clock revient à 0. Verrou au premier tic ;
    # balayages refusés (stamp non croissant) jusqu'à 10,0, tics à 20 Hz ; battements repris à
    # l'horloge revenue. Premier balayage valide à 10,1 : réarmement refusé à 11,0 (0,9 s),
    # ACCEPTÉ à 11,15. Avant la correction, le verrou ne se levait plus jamais.
    c = corps(superviseur__exige=True)
    for k in range(90, 101):
        c.battement(k / 10)
        balayage(c, k / 10)
    assert c.etat(10.0)["etat"] == "ARME"
    assert c.tic(0.0) == []
    assert (c.etat(0.0)["etat"], c.etat(0.0)["cause"]) == ("VERROU", "capteur_perdu")
    for k in range(1, 101):
        c.battement(k / 10)
        balayage(c, k / 10)
        c.tic(k / 10 + 0.05)
    assert c.etat(10.05)["superviseur"] == "present"
    for k in range(101, 111):
        c.battement(k / 10)
        balayage(c, k / 10)
    assert c.rearmer(11.0) == (False, "capteur sain depuis moins de 1.0 s", [])
    c.battement(11.1)
    balayage(c, 11.1)
    assert c.rearmer(11.15) == (True, "réarmé", [])
    assert c.consigne("follow", 11.15, 0.3, 0.0) == [Sortie("follow", 0.3, 0.0, None)]


def test_t82_superviseur_date_dans_le_futur_rearmement_refuse():
    # A1 (relecture) en VERROU : dernier balayage 9,7, dernier battement 10,0 ; /clock revient
    # à 0 et le superviseur ne bat plus. Balayages refusés (stamp non croissant) puis valides
    # dès 9,8 ; santé acquise à 10,8. Le battement perdu est oublié : réarmement REFUSÉ à 10,85
    # (avant, le battement de 10,0 paraissait frais et le réarmement passait).
    c = corps(superviseur__exige=True)
    for k in range(80, 98):                     # 8,0 → 9,7 : battement + balayage
        c.battement(k / 10)
        balayage(c, k / 10)
    for k in (98, 99, 100):
        c.battement(k / 10)
    assert c.etat(10.0)["etat"] == "VERROU"
    c.tic(0.0)
    for k in range(1, 109):                     # 0,1 → 10,8 : balayages seuls, tics à 20 Hz
        balayage(c, k / 10)
        c.tic(k / 10 + 0.05)
    assert c.rearmer(10.85) == (False, "cause présente : superviseur_perdu", [])
    assert c.consigne("follow", 10.85, 0.3, 0.0) == [Sortie("follow", 0.0, 0.0, "VERROU")]


def test_t85_trou_du_lidar_sans_tic_zero_anticipe_au_retour():
    # T85 : ARME, consigne follow à 1,05, aucun tic ni balayage de 1,0 à 1,5 (exécuteur figé). Le
    # balayage du retour (valide) constate la perte : il publie LUI-MÊME le zéro sur le canal
    # actif et verrouille (avant T85 : rien, ARME, la consigne 0,3 restait au mux).
    c = corps()
    armer(c)
    c.consigne("follow", 1.05, 0.3, 0.0)
    assert balayage(c, 1.5) == [Sortie("follow", 0.0, 0.0, "VERROU")]
    assert (c.etat(1.5)["etat"], c.etat(1.5)["cause"]) == ("VERROU", "capteur_perdu")

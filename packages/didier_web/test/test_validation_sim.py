"""Porte sim (lot L1d-2) : l'observateur didier_web.validation_sim, sans ROS, sur un dossier
jetable, horloge injectée (ms). Un tampon posé / refusé pour CHAQUE critère de la décision 7 bis,
bornes à leur valeur limite (0,95 × duration ; duration + 5 s ; 1 s après la fin pour les
roues ; min(duration, 10 s) pour une expression ou une lumière), codes GRAVÉS.
"""
import json
import os
import subprocess
from types import SimpleNamespace

import pytest
import rclpy_factice

from didier_core.robot_config import config
from didier_core.robot_static import LOGGING_FILE_NAME
from didier_web import validation_sim
from didier_web.validation_sim import Journal, Observateur
from test_accuse_stop import STATIC, node
from theatre_contrats import donnees

SIM = {"ROS_DOMAIN_ID": "43"}
# L2b : nom du graphe = celui de robot_app.launch.py (le journal, lui, garde « animation_node »).
NOEUDS = ["animations_node", "face_sim_node", "leds_sim_node", "twist_deadman", "validation_sim_node"]
SANS_ROUES = {"keys": "S1", "duration": 4000, "neck": [[0, 0.5]]}
AVEC_ROUES = {"keys": "R1", "duration": 4000, "wheels": [[0.1, [0.2, 0.2]], [0.5, [0, 0]]]}
EXPRESSIONS = {"joie": {"duration": 2000, "loop": True, "mouths": [], "left_eyes": [], "right_eyes": []},
               "longue": {"duration": 60000, "loop": True, "mouths": [], "left_eyes": [], "right_eyes": []}}
LUMIERES = {"calme": {"duration": 1000, "loop": False, "sequences": {"bleu": 1}}}
LIGNE_INFO = "2026-11-12 20:35:29,559 face_sim_node Face update |100: INFO\x1b[32m ok\x1b[0m\n"
LIGNE_ERREUR = "2026-11-12 20:35:30,000 animation_node AnimationsNode cb |108: ERROR\x1b[31m boum\x1b[0m\n"
NON_LU = "journal absent au départ, tourné ou raccourci pendant le jeu : erreurs non lues"
LIGNE_ERREUR_VISAGE = "2026-11-12 20:35:30,000 face_sim_node Face update |99: ERROR\x1b[31m boum\x1b[0m\n"


def ecrire(racine, relatif, valeur):
    chemin = os.path.join(str(racine), relatif)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(valeur, f, indent=4)


@pytest.fixture
def banc(tmp_path):
    for relatif, valeur in (("json/sequences/essai/calme.json", SANS_ROUES),
                            ("json/sequences/essai/roule.json", AVEC_ROUES),
                            ("json/sequences/essai/double.json", SANS_ROUES),
                            ("json/sequences/autre/double.json", AVEC_ROUES),
                            ("json/expressions.json", EXPRESSIONS), ("json/robot_lights.json", LUMIERES),
                            ("json/lights_base.json", {"bleu": {"method": "chase", "color": "BLUE"}})):
        ecrire(tmp_path, relatif, valeur)
    journal = tmp_path / "robot.log"
    journal.write_text(LIGNE_INFO, encoding="utf-8")
    noeuds = list(NOEUDS)
    obs = Observateur(tmp_path, Journal(str(journal)), lambda: noeuds, SIM)
    return obs, tmp_path, journal, noeuds


def registre(racine):
    return donnees.lire_registre(racine)


def jouer(obs, nom, debut, fin):
    assert obs.etat_animation(debut, nom) == []
    return obs.etat_animation(fin, "")


def avancer(obs, t):
    """La piste de `roule` jouée par toute la chaîne : demandée, passée par le corps sûr, reçue aux roues."""
    obs.roues_anim("demande", 0.2, 0.0)
    obs.roues_anim("sortie", 0.2, 0.0)
    obs.cmd_vel(t, False)


def codes(verdicts):
    return [(v["kind"], v["name"], v["code"], v["ok"]) for v in verdicts]


# ================================================================ garde du domaine
@pytest.mark.parametrize("environ, attendu", [
    ({"ROS_DOMAIN_ID": "43"}, True), ({"ROS_DOMAIN_ID": "42"}, False), ({"ROS_DOMAIN_ID": ""}, False),
    ({"ROS_DOMAIN_ID": "quarante"}, False), ({}, False),
])
def test_domaine_autorise(environ, attendu):
    assert validation_sim.domaine_autorise(environ) is attendu


def test_observateur_refuse_hors_domaine_43(tmp_path):
    with pytest.raises(RuntimeError, match="ROS_DOMAIN_ID='42'"):
        Observateur(tmp_path, Journal(str(tmp_path / "x.log")), list, {"ROS_DOMAIN_ID": "42"})


def test_journal_du_robot_est_celui_de_la_config():
    assert validation_sim.JOURNAL_ROBOT == config[LOGGING_FILE_NAME] == "/home/ros2_ws/log/robot.log"


def test_codes_graves():
    assert validation_sim.CODES_REJEU == (
        "tamponnee", "deja_tamponnee", "interrompue", "trop_longue", "erreur_journal", "noeud_absent",
        "roues_sans_cmd_vel", "roues_non_arretees", "absente", "homonyme", "erreur_ecriture")
    assert validation_sim.CODES_ROUES == (
        "roues_validees", "deja_validees", "non_rejouee", "version_changee", "sans_roues", "absente", "nom_invalide",
        "payload_invalide", "erreur_ecriture")
    assert validation_sim.CODES_AVIS == (
        "avis_note", "avis_invalide", "pas_un_bug", "absente", "nom_invalide", "payload_invalide", "erreur_ecriture")


# ================================================================ séquences : la fenêtre
@pytest.mark.parametrize("duree_jouee, code", [
    (3799, "interrompue"),   # < 0,95 × 4000
    (3800, "tamponnee"),     # = 0,95 × 4000
    (9000, "tamponnee"),     # = 4000 + 5000
    (9001, "trop_longue"),
])
def test_fenetre_de_jeu(banc, duree_jouee, code):
    obs, racine, _, _ = banc
    assert codes(jouer(obs, "calme", 1000, 1000 + duree_jouee)) == [("sequence", "essai/calme", code, code == "tamponnee")]
    rejeu = registre(racine)["sequence"].get("essai/calme", {}).get("rejeu")
    assert rejeu == (donnees.empreinte_contenu("sequence", "essai/calme", racine) if code == "tamponnee" else None)


def test_tampon_ecrit_au_format_grave_sans_temporaire(banc):
    obs, racine, _, _ = banc
    jouer(obs, "calme", 0, 4000)
    attendu = {"version": 1, "sequence": {"essai/calme": {
        "rejeu": donnees.empreinte_contenu("sequence", "essai/calme", racine)}}, "expression": {}, "lumiere": {}}
    assert (racine / "json/validations-sim.json").read_bytes() == donnees.serialiser_registre(attendu)
    assert os.listdir(racine / "json/backup/.tmp") == []


def test_relance_du_meme_nom_interrompt(banc):
    obs, racine, _, _ = banc
    assert obs.etat_animation(0, "calme") == []
    # Relancée à 3900 ms, DANS la fenêtre (≥ 0,95 × 4000) : seule la relance la disqualifie.
    assert codes(obs.etat_animation(3900, "calme")) == [("sequence", "essai/calme", "interrompue", False)]
    # La relance, elle, jouée jusqu'au bout, est tamponnée.
    assert codes(obs.etat_animation(7900, "")) == [("sequence", "essai/calme", "tamponnee", True)]


def test_empreinte_deja_au_registre_aucune_ecriture(banc):
    obs, racine, _, _ = banc
    jouer(obs, "calme", 0, 4000)
    chemin = racine / "json/validations-sim.json"
    os.utime(chemin, (1, 1))
    assert codes(jouer(obs, "calme", 10000, 14000)) == [("sequence", "essai/calme", "deja_tamponnee", True)]
    assert os.stat(chemin).st_mtime == 1


def test_tampon_rejeu_garde_le_tampon_roues(banc):
    obs, racine, _, _ = banc
    ecrire(racine, "json/validations-sim.json", {"version": 1, "sequence": {
        "essai/calme": {"rejeu": "ancien", "roues": "R", "origine_roues": "heritee"}}})
    jouer(obs, "calme", 0, 4000)
    assert registre(racine)["sequence"]["essai/calme"] == {
        "rejeu": donnees.empreinte_contenu("sequence", "essai/calme", racine), "roues": "R", "origine_roues": "heritee"}


def test_ecriture_retire_les_orphelines(banc):
    obs, racine, _, _ = banc
    ecrire(racine, "json/validations-sim.json", {"version": 1, "sequence": {"essai/effacee": {"rejeu": "x"}},
                                                  "expression": {"partie": {"rejeu": "y"}}, "lumiere": {}})
    jouer(obs, "calme", 0, 4000)
    assert registre(racine) == {"version": 1, "sequence": {"essai/calme": {
        "rejeu": donnees.empreinte_contenu("sequence", "essai/calme", racine)}}, "expression": {}, "lumiere": {}}


def test_geste_compose_ni_tampon_ni_plainte_mais_il_coupe_le_jeu_en_cours(banc):
    """T251 : « absente » à chaque geste inventé, du bruit sur la page."""
    obs, _, _, _ = banc
    assert obs.etat_animation(0, "geste-libre") == obs.etat_animation(3000, "") == []
    obs.etat_animation(4000, "calme")
    assert codes(obs.etat_animation(5000, "geste-libre")) == [("sequence", "essai/calme", "interrompue", False)]


def test_sequence_absente_ou_homonyme_jamais_tamponnee(banc):
    obs, racine, _, _ = banc
    assert codes(obs.etat_animation(0, "inconnue")) == [("sequence", "inconnue", "absente", False)]
    v = obs.etat_animation(0, "double")
    assert codes(v) == [("sequence", "double", "homonyme", False)]
    assert v[0]["detail"] == ["même nom dans autre/double, essai/double"]
    assert obs.etat_animation(4000, "") == []
    assert not (racine / "json/validations-sim.json").exists()


# ================================================================ séquences : journal et nœuds
def test_erreur_au_journal_pendant_le_jeu(banc):
    obs, racine, journal, _ = banc
    assert obs.etat_animation(0, "calme") == []
    with open(journal, "a", encoding="utf-8") as f:
        f.write(LIGNE_ERREUR)
    v = obs.etat_animation(4000, "")
    assert codes(v) == [("sequence", "essai/calme", "erreur_journal", False)]
    assert v[0]["detail"] == [LIGNE_ERREUR.rstrip("\n")]
    assert not (racine / "json/validations-sim.json").exists()


def test_erreur_anterieure_au_depart_ignoree(banc):
    obs, _, journal, _ = banc
    with open(journal, "a", encoding="utf-8") as f:
        f.write(LIGNE_ERREUR)
    assert codes(jouer(obs, "calme", 0, 4000)) == [("sequence", "essai/calme", "tamponnee", True)]


def test_journal_raccourci_pendant_le_jeu_refuse(banc):
    obs, _, journal, _ = banc
    with open(journal, "a", encoding="utf-8") as f:
        f.write(LIGNE_INFO * 10)
    assert obs.etat_animation(0, "calme") == []
    journal.write_text(LIGNE_ERREUR, encoding="utf-8")  # même fichier, vidé puis réécrit
    v, = obs.etat_animation(4000, "")
    assert (v["code"], v["detail"]) == ("erreur_journal", [NON_LU])


def test_journal_remplace_par_un_plus_long_ou_absent_au_depart(banc):
    """Même chemin, autre fichier : la taille seule ne le dit pas, et les erreurs de l'ancien sont perdues."""
    obs, racine, journal, _ = banc
    assert obs.etat_animation(0, "calme") == []
    journal.rename(racine / "robot.log.2026-12-30")
    journal.write_text(LIGNE_INFO * 20, encoding="utf-8")
    v, = obs.etat_animation(4000, "")
    assert (v["code"], v["detail"]) == ("erreur_journal", [NON_LU])
    journal.unlink()
    assert obs.etat_animation(5000, "calme") == []
    journal.write_text(LIGNE_INFO, encoding="utf-8")
    v, = obs.etat_animation(9000, "")
    assert (v["code"], v["detail"]) == ("erreur_journal", [NON_LU])
    assert not (racine / "json/validations-sim.json").exists()


def test_les_noeuds_surveilles_sont_ceux_du_vrai_bringup():
    assert validation_sim.NOEUDS_SURVEILLES == ("animations_node", "face_sim_node", "leds_sim_node", "servos_sim_node",
                                    "catalogue_node", "data_edit_node", "twist_deadman", "twist_mux",
                                    "wheels_bridge")


def test_animations_node_disparu_pendant_le_jeu_empeche_le_tampon(banc):
    obs, _, _, noeuds = banc
    assert obs.etat_animation(0, "calme") == []
    noeuds.remove("animations_node")
    v = obs.etat_animation(4000, "")
    assert codes(v) == [("sequence", "essai/calme", "noeud_absent", False)]
    assert v[0]["detail"] == ["animations_node"]


def test_noeud_disparu_pendant_le_jeu(banc):
    obs, _, _, noeuds = banc
    assert obs.etat_animation(0, "calme") == []
    noeuds.remove("face_sim_node")
    v = obs.etat_animation(4000, "")
    assert codes(v) == [("sequence", "essai/calme", "noeud_absent", False)]
    assert v[0]["detail"] == ["face_sim_node"]


# ================================================================ séquences à roues
def test_roues_arretees_une_seconde_apres_la_fin(banc):
    obs, racine, _, _ = banc
    assert obs.etat_animation(0, "roule") == []
    avancer(obs, 500)
    assert obs.etat_animation(4000, "") == []      # en attente du cmd_vel nul
    obs.cmd_vel(4400, True)
    assert obs.tic(4999) == []
    assert codes(obs.tic(5000)) == [("sequence", "essai/roule", "tamponnee", True)]
    assert registre(racine)["sequence"]["essai/roule"] == {
        "rejeu": donnees.empreinte_contenu("sequence", "essai/roule", racine)}  # roues : à l'œil, pas ici


def test_roues_encore_en_mouvement(banc):
    obs, _, _, _ = banc
    obs.etat_animation(0, "roule")
    obs.cmd_vel(500, True)
    obs.etat_animation(4000, "")
    obs.cmd_vel(4900, False)
    assert obs.tic(6499) == []
    assert codes(obs.tic(6500)) == [("sequence", "essai/roule", "roues_non_arretees", False)]


def test_l_arret_est_attendu_plus_longtemps_dans_une_sim_lente(banc):
    """À 0,45 du temps réel, le zéro du deadman (0,4 s de sim) et ses retards passent 1 s d'ici."""
    obs, _, _, _ = banc
    obs.etat_animation(0, "roule")
    avancer(obs, 500)
    obs.etat_animation(4000, "")
    assert obs.tic(5000) == []
    obs.cmd_vel(6200, True)
    assert codes(obs.tic(6300)) == [("sequence", "essai/roule", "tamponnee", True)]


def test_roues_sans_cmd_vel_pendant_le_jeu(banc):
    obs, _, _, _ = banc
    obs.cmd_vel(-100, True)   # reçu AVANT le départ : ne prouve pas que la chaîne tourne
    obs.etat_animation(0, "roule")
    obs.etat_animation(4000, "")
    assert codes(obs.tic(6500)) == [("sequence", "essai/roule", "roues_sans_cmd_vel", False)]


@pytest.mark.parametrize("pendant, apres, code", [
    ([(10, True)], [], "roues_sans_cmd_vel"),                             # 5.9 : un seul zéro, à 10 ms
    ([], [(4500, True)], "roues_sans_cmd_vel"),                           # 5.9 : premier zéro après le jeu
    ([(500, True), (2000, True)], [(4500, True)], "roues_sans_cmd_vel"),  # T302 : resté nul, piste non nulle
    ([(500, False), (2000, True)], [], "roues_non_arretees"),             # zéro d'avant la fin : arrêt non observé
    ([(500, False), (3999, True)], [], "roues_non_arretees"),
    ([(500, False), (600, None)], [(4500, True)], "roues_sans_cmd_vel"),  # NaN pendant le jeu
    ([(500, False)], [(4500, True), (4600, None)], "roues_non_arretees"),  # NaN à la fin
    ([(500, False)], [(4000, True)], "tamponnee"),                        # zéro à l'instant de la fin
])
def test_roues_mouvement_vu_puis_arret_vu(banc, pendant, apres, code):
    obs, racine, _, _ = banc
    obs.cmd_vel(-50, False)                                               # d'avant le départ : ne compte pas
    obs.etat_animation(0, "roule")
    for t, nul in pendant:
        if nul is False:
            avancer(obs, t)
        obs.cmd_vel(t, nul)
    obs.etat_animation(4000, "")
    for t, nul in apres:
        obs.cmd_vel(t, nul)
    v = obs.tic(5000) or obs.tic(6500)
    assert codes(v) == [("sequence", "essai/roule", code, code == "tamponnee")]
    assert (racine / "json/validations-sim.json").exists() is (code == "tamponnee")


def test_piste_roues_nulle_n_exige_pas_de_mouvement(banc):
    obs, racine, _, _ = banc
    ecrire(racine, "json/sequences/essai/arret.json", {"keys": "A1", "duration": 4000, "wheels": [[0.5, [0, 0]]]})
    obs.etat_animation(0, "arret")
    obs.cmd_vel(500, True)
    obs.etat_animation(4000, "")
    obs.cmd_vel(4050, True)
    assert codes(obs.tic(5000)) == [("sequence", "essai/arret", "tamponnee", True)]
    # Chaîne muette pendant le jeu, un zéro ensuite : rien n'a été observé, même sans mouvement écrit.
    ecrire(racine, "json/sequences/essai/arret.json", {"keys": "A1", "duration": 4100, "wheels": [[0.5, [0, 0]]]})
    obs.etat_animation(10000, "arret")
    obs.etat_animation(14100, "")
    obs.cmd_vel(14200, True)
    assert codes(obs.tic(15100)) == [("sequence", "essai/arret", "roues_sans_cmd_vel", False)]


# --- le mouvement se juge à la sortie du corps sûr (T302, T305) ; les vraies pistes de bug1 et moon-walk
ARME_AVEUGLE = {"etat": "ARME", "vue": {"avant": True, "arriere": False}}
ARME_VOYANT = {"etat": "ARME", "vue": {"avant": True, "arriere": True}}
VERROU = {"etat": "VERROU", "vue": {"avant": True, "arriere": False}}
BUG1 = {"duration": 4000, "wheels": [[0, [-0.6, -0.6]], [0.5, [0, 0]]]}
MOON_WALK = {"duration": 4000, "wheels": [[0.2, [0, 0]], [0.6, [-0.4, -0.4]], [1, [0.4, 0.4]], [1, [0, 0]]]}
MIXTE = {"duration": 4000, "wheels": [[0.1, [0.4, 0.4]], [0.3, [-0.4, -0.4]], [0.5, [-0.3, 0.3]], [0.7, [0, 0]]]}
AVANCE, RECUL, GAUCHE, ARC_RECUL, NUL = (0.4, 0.0), (-0.4, 0.0), (0.0, 1.0), (-0.3, -1.0), (0.0, 0.0)
MIXTES = [AVANCE, RECUL, GAUCHE, NUL]
AVANCES = {"duration": 4000, "wheels": [[0.1, [0.4, 0.4]], [0.2, [0.4, 0.4]], [0.3, [0.4, 0.4]], [0.4, [0.4, 0.4]], [0.5, [0, 0]]]}


@pytest.mark.parametrize("sequence, demandes, sorties, etats, code, averti", [
    (BUG1, [RECUL, NUL], [NUL, NUL], [ARME_AVEUGLE], "tamponnee", True),
    (MOON_WALK, [NUL, RECUL, NUL], [NUL], [ARME_AVEUGLE], "tamponnee", True),
    (MIXTE, MIXTES, [AVANCE, NUL, GAUCHE, NUL], [ARME_AVEUGLE, ARME_AVEUGLE], "tamponnee", True),
    (MIXTE, MIXTES, MIXTES, [ARME_VOYANT], "tamponnee", False),                       # tout vu : rien à dire
    (MIXTE, MIXTES, MIXTES, [VERROU], "roues_sans_cmd_vel", False),
    (MIXTE, MIXTES, MIXTES, [ARME_VOYANT, VERROU, ARME_VOYANT], "roues_sans_cmd_vel", False),
    # Comptées par sens : quatre avances demandées, une sortie. Une seule manquante : file de profondeur 1 (T307).
    (AVANCES, [AVANCE] * 4, [AVANCE] + [NUL] * 3, [ARME_AVEUGLE], "roues_sans_cmd_vel", False),
    (AVANCES, [AVANCE] * 4, [AVANCE] * 2, [ARME_AVEUGLE], "roues_sans_cmd_vel", False),
    (AVANCES, [AVANCE] * 4, [AVANCE] * 3, [ARME_AVEUGLE], "tamponnee", False),
    (AVANCES, [AVANCE] * 2, [AVANCE], [ARME_AVEUGLE], "tamponnee", False),
    (AVANCES, [AVANCE], [NUL], [ARME_AVEUGLE], "roues_sans_cmd_vel", False),
    (MIXTE, MIXTES + [GAUCHE] * 2, [AVANCE, NUL, GAUCHE, NUL, NUL, NUL], [ARME_AVEUGLE], "roues_sans_cmd_vel", False),
    (MIXTE, MIXTES + [RECUL] * 3, [AVANCE, NUL, GAUCHE] + [NUL] * 4, [ARME_AVEUGLE], "tamponnee", True),
    (MIXTE, MIXTES, [NUL, NUL, GAUCHE, NUL], [ARME_AVEUGLE], "roues_sans_cmd_vel", False),    # avance jamais vue
    (MIXTE, MIXTES, [AVANCE, NUL, NUL, NUL], [ARME_AVEUGLE], "roues_sans_cmd_vel", False),    # rotation jamais vue
    (MIXTE, [AVANCE, RECUL, NUL], [AVANCE, NUL], [ARME_AVEUGLE], "roues_sans_cmd_vel", False),  # jamais demandée
    (BUG1, [NUL], [NUL], [ARME_AVEUGLE], "roues_sans_cmd_vel", False),                        # recul jamais demandé
    (BUG1, [RECUL, NUL], [], [ARME_AVEUGLE], "roues_sans_cmd_vel", False),                    # corps sûr muet
    (BUG1, [RECUL, NUL], [NUL], [], "roues_sans_cmd_vel", False),                             # état jamais reçu
    (BUG1, [RECUL, NUL], [NUL], [ARME_VOYANT], "roues_sans_cmd_vel", False),                  # retenu pour autre chose
    (BUG1, [RECUL, NUL], [NUL], [ARME_AVEUGLE, VERROU, ARME_AVEUGLE], "roues_sans_cmd_vel", False),
    (BUG1, [RECUL, NUL], [NUL], [VERROU, ARME_AVEUGLE], "roues_sans_cmd_vel", False),         # verrouillé au départ
    (BUG1, [RECUL, NUL], [NUL], [None], "roues_sans_cmd_vel", False),
    (BUG1, [RECUL, (float("nan"), 0.0)], [NUL], [ARME_AVEUGLE], "roues_sans_cmd_vel", False),
    ({"duration": 4000, "wheels": [[0.1, [0, -0.6]], [0.5, [0, 0]]]}, [ARC_RECUL, NUL], [NUL], [ARME_AVEUGLE],
     "tamponnee", True),
])
def test_mouvement_juge_a_la_sortie_du_corps_sur(banc, sequence, demandes, sorties, etats, code, averti):
    obs, racine, _, _ = banc
    ecrire(racine, "json/sequences/essai/piste.json", sequence)
    if etats:
        obs.corps_sur(etats[0])                    # latché : reçu avant le jeu
    obs.etat_animation(0, "piste")
    for cote, consignes in (("demande", demandes), ("sortie", sorties)):
        for v, w in consignes:
            obs.roues_anim(cote, v, w)
    for etat in etats[1:]:
        obs.corps_sur(etat)
    obs.cmd_vel(500, False)                        # une autre source fait rouler : ne prouve rien pour la piste
    obs.etat_animation(4000, "")
    obs.cmd_vel(4100, True)
    v, = obs.tic(5000)
    assert (v["code"], v.get("avertissements")) == (code, ["recul_jamais_vu"] if averti else None), v
    entree = registre(racine)["sequence"].get("essai/piste")
    if code == "tamponnee":
        attendue = {"rejeu": donnees.empreinte_contenu("sequence", "essai/piste", racine)}
        assert entree == dict(attendue, avertissements=["recul_jamais_vu"]) if averti else entree == attendue
    else:
        assert entree is None


@pytest.mark.parametrize("sorties, aux_roues, code", [
    ([AVANCE, NUL], [True, True], "roues_sans_cmd_vel"),          # masquée après le corps sûr : cmd_vel resté nul
    ([AVANCE, NUL], [True, False], "tamponnee"),
])
def test_une_consigne_sortie_du_corps_sur_doit_arriver_aux_roues(banc, sorties, aux_roues, code):
    obs, _, _, _ = banc
    obs.etat_animation(0, "roule")
    for cote in ("demande", "sortie"):
        for consigne in sorties:
            obs.roues_anim(cote, *consigne)
    for nul in aux_roues:
        obs.cmd_vel(500, nul)
    obs.etat_animation(4000, "")
    obs.cmd_vel(4100, True)
    assert codes(obs.tic(5000)) == [("sequence", "essai/roule", code, code == "tamponnee")]


def test_l_avertissement_est_ecrit_sur_un_tampon_deja_a_jour(banc):
    """Tamponnée avant T305, sans avertissement : le rejeu l'ajoute, garde le reste, puis n'écrit plus."""
    obs, racine, _, _ = banc
    ecrire(racine, "json/sequences/essai/recule.json", BUG1)
    chemin = racine / "json/validations-sim.json"
    rejeu = donnees.empreinte_contenu("sequence", "essai/recule", racine)
    ecrire(racine, "json/validations-sim.json", {"version": 1, "sequence": {
        "essai/recule": {"rejeu": rejeu, "roues": "R", "origine_roues": "heritee"}}})
    obs.corps_sur(ARME_AVEUGLE)
    for t, code in ((0, "tamponnee"), (10000, "deja_tamponnee")):
        obs.etat_animation(t, "recule")
        obs.roues_anim("demande", *RECUL)
        obs.roues_anim("sortie", *NUL)
        obs.cmd_vel(t + 500, True)
        obs.etat_animation(t + 4000, "")
        obs.cmd_vel(t + 4100, True)
        v, = obs.tic(t + 5000)
        assert (v["code"], v["avertissements"]) == (code, ["recul_jamais_vu"])
        assert registre(racine)["sequence"]["essai/recule"] == {
            "rejeu": rejeu, "roues": "R", "origine_roues": "heritee", "avertissements": ["recul_jamais_vu"]}
        if t:
            assert os.stat(chemin).st_mtime == 1
        os.utime(chemin, (1, 1))


def test_l_avertissement_suit_la_validation_des_roues_et_tombe_au_tampon_suivant(banc):
    obs, racine, _, _ = banc
    obs.corps_sur(ARME_AVEUGLE)

    def rejouer(t, sorti):
        obs.etat_animation(t, "recule")
        obs.roues_anim("demande", *RECUL)
        obs.roues_anim("sortie", *sorti)
        obs.cmd_vel(t + 500, sorti == NUL)
        obs.etat_animation(t + 4000, "")
        obs.cmd_vel(t + 4100, True)
        return obs.tic(t + 5000)[0]

    ecrire(racine, "json/sequences/essai/recule.json", BUG1)
    assert rejouer(0, NUL)["avertissements"] == ["recul_jamais_vu"]
    for code in ("roues_validees", "deja_validees"):
        v = valider(obs, "essai/recule")
        assert (v["code"], v["avertissements"]) == (code, ["recul_jamais_vu"])
    ecrire(racine, "json/sequences/essai/recule.json", dict(BUG1, duration=4001))
    assert rejouer(10000, RECUL)["code"] == "tamponnee"
    assert set(registre(racine)["sequence"]["essai/recule"]) == {"rejeu", "roues", "origine_roues"}
    assert "avertissements" not in valider(obs, "essai/recule")


@pytest.mark.parametrize("piste, attendu", [
    ([[0, [0, 0]], [0.5, [0.0, 0.0]]], False), ([[0, "stop"]], False), ([], False), (None, False),
    ([[0, [0, 0]], [0.5, [0, -0.1]]], True),
])
def test_demande_mouvement(piste, attendu):
    assert validation_sim.demande_mouvement(piste) is attendu


def test_journal_inaccessible_refuse_le_tampon(banc):
    """5.10 : un journal illisible valait « aucune erreur »."""
    obs, racine, journal, _ = banc
    journal.unlink()
    v, = jouer(obs, "calme", 0, 4000)
    assert (v["code"], v["ok"]) == ("erreur_journal", False)
    assert v["detail"][0].startswith("journal illisible : FileNotFoundError")
    obs.commande(5000, "face", "joie")
    assert codes(obs.tic(7000)) == [("expression", "joie", "erreur_journal", False)]
    assert not (racine / "json/validations-sim.json").exists()


# ================================================================ expressions et lumières
def test_expression_tenue_jusqu_au_bout(banc):
    obs, racine, _, _ = banc
    assert obs.commande(0, "face", "joie") == []
    assert obs.tic(1999) == []
    assert codes(obs.tic(2000)) == [("expression", "joie", "tamponnee", True)]
    assert registre(racine)["expression"]["joie"] == {"rejeu": donnees.empreinte_contenu("expression", "joie", racine)}


def test_expression_longue_tenue_plafonnee_a_10_s(banc):
    obs, _, _, _ = banc
    obs.commande(0, "face", "longue")
    assert obs.tic(9999) == []
    assert codes(obs.tic(10000)) == [("expression", "longue", "tamponnee", True)]


def test_expression_coupee_par_une_autre_commande(banc):
    obs, racine, _, _ = banc
    obs.commande(0, "face", "joie")
    assert codes(obs.commande(500, "face", "stop")) == [("expression", "joie", "interrompue", False)]
    assert obs.tic(5000) == []
    assert not (racine / "json/validations-sim.json").exists()


def test_expression_erreur_du_visage_seulement(banc):
    obs, _, journal, _ = banc
    obs.commande(0, "face", "joie")
    with open(journal, "a", encoding="utf-8") as f:
        f.write(LIGNE_ERREUR)            # autre nœud : ne concerne pas le visage
    assert codes(obs.tic(2000)) == [("expression", "joie", "tamponnee", True)]
    obs.commande(3000, "face", "longue")
    with open(journal, "a", encoding="utf-8") as f:
        f.write(LIGNE_ERREUR_VISAGE)
    assert codes(obs.tic(13000)) == [("expression", "longue", "erreur_journal", False)]


def test_expression_sans_face_sim(banc):
    obs, _, _, noeuds = banc
    obs.commande(0, "face", "joie")
    noeuds.remove("face_sim_node")
    assert codes(obs.tic(2000)) == [("expression", "joie", "noeud_absent", False)]


def test_lumiere_tenue_avec_leds_sim(banc):
    obs, racine, _, noeuds = banc
    obs.commande(0, "robot_lights", "calme")
    assert codes(obs.tic(1000)) == [("lumiere", "calme", "tamponnee", True)]
    noeuds.remove("leds_sim_node")
    obs.commande(2000, "robot_lights", "calme")
    assert codes(obs.tic(3000)) == [("lumiere", "calme", "noeud_absent", False)]


def test_commande_inconnue_ignoree(banc):
    obs, _, _, _ = banc
    assert obs.commande(0, "face", "inconnue") == []
    assert obs.commande(0, "face", {"x": 1}) == []
    assert obs.tic(20000) == []


# ================================================================ validation à l'œil des roues
def valider(obs, nom, id_="v1"):
    return obs.valider_roues(json.dumps({"id": id_, "name": nom}))


def test_roues_refusees_sans_rejeu_puis_validees(banc):
    obs, racine, _, _ = banc
    v = valider(obs, "essai/roule")
    assert (v["id"], v["code"], v["ok"]) == ("v1", "non_rejouee", False)
    obs.etat_animation(0, "roule")
    avancer(obs, 500)
    obs.etat_animation(2000, "")          # interrompue : toujours pas rejouée
    assert valider(obs, "essai/roule")["code"] == "non_rejouee"
    obs.etat_animation(10000, "roule")
    avancer(obs, 10500)
    obs.etat_animation(14000, "")
    obs.cmd_vel(14100, True)
    obs.tic(15000)
    assert valider(obs, "essai/roule")["code"] == "roues_validees"
    assert registre(racine)["sequence"]["essai/roule"] == {
        "rejeu": donnees.empreinte_contenu("sequence", "essai/roule", racine),
        "roues": donnees.empreinte_roues(AVEC_ROUES), "origine_roues": "sim"}
    assert valider(obs, "essai/roule")["code"] == "deja_validees"
    # Retouche après validation : la version actuelle n'a pas été rejouée.
    ecrire(racine, "json/sequences/essai/roule.json", {**AVEC_ROUES, "duration": 3000})
    assert valider(obs, "essai/roule")["code"] == "non_rejouee"


def test_la_version_vue_n_est_pas_celle_du_disque_refusee_meme_rejouee(banc):
    """T296 : David a vu A ; B l'a remplacée ET a été jouée sans lui. Son clic vaut pour A seulement."""
    obs, racine, _, _ = banc

    def vue(debut):
        obs.etat_animation(debut, "roule")
        avancer(obs, debut + 500)
        obs.etat_animation(debut + 4000, "")
        obs.cmd_vel(debut + 4100, True)
        return obs.tic(debut + 5000)[0]

    def clic(empreinte):
        return obs.valider_roues(json.dumps({"id": "v1", "name": "essai/roule", "empreinte": empreinte}))["code"]

    a = vue(0)
    assert a["code"] == "tamponnee" and a["empreinte"] == donnees.empreinte_contenu("sequence", "essai/roule", racine)
    assert vue(10000) == {**a, "code": "deja_tamponnee"}
    ecrire(racine, "json/sequences/essai/roule.json", {**AVEC_ROUES, "duration": 4001})
    assert clic(a["empreinte"]) == "version_changee"
    b = vue(20000)
    assert b["code"] == "tamponnee" and b["empreinte"] != a["empreinte"]
    assert [clic(a["empreinte"]), clic(None), clic("")] == ["version_changee"] * 3
    assert "roues" not in registre(racine)["sequence"]["essai/roule"]
    assert clic(b["empreinte"]) == "roues_validees"


@pytest.mark.parametrize("brut, code", [
    ('{"id": "v1", "name": "essai/calme"}', "sans_roues"),
    ('{"id": "v1", "name": "essai/inconnue"}', "absente"),
    ('{"id": "v1", "name": "../x"}', "nom_invalide"),
    ('{"name": "essai/roule"}', "payload_invalide"),
    ('pas du json', "payload_invalide"),
])
def test_demandes_de_validation_refusees(banc, brut, code):
    obs, racine, _, _ = banc
    v = obs.valider_roues(brut)
    assert (v["code"], v["ok"]) == (code, False)
    assert not (racine / "json/validations-sim.json").exists()


# ================================================================ avis de David sur un bug joué (B2 bis)
BUG = {"duration": 4000, "types": ["bug-joue"], "neck": [[0, 0.6], [0.5, 0.5]]}
EMPREINTE_BUG = "3d7cfd269b1930bb9bcc66f97e0a9b5695e65734ffef15bb2edac6955cb685c5"
EMPREINTE_BUG_MODIFIE = "95cb012c7e50bd48ab54e0c9dd7583439a137aaa5fa3f9a5910a4f30cb8e5af4"


def avis(obs, valeur="garder", note="", nom="bugs-joues/tic"):
    return obs.demande(json.dumps({"id": "a1", "name": nom, "avis": valeur, "note": note}))


def test_avis_pose_a_cote_des_tampons_et_remplace(banc):
    obs, racine, _, _ = banc
    ecrire(racine, "json/sequences/bugs-joues/tic.json", BUG)
    v = avis(obs, "a_refaire", "trop lent, é")
    assert v == {"kind": "sequence", "name": "bugs-joues/tic", "ok": True, "code": "avis_note",
                 "detail": ["a_refaire"], "id": "a1"}
    a_refaire = {"valeur": "a_refaire", "note": "trop lent, é", "empreinte": EMPREINTE_BUG}
    assert registre(racine)["sequence"] == {"bugs-joues/tic": {"avis": a_refaire}}
    # Rejoué jusqu'au bout : le tampon se pose, l'avis reste ; puis un nouvel avis garde le tampon.
    obs.etat_animation(0, "tic")
    assert codes(obs.etat_animation(4000, "")) == [("sequence", "bugs-joues/tic", "tamponnee", True)]
    assert registre(racine)["sequence"]["bugs-joues/tic"] == {"rejeu": EMPREINTE_BUG, "avis": a_refaire}
    assert avis(obs, "garder")["code"] == "avis_note"
    assert registre(racine)["sequence"]["bugs-joues/tic"] == {
        "rejeu": EMPREINTE_BUG, "avis": {"valeur": "garder", "note": "", "empreinte": EMPREINTE_BUG}}
    assert (racine / "json/validations-sim.json").read_bytes() == donnees.serialiser_registre(registre(racine))
    # Modifié : l'avis suivant porte la nouvelle empreinte.
    ecrire(racine, "json/sequences/bugs-joues/tic.json", dict(BUG, duration=5000))
    avis(obs, "garder")
    assert registre(racine)["sequence"]["bugs-joues/tic"] == {
        "rejeu": EMPREINTE_BUG, "avis": {"valeur": "garder", "note": "", "empreinte": EMPREINTE_BUG_MODIFIE}}


@pytest.mark.parametrize("champs, code", [
    ({"avis": "bof"}, "avis_invalide"), ({"avis": None}, "avis_invalide"), ({"avis": ["garder"]}, "avis_invalide"),
    ({"note": "x" * 121}, "avis_invalide"), ({"note": None}, "avis_invalide"),
    ({"name": "essai/calme"}, "pas_un_bug"), ({"name": "bugs-joues/absent"}, "absente"),
    ({"name": "../tic"}, "nom_invalide"), ({"id": 3}, "payload_invalide")])
def test_avis_refuses_rien_d_ecrit(banc, champs, code):
    obs, racine, _, _ = banc
    ecrire(racine, "json/sequences/bugs-joues/tic.json", BUG)
    v = obs.demande(json.dumps(dict({"id": "a1", "name": "bugs-joues/tic", "avis": "garder", "note": ""}, **champs)))
    assert (v["code"], v["ok"]) == (code, False)
    assert not (racine / "json/validations-sim.json").exists()


def test_note_de_120_caracteres_acceptee(banc):
    obs, racine, _, _ = banc
    ecrire(racine, "json/sequences/bugs-joues/tic.json", BUG)
    assert avis(obs, note="x" * 120)["code"] == "avis_note"


def test_avis_sur_registre_illisible_dit_l_echec_et_n_ecrase_rien(banc):
    obs, racine, _, _ = banc
    ecrire(racine, "json/sequences/bugs-joues/tic.json", BUG)
    (racine / "json/validations-sim.json").write_text("{")
    assert avis(obs)["code"] == "erreur_ecriture"
    assert (racine / "json/validations-sim.json").read_text() == "{"


def test_une_demande_sans_avis_reste_une_validation_des_roues(banc):
    obs, _, _, _ = banc
    assert obs.demande('{"id": "v1", "name": "essai/roule"}')["code"] == "non_rejouee"
    assert obs.demande("pas du json")["code"] == "payload_invalide"


def test_le_noeud_enregistre_un_avis_et_publie_son_verdict(banc, monkeypatch):
    """Vrai validation_sim_node sous le rclpy factice : la demande du topic va au registre."""
    _, racine, _, _ = banc
    ecrire(racine, "json/sequences/bugs-joues/tic.json", BUG)
    ros = rclpy_factice.installer(monkeypatch)
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    ros.parametres["data_dir"] = str(racine)
    noeud = ros.importer("didier_web.validation_sim_node").ValidationSimNode()
    noeud.abonnements["validation_sim_demande"].rappel(rclpy_factice.StringTime(
        msg='{"id": "a1", "name": "bugs-joues/tic", "avis": "garder", "note": ""}'))
    assert [json.loads(m.msg)["code"] for m in noeud.publishers["validation_sim"].messages] == ["avis_note"]
    assert registre(racine)["sequence"]["bugs-joues/tic"]["avis"]["valeur"] == "garder"


@pytest.mark.parametrize("v, w, nul", [(0.0, 0.0, True), (0.2, 0.0, False), (0.0, -0.3, False),
                                       (float("nan"), 0.0, None), (0.0, float("nan"), None), (float("inf"), 0.0, None)])
def test_le_noeud_ne_prend_pas_un_nan_pour_un_mouvement(banc, monkeypatch, v, w, nul):
    _, racine, _, _ = banc
    ros = rclpy_factice.installer(monkeypatch)
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    ros.parametres["data_dir"] = str(racine)
    noeud = ros.importer("didier_web.validation_sim_node").ValidationSimNode()
    noeud.abonnements["cmd_vel"].rappel(SimpleNamespace(linear=SimpleNamespace(x=v), angular=SimpleNamespace(z=w)))
    assert noeud.observateur.dernier_cmd_vel[1] is nul


def test_le_noeud_branche_les_deux_cotes_du_corps_sur(banc, monkeypatch):
    """Vrai nœud : bug1 joué par les topics, recul retenu ; le verdict PUBLIÉ porte l'avertissement."""
    _, racine, journal, noeuds = banc
    ecrire(racine, "json/sequences/essai/recule.json", BUG1)
    ros = rclpy_factice.installer(monkeypatch)
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    ros.parametres.update(data_dir=str(racine), journal=str(journal))
    module = ros.importer("didier_web.validation_sim_node")
    noeud = module.ValidationSimNode()
    noeud.observateur.noeuds = lambda: noeuds
    instant = [0]
    monkeypatch.setattr(module, "_maintenant_ms", lambda: instant[0])

    def recevoir(topic, valeur, t):
        instant[0] = t
        if isinstance(valeur, tuple):
            m = SimpleNamespace(linear=SimpleNamespace(x=valeur[0]), angular=SimpleNamespace(z=valeur[1]))
        else:
            m = rclpy_factice.StringTime(msg=json.dumps(valeur))
        noeud.abonnements[topic].rappel(m)

    recevoir("corps_sur/etat", ARME_AVEUGLE, 0)
    recevoir("animation_state", "recule", 0)
    recevoir("cmd_vel_anim", RECUL, 10)
    recevoir("cmd_vel_anim_sur", NUL, 11)
    recevoir("cmd_vel", NUL, 12)
    recevoir("animation_state", "", 4000)
    recevoir("cmd_vel", NUL, 4050)
    noeud._sur(noeud.observateur.tic, 5000)
    v, = [json.loads(m.msg) for m in noeud.publishers["validation_sim"].messages]
    assert (v["code"], v["avertissements"]) == ("tamponnee", ["recul_jamais_vu"])
    assert noeud.abonnements["corps_sur/etat"].qos.durability == noeud.abonnements["animation_state"].qos.durability


@node
def test_la_page_dit_le_recul_jamais_vu():
    """Le vrai surVerdictPorte de scene_editeur.js, joué par node."""
    js = (STATIC / "scene_editeur.js").read_text(encoding="utf-8")
    fonctions = [js[js.index(debut):].split("\n" + fin, 1)[0] + "\n" + fin
                 for debut, fin in (("const LIBELLE_AVERTISSEMENT", "};"), ("function texteAlertes", "}"), ("function surVerdictPorte", "}"))]
    script = """
const dits = [], editeur = { attentes: {} }, familleEditeur = () => "sequence", nomEditeur = () => "bugs/bug1";
const suivreRoues = () => {};
const $ = () => ({ hidden: true }), afficherVerdictEditeur = (texte, ok) => dits.push([texte, ok]);
""" + "\n".join(fonctions) + """
const v = { kind: "sequence", name: "bugs/bug1", ok: true, code: "tamponnee", detail: [] };
surVerdictPorte(v); surVerdictPorte({ ...v, avertissements: ["recul_jamais_vu"] });
console.log(JSON.stringify(dits));"""
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert sortie.returncode == 0, sortie.stderr
    assert json.loads(sortie.stdout) == [
        ["porte sim : tamponnee — sequence bugs/bug1", True],
        ["porte sim : tamponnee — sequence bugs/bug1\n⚠️ RECUL JAMAIS VU en sim : le corps sûr l'a retenu "
         "(arrière non vu)", True]]

"""L'outil de mesure de T3 (atelier/outils/compter_nuls.py, spec L4 décision 59) : le découpage en
rafales et le verdict, sans ROS. Valeurs GRAVÉES ; le nombre attendu est celui de la logique."""
import ast
import sys

from conftest import MONO
from telecommande_core import logique

OUTILS = MONO / "atelier" / "outils"
if str(OUTILS) not in sys.path:
    sys.path.insert(0, str(OUTILS))

import compter_nuls  # noqa: E402

POUSSE = (0.15, 0.0)


def _rafale(t0, pousses, nuls):
    """`pousses` Twist (0,15 ; 0) puis `nuls` Twist nuls, à 20 Hz à partir de t0."""
    valeurs = [POUSSE] * pousses + [(0.0, 0.0)] * nuls
    return [(t0 + i * 0.05, lin, ang) for i, (lin, ang) in enumerate(valeurs)]


def test_cinq_nuls_comme_la_logique():
    assert compter_nuls.NULS_ATTENDUS == logique.ZEROS == 5


def test_une_rafale_coupee_par_un_silence_de_plus_d_une_seconde():
    messages = _rafale(10.0, 3, 5) + _rafale(10.35 + 1.0, 2, 5)      # 1,0 s tout juste : la même rafale
    assert len(compter_nuls.rafales(messages)) == 1
    messages = _rafale(10.0, 3, 5) + _rafale(10.35 + 1.001, 2, 5)    # 1,001 s : deux rafales
    assert [len(r) for r in compter_nuls.rafales(messages)] == [8, 7]


def test_verdict_cinq_nuls_apres_un_twist_non_nul_chemin_propre():
    assert compter_nuls.verdict(_rafale(0.0, 20, 5)) == (
        True, "25 Twist en 1.20 s, finit par 5 nul(s) après (+0.150 m/s, +0.000 rad/s) : chemin propre")


def test_verdict_coupee_net_sur_un_twist_non_nul_bonne():
    """Décision 74 : SIGKILL, rien n'est parti ; plus aucun Twist ensuite, le deadman du robot coupe."""
    assert compter_nuls.verdict(_rafale(0.0, 20, 0)) == (
        True, "20 Twist en 0.95 s, finit par 0 nul(s) après (+0.150 m/s, +0.000 rad/s) : "
              "coupée net vu du PC (preuve : le ps vide), le deadman du robot arrête")


def test_verdict_chemin_propre_interrompu_bon():
    assert compter_nuls.verdict(_rafale(0.0, 20, 4)) == (
        True, "24 Twist en 1.15 s, finit par 4 nul(s) après (+0.150 m/s, +0.000 rad/s) : "
              "chemin propre interrompu")


def test_verdict_plus_de_cinq_nuls_a_lire():
    bon, texte = compter_nuls.verdict(_rafale(0.0, 20, 6))
    assert bon is False and texte.endswith("plus de 5 nuls (faders ramenés au centre ?) : à lire")


def test_une_rotation_seule_n_est_pas_un_nul():
    """Les faders croisés (E2) ne donnent qu'une rotation : (0 ; −0,517) n'est pas un Twist nul."""
    rafale = _rafale(0.0, 0, 6) + [(0.35, 0.0, -0.517)]
    assert compter_nuls.verdict(rafale) == (
        True, "7 Twist en 0.35 s, finit par 0 nul(s) après (+0.000 m/s, -0.517 rad/s) : "
              "coupée net vu du PC (preuve : le ps vide), le deadman du robot arrête")


def test_verdict_rien_que_des_nuls_a_lire():
    """Faders au centre : les nuls du désarmement ne se distinguent pas de ceux du manche au repos."""
    bon, texte = compter_nuls.verdict(_rafale(0.0, 0, 5))
    assert bon is False and texte.endswith("aucun Twist non nul (manche pas poussé ?) : à lire")


def test_en_cours_a_une_seconde_pres():
    """L'échec de la décision 74 : des Twist arrivent encore (un orphelin publie)."""
    messages = _rafale(10.0, 3, 0)                              # dernier Twist à 10,10
    assert compter_nuls.en_cours(messages, 11.1) is True        # 1,0 s : encore en cours
    assert compter_nuls.en_cours(messages, 11.101) is False
    assert compter_nuls.en_cours([], 11.0) is False


def test_bilan_une_rafale_en_cours_n_est_jamais_bonne_code_1():
    """Relecture adverse de c-3 : au Ctrl-C, des Twist arrivent encore — même finissant par cinq nuls
    (la rafale bouge encore), elle compte KO ; le code de sortie le dit."""
    messages = _rafale(0.0, 20, 5) + _rafale(10.0, 20, 5)            # la 2e : dernier Twist à 11,20
    assert compter_nuls.bilan(messages, 12.0) == (
        ["KO  des Twist arrivent encore : un nœud publie toujours (orphelin ?)",
         "Bilan : 2 rafale(s), 1 finie(s) sans Twist non nul après la fin, 1 KO. "
         "Preuve de la mort : le ps vide sur le Pi."], 1)


def test_bilan_tout_fini_et_bon_code_0():
    messages = _rafale(0.0, 20, 5) + _rafale(10.0, 20, 0)
    assert compter_nuls.bilan(messages, 15.0) == (
        ["Bilan : 2 rafale(s), 2 finie(s) sans Twist non nul après la fin, 0 KO. "
         "Preuve de la mort : le ps vide sur le Pi."], 0)


def test_bilan_une_rafale_a_lire_donne_le_code_1():
    assert compter_nuls.bilan(_rafale(0.0, 20, 6), 15.0)[1] == 1


def test_bilan_rien_vu_code_0():
    assert compter_nuls.bilan([], 15.0) == (
        ["Bilan : 0 rafale(s), 0 finie(s) sans Twist non nul après la fin, 0 KO. "
         "Preuve de la mort : le ps vide sur le Pi."], 0)


def test_l_outil_ne_publie_rien():
    """Il lit seulement : aucun create_publisher, rclpy importé à l'appel (pas au chargement)."""
    arbre = ast.parse((OUTILS / "compter_nuls.py").read_text(encoding="utf-8"))
    appels = {n.func.attr for n in ast.walk(arbre) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert "create_publisher" not in appels and "create_subscription" in appels
    assert not any(isinstance(n, (ast.Import, ast.ImportFrom)) and "rclpy" in ast.unparse(n) for n in arbre.body)

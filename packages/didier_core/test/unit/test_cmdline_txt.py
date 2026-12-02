"""Calcul de /boot/firmware/cmdline.txt (L4d-1c c-0, D40, spec L4 décision 61) : le filtre
deploy/filter_plugins/cmdline.py, sans Ansible ni Pi, sur les neuf cas de la revue 4 §1.

Un cmdline.txt cassé = un Pi qui ne démarre plus : chaque cas grave l'entrée ET la sortie en
littéral (jamais recalculées par le filtre). Mutations jouées (chacune rougit au moins un test) :
  - option sans `=` acceptée -> test_une_option_sans_egal_est_refusee
  - `root=` vide accepté (garde sur le seul texte `root=`) -> test_root_vide_est_refuse
  - préfixe toujours coupé au `=` -> test_un_connecteur_change_garde_l_ancien_video
  - fichier de plusieurs lignes fusionné -> test_un_fichier_de_deux_lignes_est_refuse
  - anciennes options gardées (aucun retrait) -> test_video_ajoutee_une_fois_puis_identique
  - options mises en tête -> test_video_ajoutee_une_fois_puis_identique
  - copie de secours faite à chaque passe, ou après l'écriture -> test_la_copie_precedente_precede_l_ecriture_et_seulement_si_le_fichier_change
"""
import importlib.util
import pathlib

import pytest
import yaml

MONO = pathlib.Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("cmdline", MONO / "deploy" / "filter_plugins" / "cmdline.py")
cmdline = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cmdline)
calculer = cmdline.calculer_cmdline

# Ligne type d'une installation Raspberry Pi OS (PARTUUID inventé).
PI = ("console=serial0,115200 console=tty1 root=PARTUUID=4e639091-02 rootfstype=ext4 "
      "fsck.repair=yes rootwait cfg80211.ieee80211_regdom=FR\n")
VIDEO = "video=HDMI-A-1:720x480@60"


def test_video_ajoutee_une_fois_puis_identique():
    """Cas 1 : la valeur gravée de la télécommande, trois passes."""
    attendu = ("console=serial0,115200 console=tty1 root=PARTUUID=4e639091-02 rootfstype=ext4 "
               "fsck.repair=yes rootwait cfg80211.ieee80211_regdom=FR video=HDMI-A-1:720x480@60")
    premiere = calculer(PI, [VIDEO])
    assert premiere == attendu
    assert calculer(premiere + "\n", [VIDEO]) == attendu
    assert calculer(attendu + "\n", [VIDEO]) == attendu


def test_une_option_sans_egal_est_refusee():
    """Cas 2 : `quiet` ne se reconnaîtrait jamais sur le Pi (ajouté à chaque déploiement)."""
    with pytest.raises(ValueError, match="« quiet »"):
        calculer(PI, ["quiet"])
    with pytest.raises(ValueError, match="« quiet »"):
        calculer(PI, [VIDEO, "quiet"])


def test_une_entree_de_deux_mots_est_refusee():
    """Cas 3 : `video=… quiet` en une entrée cache une option sans `=`."""
    with pytest.raises(ValueError, match="n'est pas UNE option"):
        calculer(PI, ["video=HDMI-A-1:720x480@60 quiet"])


def test_un_connecteur_change_garde_l_ancien_video():
    """Cas 4 : une option par connecteur ; l'ancien `video=` reste (limite écrite, operations.md)."""
    pi = PI.rstrip("\n") + " video=HDMI-A-1:720x480@60\n"
    assert calculer(pi, ["video=HDMI-A-2:720x480@60"]) == (
        "console=serial0,115200 console=tty1 root=PARTUUID=4e639091-02 rootfstype=ext4 "
        "fsck.repair=yes rootwait cfg80211.ieee80211_regdom=FR video=HDMI-A-1:720x480@60 "
        "video=HDMI-A-2:720x480@60")


def test_une_option_retiree_de_la_liste_reste_sur_le_pi():
    """Cas 5 : rien ne retire ce qui n'est plus dans la liste (limite écrite, operations.md)."""
    pi = PI.rstrip("\n") + " video=HDMI-A-1:720x480@60\n"
    assert calculer(pi, ["consoleblank=0"]) == (
        "console=serial0,115200 console=tty1 root=PARTUUID=4e639091-02 rootfstype=ext4 "
        "fsck.repair=yes rootwait cfg80211.ieee80211_regdom=FR video=HDMI-A-1:720x480@60 consoleblank=0")
    assert calculer(pi, []) == pi.rstrip("\n")


def test_console_retire_toutes_les_consoles_serie_comprise():
    """Cas 6 : conforme à la règle écrite (préfixe `console=`)."""
    assert calculer(PI, ["console=tty3"]) == (
        "root=PARTUUID=4e639091-02 rootfstype=ext4 fsck.repair=yes rootwait "
        "cfg80211.ieee80211_regdom=FR console=tty3")


def test_un_fichier_lu_vide_est_refuse():
    """Cas 7 : la ligne neuve n'aurait pas de racine."""
    for vide in ("", "\n", "  \n"):
        with pytest.raises(ValueError, match="sans root="):
            calculer(vide, [VIDEO])


def test_root_vide_est_refuse():
    """Cas 8 : la garde juge une VALEUR, pas le texte `root=` ; `rootwait` n'est pas une racine."""
    with pytest.raises(ValueError, match="sans root="):
        calculer(PI, ["root="])
    with pytest.raises(ValueError, match="sans root="):
        calculer("console=tty1 root= rootwait\n", [VIDEO])
    with pytest.raises(ValueError, match="sans root="):
        calculer("console=tty1 rootwait\n", [VIDEO])
    assert calculer(PI, ["root=/dev/mmcblk0p2"]) == (
        "console=serial0,115200 console=tty1 rootfstype=ext4 fsck.repair=yes rootwait "
        "cfg80211.ieee80211_regdom=FR root=/dev/mmcblk0p2")


def test_un_fichier_de_deux_lignes_est_refuse():
    """Cas 9 : fusionner rendrait active une option de la deuxième ligne."""
    with pytest.raises(ValueError, match="plusieurs lignes"):
        calculer(PI + "quiet splash\n", [VIDEO])
    assert calculer(PI + "\n\n", [VIDEO]).endswith("regdom=FR video=HDMI-A-1:720x480@60")


def test_le_cmdline_txt_de_chaque_machine_passe_le_filtre():
    """Une option refusée se voit ici, pas au déploiement."""
    for machine_yml in sorted((MONO / "machines").glob("*/machine.yml")):
        options = (yaml.safe_load(machine_yml.read_text(encoding="utf-8")) or {}).get("cmdline_txt", [])
        assert calculer(PI, options).startswith("console=serial0,115200"), machine_yml.parent.name


def test_la_tache_du_role_appelle_le_filtre_et_plus_aucune_boucle_jinja():
    taches = yaml.safe_load((MONO / "deploy/roles/config-hote/tasks/main.yml").read_text(encoding="utf-8"))
    (calcul,) = [t for t in taches if t["name"] == "Compute the new kernel command line"]
    assert calcul["ansible.builtin.set_fact"] == {
        "cmdline_neuf": "{{ cmdline_lu.content | b64decode | calculer_cmdline(cmdline_txt) }}"}
    (garde,) = [t for t in taches if t["name"] == "Refuse a kernel command line without root="]
    assert garde["ansible.builtin.assert"]["that"] == "cmdline_neuf is search('(^| )root=[^ ]')"


def test_la_copie_precedente_precede_l_ecriture_et_seulement_si_le_fichier_change():
    """Décision 61 amendée (02/12) : `cmdline.txt.precedent`, nom fixe sur la FAT (lisible depuis
    n'importe quel PC, carte SD sortie), une seule copie, faite juste avant une écriture qui change."""
    taches = yaml.safe_load((MONO / "deploy/roles/config-hote/tasks/main.yml").read_text(encoding="utf-8"))
    noms = [t["name"] for t in taches]
    garde = noms.index("Refuse a kernel command line without root=")
    copie = noms.index("Keep the previous /boot/firmware/cmdline.txt before changing it")
    ecriture = noms.index("Write /boot/firmware/cmdline.txt (cmdline_txt)")
    assert garde + 1 == copie and copie + 1 == ecriture
    tache = taches[copie]
    assert tache["ansible.builtin.copy"] == {"content": "{{ cmdline_lu.content | b64decode }}",
                                             "dest": "/boot/firmware/cmdline.txt.precedent"}
    assert tache["when"] == "cmdline_txt | length > 0 and (cmdline_lu.content | b64decode) != cmdline_neuf ~ '\\n'"
    assert taches[ecriture]["ansible.builtin.copy"]["content"] == "{{ cmdline_neuf }}\n"
    assert "backup" not in taches[ecriture]["ansible.builtin.copy"]

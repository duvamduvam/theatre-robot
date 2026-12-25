"""« Éteindre la télécommande » (L4d-1c c-3, spec L4 décisions 40 et 58) : la confirmation, l'action
`eteindre` de l'écran seulement, le désarmement AVANT la demande à l'hôte, le pilote `hote` du
matériel, et l'unité systemd de l'hôte — essayée avec un FAUX `systemctl`, seul dans le PATH
(CLAUDE.md : jamais d'extinction du poste depuis un agent). Valeurs GRAVÉES.
"""
import configparser
import os
import shutil
import subprocess

import pytest
import yaml

from conftest import MONO
from telecommande_core import reglages
from telecommande_core.pilotes import materiel, sim
from telecommande_core.pilotes.hote_fichier import HoteFichier
from test_roues import arme, roues

SYSTEMD = MONO / "machines" / "telecommande" / "systemd"
DOSSIER_HOTE = "/run/didier-extinction"


class HoteTemoin:
    """Un hôte qui écrit sa demande dans la même liste que les publications : l'ORDRE se lit."""

    def __init__(self, sorties, pose=True):
        self.sorties, self.pose = sorties, pose

    def preparer(self, config):
        pass

    def eteindre(self):
        self.sorties.append(("hote", "eteindre", 0))
        return self.pose

    def sante(self):
        return "ok" if self.pose else "erreur"


# ---------------------------------------------------------------- l'écran (décision 40)
def test_reglages_ligne_4_ouvre_la_confirmation_retour_y_revient():
    tc, sorties, pilotes = arme()
    tc.action("onglet", "ecran", "reglages", 2000)
    sorties.clear()
    assert tc.action("choisir", "ecran", 3, 2000) == ""
    vue = tc.vue(2000)
    assert (vue["ecran"], vue["onglet"]) == ("eteindre", "reglages")
    assert vue["corps"] == {"question": "Éteindre la télécommande ?", "retour": "Retour", "eteindre": "Éteindre",
                            "aide": "pour la rallumer : débrancher puis rebrancher son alimentation"}
    assert tc.action("retour", "ecran", None, 2000) == "" and tc.vue(2000)["ecran"] == "reglages"
    assert sorties == [] and pilotes.hote.demandes == 0                # ouvrir puis revenir : rien ne part


def _confirmation(t):
    """Manche armé puis Réglages (désarmé : onglet quitté), confirmation ouverte et AFFICHÉE à `t`
    (liaison ok : un battement à `t`) ; sorties vidées."""
    tc, sorties, pilotes = arme()
    tc.action("onglet", "ecran", "reglages", t)
    tc.action("choisir", "ecran", 3, t)
    tc.battement(t)
    tc.tic(t)
    assert tc._affichee["ecran"] == "eteindre"
    sorties.clear()
    return tc, sorties, pilotes


def _toucher(tc, pilotes, x, y, t):
    tc.battement(t)
    pilotes.toucher.injecter(x, y)
    tc.tic(t)


def test_eteindre_touche_sur_la_confirmation_demande_l_extinction():
    tc, sorties, pilotes = _confirmation(2000)
    _toucher(tc, pilotes, 330, 225, 3000)                              # le centre de « Éteindre »
    assert pilotes.hote.demandes == 1
    vue = tc.vue(3000)
    assert vue["flash"] == "extinction demandée" and vue["ecran"] == "reglages"


# ---------------------------------------------------------------- relecture adverse de c-3
def test_eteindre_refuse_moins_d_une_seconde_apres_la_confirmation_a_1_ms_pres():
    """Comme GO (décision 71) : daté de l'image qui montre la confirmation."""
    tc, sorties, pilotes = _confirmation(2000)
    assert tc.action("eteindre", "ecran", None, 2999) == "refusé : Éteindre trop tôt, retouche dans 1 s"
    assert tc._refus["code"] == "eteindre_trop_tot" and sorties == [] and pilotes.hote.demandes == 0
    assert tc.action("eteindre", "ecran", None, 3000) == "" and pilotes.hote.demandes == 1


def test_la_confirmation_rouverte_est_redatee():
    """Fermée puis rouverte : le délai repart de la NOUVELLE image, pas de la première."""
    tc, sorties, pilotes = _confirmation(2000)
    tc.action("retour", "ecran", None, 2500)
    tc.tic(2500)                                                       # Réglages affiché
    tc.action("choisir", "ecran", 3, 5000)
    tc.tic(5000)                                                       # la confirmation, de nouveau
    assert tc.action("eteindre", "ecran", None, 5999) == "refusé : Éteindre trop tôt, retouche dans 1 s"
    assert pilotes.hote.demandes == 0


def test_rafale_sur_luminosite_puis_la_ligne_4_n_eteint_rien():
    """Le scénario de la relecture : (330, 130), (330, 150), (330, 130) à 350 ms — Luminosité, la
    4e ligne, puis un contact sur la confirmation : ni STOP ni extinction."""
    tc, sorties, pilotes = arme()
    tc.action("onglet", "ecran", "reglages", 1300)
    tc.battement(1300)
    tc.tic(1300)                                                       # Réglages affiché
    sorties.clear()
    for t, (x, y) in zip((1400, 1750, 2100), ((330, 130), (330, 150), (330, 130))):
        _toucher(tc, pilotes, x, y, t)
    assert pilotes.hote.demandes == 0
    assert [t for t, _, _ in sorties] == ["robot_lights"]
    assert tc.vue(2100)["ecran"] == "eteindre"


@pytest.mark.parametrize("battement, bandeau", [(1000, "extinction : STOP non confirmé, liaison perdue"),
                                                (None, "extinction : STOP non confirmé, liaison absente")])
def test_liaison_pas_ok_on_eteint_quand_meme_le_bandeau_le_dit(battement, bandeau):
    tc, sorties, pilotes = arme()
    tc._battement_ms = battement                                       # perdue à 3000 ; ou jamais reçue
    assert tc.action("eteindre", "ecran", None, 3000) == ""
    assert pilotes.hote.demandes == 1 and tc.vue(3000)["flash"] == bandeau
    assert [t for t, _, _ in sorties][-3:] == ["animation", "jeu/console", "audio"]


def test_extinction_en_cours_armer_et_go_refuses():
    tc, sorties, pilotes = arme()
    assert tc.action("eteindre", "ecran", None, 1060) == ""
    tc.action("onglet", "ecran", "conduire", 5000)
    tc.battement(5000)
    assert tc.action("armer", "ecran", None, 5000) == "refusé : extinction en cours"
    assert tc.action("go", "gant", None, 5000) == "refusé : extinction en cours"
    assert tc._refus["code"] == "extinction_en_cours" and not tc._arme


def test_extinction_impossible_n_est_pas_en_cours():
    tc, sorties, pilotes = arme()
    _avec_temoin(tc, pilotes, sorties, pose=False)
    tc.action("eteindre", "ecran", None, 1060)
    assert tc._extinction is False


def test_la_confirmation_se_referme_seule_apres_10_s_sans_contact():
    tc, sorties, pilotes = _confirmation(2000)
    tc.tic(11999)
    assert tc.sous == "eteindre"
    tc.tic(12000)
    assert tc.sous is None and tc.vue(12000)["ecran"] == "reglages"


def test_un_contact_repousse_la_fermeture():
    tc, sorties, pilotes = _confirmation(2000)
    _toucher(tc, pilotes, 240, 160, 8000)                              # hors des boutons : aucun effet
    tc.tic(17999)
    assert tc.sous == "eteindre"
    tc.tic(18000)
    assert tc.sous is None


def test_eteindre_refuse_depuis_le_gant_rien_ne_part():
    tc, sorties, pilotes = arme()
    assert tc.action("eteindre", "gant", None, 1050) == "refusé : on éteint depuis l'écran"
    assert tc._refus["code"] == "eteindre_hors_ecran"
    assert tc._arme and sorties == [] and pilotes.hote.demandes == 0


# ---------------------------------------------------------------- le STOP d'abord (décisions 58 et 73)
# Décision 73 (David, 03/12) : armé ou non, le chemin du STOP (`_a_stop`, à l'identique de la page
# scène), PUIS la demande à l'hôte.
ANIMATION_OFF = ("animation", False, 0)
SON_OFF = ("audio", "stop", 0)
STOP_CONSOLE = ("jeu/console", {"cmd": "stop"}, 0)
ZERO = ("cmd_vel_remote", (0.0, 0.0), 0)
HOTE = ("hote", "eteindre", 0)


def _avec_temoin(tc, pilotes, sorties, pose=True):
    tc.pilotes = type(pilotes)(pilotes.ecran, pilotes.toucher, pilotes.gant, pilotes.manche,
                               HoteTemoin(sorties, pose))


def test_eteindre_arme_cinq_nuls_le_stop_puis_l_hote():
    """Armé (onglet Conduire : la confirmation n'y mène pas, l'action est appelée telle quelle) : cinq
    Twist nuls, `animation` false, `jeu/console` stop, PUIS la demande ; plus rien sur `cmd_vel_remote`."""
    tc, sorties, pilotes = arme()
    _avec_temoin(tc, pilotes, sorties)
    assert tc.action("eteindre", "ecran", None, 1060) == ""
    assert sorties == [ZERO] * 5 + [ANIMATION_OFF, STOP_CONSOLE, SON_OFF, HOTE]
    assert tc._arme is False and tc.vue(1060)["flash"] == "extinction demandée"
    tc.pilotes.manche.injecter(0.0, 1.0)
    tc.battement(1100)
    tc.tic(1100)
    assert roues(sorties) == [ZERO] * 5 + [STOP_CONSOLE]


def test_eteindre_desarme_le_stop_part_quand_meme_puis_l_hote():
    """Désarmé : Didier est arrêté avant que la télécommande perde son STOP (décision 73)."""
    tc, sorties, pilotes = arme()
    tc.action("lacher", "ecran", None, 1050)
    sorties.clear()
    _avec_temoin(tc, pilotes, sorties)
    assert tc.action("eteindre", "ecran", None, 3000) == ""
    assert sorties == [ANIMATION_OFF, STOP_CONSOLE, SON_OFF, HOTE]


def test_eteindre_juste_apres_un_stop_la_demande_part_quand_meme():
    """Aucun anti-rebond sur « Éteindre » : 1 ms après un STOP, le STOP repart et l'hôte est appelé."""
    tc, sorties, pilotes = arme()
    tc.action("stop", "ecran", None, 1050)
    sorties.clear()
    _avec_temoin(tc, pilotes, sorties)
    assert tc.action("eteindre", "ecran", None, 1051) == ""
    assert sorties == [ANIMATION_OFF, STOP_CONSOLE, SON_OFF, HOTE]


def test_eteindre_l_arret_vaut_aussi_contre_le_rebond():
    """Le STOP d'« Éteindre » est un STOP comme les autres : GO refusé pendant 1 s (hôte qui refuse :
    pas d'extinction en cours, c'est bien l'anti-rebond qui parle)."""
    tc, sorties, pilotes = arme()
    _avec_temoin(tc, pilotes, sorties, pose=False)
    tc.action("eteindre", "ecran", None, 1060)
    assert tc.action("go", "ecran", None, 2059) == "refusé : arrêté à l'instant, retouche dans 1 s"


def test_eteindre_le_stop_part_meme_si_l_hote_refuse():
    tc, sorties, pilotes = arme()
    _avec_temoin(tc, pilotes, sorties, pose=False)
    assert tc.action("eteindre", "ecran", None, 1060) == "refusé : extinction impossible (hôte erreur)"
    assert tc._refus["code"] == "extinction_impossible"
    assert sorties == [ZERO] * 5 + [ANIMATION_OFF, STOP_CONSOLE, SON_OFF, HOTE] and tc._arme is False


# ---------------------------------------------------------------- le pilote `hote` du matériel
def _config(demande):
    return reglages.valider({"hote": {"demande": demande}})


def test_pilote_hote_ecrit_la_demande_dans_le_dossier_monte(tmp_path):
    hote = HoteFichier()
    hote.preparer(_config(str(tmp_path / "demande")))
    assert hote.sante() == "ok" and not (tmp_path / "demande").exists()
    assert hote.eteindre() is True
    assert (tmp_path / "demande").read_text(encoding="utf-8") == "eteindre\n"


def test_pilote_hote_sans_chemin_absent_rien_n_est_ecrit():
    hote = HoteFichier()
    hote.preparer(_config(""))
    assert hote.sante() == "absent" and hote.eteindre() is False


def test_pilote_hote_dossier_pas_monte_erreur_sans_exception(tmp_path):
    hote = HoteFichier()
    hote.preparer(_config(str(tmp_path / "pas-monte" / "demande")))
    assert hote.sante() == "erreur" and hote.eteindre() is False
    assert not (tmp_path / "pas-monte").exists()


def test_le_pilote_materiel_assemble_l_hote(tmp_path):
    config = reglages.charger(MONO / "packages" / "telecommande_core" / "config" / "telecommande.yaml")
    pilotes = materiel.fabrique(config)
    assert isinstance(pilotes.hote, HoteFichier) and pilotes.hote.sante() == "absent"


def test_le_pilote_sim_note_la_demande():
    hote = sim.HoteSim()
    assert (hote.eteindre(), hote.eteindre(), hote.demandes, hote.sante()) == (True, True, 2, "ok")


# ---------------------------------------------------------------- l'hôte : montage et unité systemd
def _unite(nom):
    lecteur = configparser.ConfigParser(interpolation=None, strict=False)
    lecteur.optionxform = str
    lecteur.read(SYSTEMD / nom, encoding="utf-8")
    return lecteur


def test_le_fichier_de_la_machine_le_montage_et_l_unite_disent_le_meme_chemin():
    """telecommande.yaml (dans le conteneur) = le montage du compose ; l'unité .path surveille le même
    fichier côté hôte, dans /run (tmpfs : une demande ne survit pas au redémarrage)."""
    demande = reglages.charger(MONO / "machines" / "telecommande" / "telecommande.yaml")["hote"]["demande"]
    assert demande == "/hote/extinction/demande"
    compose = yaml.safe_load((MONO / "machines" / "telecommande" / "docker" / "arm" / "docker-compose-arm.yml")
                             .read_text(encoding="utf-8"))
    assert f"{DOSSIER_HOTE}:/hote/extinction" in compose["services"]["dadou-telecommande"]["volumes"]
    chemin = _unite("didier-extinction.path")
    assert dict(chemin["Path"]) == {"PathExists": f"{DOSSIER_HOTE}/demande", "MakeDirectory": "yes",
                                    "Unit": "didier-extinction.service"}
    assert dict(chemin["Install"]) == {"WantedBy": "multi-user.target"}


def test_l_unite_de_service_ne_s_active_jamais_seule():
    """Le service n'a pas de section [Install] : seul le .path le déclenche (jamais au déploiement)."""
    service = _unite("didier-extinction.service")
    assert service.sections() == ["Unit", "Service"] and service["Service"]["Type"] == "oneshot"


def test_l_unite_efface_la_demande_puis_appelle_systemctl_poweroff(tmp_path):
    """La commande de l'unité, jouée avec un FAUX `systemctl` SEUL dans le PATH (le vrai est
    injoignable : ni /usr/bin ni /bin) et le dossier de l'hôte remplacé par un dossier temporaire."""
    commande = _unite("didier-extinction.service")["Service"]["ExecStart"]
    assert commande == ("/bin/sh -c '/bin/rm -f /run/didier-extinction/demande; exec systemctl poweroff'")
    assert "/systemctl" not in commande                     # un chemin absolu contournerait le faux
    faux = tmp_path / "faux"
    faux.mkdir()
    trace = tmp_path / "appels"
    (faux / "systemctl").write_text(f'#!/bin/sh\necho "$@" >> {trace}\n', encoding="utf-8")
    (faux / "systemctl").chmod(0o755)
    hote = tmp_path / "run"
    hote.mkdir()
    (hote / "demande").write_text("eteindre\n", encoding="utf-8")
    script = commande.split("'")[1].replace(DOSSIER_HOTE, str(hote))
    assert shutil.which("systemctl", path=str(faux)) == str(faux / "systemctl")
    fini = subprocess.run(["/bin/sh", "-c", script], env={"PATH": str(faux)}, timeout=10)
    assert fini.returncode == 0
    assert trace.read_text(encoding="utf-8") == "poweroff\n"
    assert not (hote / "demande").exists()


def test_la_machine_installe_le_path_active_et_le_service_inerte():
    """machine.yml : le .path dans `unites_systemd` (copié, activé, démarré) ; le .service dans
    `unites_systemd_declenchees` (copié, JAMAIS démarré : le démarrer éteindrait le Pi au déploiement)."""
    machine = yaml.safe_load((MONO / "machines" / "telecommande" / "machine.yml").read_text(encoding="utf-8"))
    assert machine["unites_systemd"] == ["{{ machines_dir }}/telecommande/systemd/didier-extinction.path"]
    assert machine["unites_systemd_declenchees"] == [
        "{{ machines_dir }}/telecommande/systemd/didier-extinction.service"]
    assert sorted(os.listdir(SYSTEMD)) == ["didier-extinction.path", "didier-extinction.service"]

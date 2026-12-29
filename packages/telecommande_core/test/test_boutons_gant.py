"""« Boutons du gant » (spec L4 décision 79, T219) : réassigner une touche depuis l'écran, et la garder.
Le gant est le VRAI pilote sur un port FACTICE (faux_materiel.Port) ; les trames viennent de
`encode_gant` (gravée par test_pilotes_gant.py), l'attendu est écrit EN DUR.

Mutations jouées (chacune rougit au moins un test) :
  - STOP capturé comme une autre touche              -> test_le_bouton_de_stop_fait_stop_pendant_l_attente
  - gant pas lu pendant l'attente (STOP perdu)       -> test_le_bouton_de_stop_fait_stop_pendant_l_attente
  - STOP qui laisse l'attente ouverte                -> test_le_bouton_de_stop_…, test_le_stop_de_l_ecran_…
  - « Aucun » admis pour STOP                        -> test_stop_n_est_jamais_sans_bouton
  - touche retenue ET exécutée                       -> test_la_premiere_touche_est_retenue_et_n_agit_pas
  - rebond de la touche retenue exécuté              -> test_le_rebond_de_la_touche_retenue_n_agit_pas
  - touche déjà prise laissée aux deux actions       -> test_une_touche_deja_prise_change_d_action
  - fichier corrompu qui lève, ou cru sans validation -> test_fichier_refuse_table_du_yaml_dite_au_journal
  - écriture directe, sans renommage                 -> test_une_ecriture_coupee_laisse_l_ancien_fichier
Relecture adverse du 29/12 :
  - aucun silence après un STOP                      -> test_apres_un_stop_le_gant_ne_fait_que_stop_pendant_une_seconde
  - délai compté depuis l'appui                      -> test_un_bouton_tenu_puis_qui_tremble_n_agit_pas
  - aucun silence à l'expiration                     -> test_un_appui_juste_apres_l_expiration_n_agit_pas
  - STOP changé au premier appui, ou par un rebond   -> test_stop_change_de_bouton_en_deux_appuis, test_un_rebond_…
  - dernier front retenu, pas le premier             -> test_deux_touches_ensemble_la_premiere_est_retenue
  - délai compté depuis le dernier contact           -> test_aucun_contact_ne_prolonge_l_attente
  - « Retour » touché deux fois ouvre une attente    -> test_retour_touche_deux_fois_n_ouvre_pas_une_attente
  - fichier provisoire ailleurs                      -> test_le_fichier_provisoire_est_dans_le_meme_dossier
Seconde relecture adverse du 29/12 (filtre_gant.py) :
  - touche du silence pas suspecte, ou pas tant que tenue -> test_une_touche_tenue_a_travers_le_silence_…
  - silence de tout le gant prolongé par une touche  -> test_un_bouton_retenu_puis_colle_ne_rend_muet_que_lui
  - touche tenue hors silence suspecte               -> test_hors_silence_l_anti_rebond_ne_change_pas
  - attente muette pendant le silence                -> test_un_autre_bouton_est_accepte_pendant_le_silence_…
  - silence pas redaté après l'écriture              -> test_une_ecriture_lente_ne_mange_pas_le_silence
  - collé jamais dit, ou qui masque un bandeau       -> test_un_bouton_colle_…, test_le_stop_colle_…
  - garde datée d'un écran en panne                  -> test_la_garde_ne_se_date_que_d_une_image_affichee
  - gant lu avant le contact                         -> test_contact_et_appui_au_meme_tic
"""
import json
import sys

import pytest

import faux_materiel
from telecommande_core import ecran, logique, reglages
from telecommande_core.pilotes import serie, sim
from telecommande_core.pilotes.base import Pilotes
from test_roues import arme

CHEMIN = "/faux/gant"
YAML = {"suivant": 4, "stop": 1, "stop_impro": 6, "c_est_moi": 7, "regard_libre": 9}
STOP_PAGE = [("animation", False, 0), ("jeu/console", {"cmd": "stop"}, 0), ("audio", "stop", 0)]
RIEN = b"G;0;000;3a\n"
T = 5000


def trame(masque):
    """Une trame du gant : le bit n du masque = la touche n enfoncée."""
    from telecommande_core.pilotes.trames import encode_gant
    return encode_gant(1, masque).encode()


def _tc(monkeypatch, memoire=""):
    """Réglages ouvert à T, manche désarmé, gant réel relâché ; sorties vidées."""
    tc, sorties, pilotes = arme()
    port = faux_materiel.Port()
    monkeypatch.setitem(sys.modules, "serial", faux_materiel.serial({CHEMIN: port}))
    gant = serie.Gant(lambda: 100.0)
    gant.preparer({"gant": {"port": CHEMIN, "touches": YAML, "memoire": str(memoire)}})
    gant.lecteur._fil.join(2)
    port.emettre(RIEN)
    assert gant.lire() == []
    tc.pilotes = Pilotes(pilotes.ecran, pilotes.toucher, gant, pilotes.manche, pilotes.hote)
    tc.action("onglet", "ecran", "reglages", T)
    sorties.clear()
    return tc, sorties, port, gant


def _attendre(tc, action, t=T):
    assert tc.action("choisir", "ecran", 4, t) == "" and tc.vue(t)["ecran"] == "boutons"
    assert tc.action("reassigner", "ecran", action, t) == "" and tc.vue(t)["ecran"] == "appui"


def _appuyer(tc, port, masque, t):
    port.emettre(trame(masque))
    tc.tic(t)


def _tenir(tc, port, masque, debut, fin):
    """Le même masque à chaque tic de 50 ms, de `debut` à `fin` compris."""
    for t in range(debut, fin + 1, 50):
        _appuyer(tc, port, masque, t)


# ---------------------------------------------------------------- la liste
def test_la_liste_dit_chaque_action_et_son_bouton(monkeypatch):
    tc, sorties, _, _ = _tc(monkeypatch)
    tc.action("choisir", "ecran", 4, T)
    assert [(li["action"], li["val"]) for li in tc.vue(T)["corps"]["lignes"]] == [
        ("stop", "bouton 1 · index 2e"), ("suivant", "bouton 4 · majeur 2e"), ("c_est_moi", "bouton 7 · annulaire 2e"),
        ("regard_libre", "bouton 9 · auriculaire 1er"), ("stop_impro", "bouton 6 · annulaire 1er"),
        ("coupe", "aucun"), ("haut", "aucun"), ("bas", "aucun"), ("bug", "aucun")]
    assert logique._bouton_gant(0) == "bouton 0 · index 1er" and logique._bouton_gant(11) == "bouton 11 · auriculaire 3e"
    assert sorties == []


def test_l_ecran_offre_exactement_ce_que_les_reglages_admettent():
    neuf = {"stop", "suivant", "c_est_moi", "regard_libre", "stop_impro", "coupe", "haut", "bas", "bug"}
    assert set(logique.LIBELLES_GANT) == set(reglages.ACTIONS_GANT_ADMISES) == neuf
    assert neuf <= set(logique.ACTIONS)


# ---------------------------------------------------------------- retenir un bouton
def test_la_premiere_touche_est_retenue_et_n_agit_pas(monkeypatch):
    """La touche 9 faisait REGARD LIBRE : retenue pour « Noter un bug », elle n'envoie rien ; relâchée puis
    renfoncée plus tard, elle note."""
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "bug")
    _appuyer(tc, port, 0x200, T + 50)
    assert sorties == [] and tc.vue(T + 50)["ecran"] == "boutons"
    assert gant.touches == {"suivant": 4, "stop": 1, "stop_impro": 6, "c_est_moi": 7, "bug": 9}
    _appuyer(tc, port, 0x000, T + 100)
    _appuyer(tc, port, 0x200, T + 2000)
    assert [t for t, _, _ in sorties] == ["ticket"]


def test_une_touche_deja_prise_change_d_action(monkeypatch, tmp_path):
    tc, sorties, port, gant = _tc(monkeypatch, tmp_path / "gant.json")
    _attendre(tc, "suivant")
    _appuyer(tc, port, 0x080, T + 50)                                  # la 7 : C'EST MOI
    assert gant.touches == {"stop": 1, "stop_impro": 6, "regard_libre": 9, "suivant": 7}
    assert tc.vue(T + 50)["flash"] == "Suivant = bouton 7 · pris à C'est moi" and sorties == []


def test_le_rebond_de_la_touche_retenue_n_agit_pas(monkeypatch):
    """Un bouton qui tremble (T53) : un second front pendant le silence. Il en repousse la fin pour LUI."""
    tc, sorties, port, _ = _tc(monkeypatch)
    _attendre(tc, "coupe")
    port.emettre(trame(0x020))
    _appuyer(tc, port, 0x000, T + 50)
    tc.tic(T + 50)                                                     # le silence court depuis ce tic
    port.emettre(trame(0x020))
    _appuyer(tc, port, 0x000, T + 1049)
    port.emettre(trame(0x020))
    _appuyer(tc, port, 0x000, T + 2048)
    assert sorties == []
    _appuyer(tc, port, 0x020, T + 2049)                                # 1,000 s après ce second front : l'action
    assert sorties == [("audio", "stop", 0), ("animation", False, 0)]


def test_un_bouton_tenu_puis_qui_tremble_n_agit_pas(monkeypatch):
    """Tenu 1,5 s : la seconde se compte depuis le RELÂCHEMENT (relecture du 29/12)."""
    tc, sorties, port, _ = _tc(monkeypatch)
    _attendre(tc, "coupe")
    _appuyer(tc, port, 0x020, T + 50)
    for t in range(T + 100, T + 1551, 50):
        tc.tic(t)                                                       # toujours tenu, jusqu'à T + 1550
    _appuyer(tc, port, 0x000, T + 1600)
    port.emettre(trame(0x020))
    _appuyer(tc, port, 0x000, T + 1650)                                # il tremble
    assert sorties == []
    _appuyer(tc, port, 0x020, T + 2600)
    assert sorties == [("audio", "stop", 0), ("animation", False, 0)]


def test_deux_touches_ensemble_la_premiere_est_retenue(monkeypatch):
    """La 5 et la 10 au même tic, la 10 d'abord dans le temps : c'est elle, pas la dernière."""
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "coupe")
    port.emettre(trame(0x400))
    _appuyer(tc, port, 0x420, T + 50)
    assert gant.touches == {**YAML, "coupe": 10} and sorties == []


def test_tenues_suit_la_derniere_trame_et_le_port(monkeypatch):
    _, _, port, gant = _tc(monkeypatch)
    port.emettre(trame(0x810))
    assert gant.lire_fronts() == [4, 11] and gant.tenues() == [4, 11]
    port.emettre(trame(0x010))
    assert gant.lire_fronts() == [] and gant.tenues() == [4]
    port.branche = False
    assert gant.lire_fronts() == [] and gant.tenues() == []


def test_le_changement_est_ecrit_au_journal(monkeypatch, tmp_path):
    for memoire, texte in ((tmp_path / "gant.json", "gant : table changée à l'écran : "),
                           ("", "gant : table changée à l'écran, PAS gardée : ")):
        tc, _, port, _ = _tc(monkeypatch, memoire)
        lignes = []
        tc.journal = lignes.append
        _attendre(tc, "suivant")
        _appuyer(tc, port, 0x400, T + 50)
        assert lignes == [texte + "{'suivant': 10, 'stop': 1, 'stop_impro': 6, 'c_est_moi': 7, 'regard_libre': 9}"]


def test_stop_passe_juste_apres_une_touche_retenue(monkeypatch):
    tc, sorties, port, _ = _tc(monkeypatch)
    _attendre(tc, "coupe")
    _appuyer(tc, port, 0x020, T + 50)
    _appuyer(tc, port, 0x022, T + 100)
    assert sorties == STOP_PAGE


def test_aucun_libere_l_action(monkeypatch):
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "suivant")
    assert tc.action("liberer", "ecran", None, T) == ""
    assert gant.touches == {"stop": 1, "stop_impro": 6, "c_est_moi": 7, "regard_libre": 9}
    assert tc.vue(T)["ecran"] == "boutons"
    _appuyer(tc, port, 0x010, T + 2000)                                # la 4 ne fait plus rien
    assert sorties == []


def test_retour_et_dix_secondes_abandonnent(monkeypatch):
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "suivant")
    tc.action("retour", "ecran", None, T)
    assert tc.vue(T)["ecran"] == "boutons"
    tc.action("reassigner", "ecran", "suivant", T)
    tc.tic(T + 9999)
    assert tc.vue(T + 9999)["ecran"] == "appui"
    tc.tic(T + 10000)
    assert tc.vue(T + 10000)["ecran"] == "boutons" and gant.touches == YAML
    assert tc.vue(T + 10000)["flash"] == "abandonné, rien de changé"
    port.emettre(RIEN)
    tc.action("retour", "ecran", None, T + 10000)
    assert tc.vue(T + 10000)["ecran"] == "reglages"
    assert tc.action("liberer", "ecran", None, T + 10000) != "" and gant.touches == YAML    # un contact en retard
    _appuyer(tc, port, 0x080, T + 11000)                               # 1 s après, le gant agit de nouveau
    assert sorties == [("designate", "on", 0)]


def test_un_appui_juste_apres_l_expiration_n_agit_pas(monkeypatch):
    """50 ms trop tard : la touche 7, visée pour « Couper », ferait C'EST MOI, son ancienne action."""
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "coupe")
    tc.tic(T + 10000)
    port.emettre(trame(0x080))
    _appuyer(tc, port, 0x000, T + 10050)
    assert sorties == [] and gant.touches == YAML
    _appuyer(tc, port, 0x002, T + 10100)                               # STOP, lui, part
    assert sorties == STOP_PAGE


def test_aucun_contact_ne_prolonge_l_attente(monkeypatch):
    """Ni un contact à côté, ni l'action touchée une seconde fois."""
    tc, _, _, _ = _tc(monkeypatch)
    _attendre(tc, "suivant")
    tc.tic(T + 200)
    tc._toucher(5, 100, T + 9000)
    tc.action("reassigner", "ecran", "suivant", T + 9500)
    tc.tic(T + 9999)
    assert tc.vue(T + 9999)["ecran"] == "appui"
    tc.tic(T + 10000)
    assert tc.vue(T + 10000)["ecran"] == "boutons"


def test_gant_debranche_l_ecran_d_attente_le_dit(monkeypatch):
    tc, _, port, gant = _tc(monkeypatch)
    _attendre(tc, "suivant")
    assert tc.vue(T)["corps"]["consigne"] == "Appuie sur le bouton du gant"
    gant.horloge = lambda: 101.1                                        # 1,1 s sans trame : erreur
    assert tc.vue(T)["corps"]["consigne"] == "Le gant ne répond plus"
    port.branche = False
    tc.tic(T + 50)
    assert tc.vue(T + 50)["corps"]["consigne"] == "Gant débranché"


# ---------------------------------------------------------------- STOP
def test_le_bouton_de_stop_fait_stop_pendant_l_attente(monkeypatch):
    """Enfoncé avec la touche 0 (libre, rendue avant lui) : STOP seul, rien de retenu, attente fermée."""
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "suivant")
    _appuyer(tc, port, 0x003, T + 50)
    assert sorties == STOP_PAGE and gant.touches == YAML
    vue = tc.vue(T + 50)
    assert vue["ecran"] == "boutons" and vue["flash"].endswith(" · ce bouton reste à STOP")


@pytest.mark.parametrize("origine", ["gant", "ecran"])
def test_apres_un_stop_le_gant_ne_fait_que_stop_pendant_une_seconde(monkeypatch, origine):
    """Décision 78 complétée : la réplique ne part plus 50 ms après le STOP. À 1,000 s, une touche pas vue
    pendant le silence agit ; la 7, vue à T + 999, attend 1 s de plus."""
    tc, sorties, port, _ = _tc(monkeypatch)
    tc.action("stop", origine, None, T)
    sorties.clear()
    port.emettre(trame(0x080))
    _appuyer(tc, port, 0x000, T + 50)
    port.emettre(trame(0x080))
    _appuyer(tc, port, 0x000, T + 999)
    assert sorties == []
    _appuyer(tc, port, 0x280, T + 1000)
    assert sorties == [("designate", "off", 0)]
    _appuyer(tc, port, 0x000, T + 1050)
    _appuyer(tc, port, 0x080, T + 2000)
    assert sorties == [("designate", "off", 0), ("designate", "on", 0)]


def test_apres_un_stop_un_second_stop_part_aussitot(monkeypatch):
    tc, sorties, port, _ = _tc(monkeypatch)
    port.emettre(trame(0x002))
    _appuyer(tc, port, 0x000, T)
    _appuyer(tc, port, 0x012, T + 50)
    assert sorties == STOP_PAGE * 2


def test_un_desarmement_sans_stop_ne_fait_pas_taire_le_gant(monkeypatch):
    """Le silence suit un STOP, pas l'anti-rebond d'Armer : Réglages touché manche armé, puis SUIVANT."""
    tc, sorties, port, _ = _tc(monkeypatch)
    tc._arme = True
    tc.action("onglet", "ecran", "reglages", T)
    sorties.clear()
    _appuyer(tc, port, 0x080, T + 50)
    assert sorties == [("designate", "on", 0)]


def test_stop_change_de_bouton_en_deux_appuis(monkeypatch):
    """Un seul appui ne suffit pas : l'écran demande le second, et l'ancien bouton reste STOP."""
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "stop")
    assert tc.vue(T)["corps"]["consigne"] == "Appuie DEUX FOIS sur le même bouton"
    _appuyer(tc, port, 0x010, T + 50)
    assert gant.touches == YAML and tc.vue(T + 50)["corps"]["consigne"] == "Bouton 4 : relâche, attends"
    _appuyer(tc, port, 0x000, T + 100)
    assert tc.vue(T + 1050)["corps"]["consigne"] == "Bouton 4 : appuie ENCORE"
    _appuyer(tc, port, 0x002, T + 1100)                                # l'ancien bouton : STOP, tout de suite
    assert sorties == STOP_PAGE and gant.touches == YAML and tc.vue(T + 1100)["ecran"] == "boutons"
    _appuyer(tc, port, 0x000, T + 1150)
    tc.action("reassigner", "ecran", "stop", T + 2500)
    _appuyer(tc, port, 0x010, T + 2550)                                # l'attente rouverte repart de zéro
    assert gant.touches == YAML and tc.vue(T + 2550)["ecran"] == "appui"


def test_un_rebond_ou_un_autre_bouton_ne_confirme_pas_stop(monkeypatch):
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "stop")
    port.emettre(trame(0x010) + trame(0x000))
    _appuyer(tc, port, 0x010, T + 50)                                  # il tremble au même tic
    _appuyer(tc, port, 0x000, T + 100)
    port.emettre(trame(0x010))
    _appuyer(tc, port, 0x000, T + 900)                                 # puis moins d'une seconde après
    assert gant.touches == YAML
    _appuyer(tc, port, 0x080, T + 2000)                                # un autre : c'est lui qu'il faut répéter
    assert gant.touches == YAML and tc.vue(T + 2000)["corps"]["consigne"] == "Bouton 7 : relâche, attends"
    _appuyer(tc, port, 0x000, T + 2050)
    _appuyer(tc, port, 0x080, T + 3100)
    assert gant.touches == {"suivant": 4, "stop": 7, "stop_impro": 6, "regard_libre": 9} and sorties == []
    _appuyer(tc, port, 0x000, T + 3150)
    _appuyer(tc, port, 0x080, T + 3200)                                # le STOP réaffecté part dans le silence
    assert sorties == STOP_PAGE


def test_stop_change_de_bouton_l_ancien_ne_fait_plus_rien(monkeypatch):
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "stop")
    port.emettre(trame(0x010))
    _appuyer(tc, port, 0x000, T + 50)
    _appuyer(tc, port, 0x010, T + 1050)
    assert gant.touches == {"stop": 4, "stop_impro": 6, "c_est_moi": 7, "regard_libre": 9} and sorties == []
    _appuyer(tc, port, 0x002, T + 3000)
    assert sorties == []
    _appuyer(tc, port, 0x012, T + 3050)
    assert sorties == STOP_PAGE


def test_stop_n_est_jamais_sans_bouton(monkeypatch):
    tc, _, _, gant = _tc(monkeypatch)
    _attendre(tc, "stop")
    assert tc.vue(T)["corps"]["liberer"] == ""
    assert [z[4] for z in ecran.zones(tc.vue(T))[4:]] == ["stop", "retour"]        # le pied, puis « Retour »
    assert tc.action("liberer", "ecran", None, T) == "refusé : STOP garde toujours un bouton"
    assert gant.touches == YAML


def test_le_stop_de_l_ecran_reste_au_pied_et_ferme_l_attente(monkeypatch):
    tc, sorties, _, gant = _tc(monkeypatch)
    _attendre(tc, "suivant")
    tc.tic(T + 200)                                                     # l'attente est affichée
    tc._toucher(418, 290, T + 300)
    assert sorties == STOP_PAGE and tc.vue(T + 300)["ecran"] == "boutons" and gant.touches == YAML


# ---------------------------------------------------------------- touches suspectes (seconde relecture)
@pytest.mark.parametrize("origine", ["gant", "ecran"])
def test_une_touche_tenue_a_travers_le_silence_ne_part_pas_en_tremblant(monkeypatch, origine):
    """STOP à T, la 7 effleurée à T + 50, tenue, relâchée à T + 1300 en tremblant : rien ne part. Les autres
    touches, elles, agissent dès la fin du silence, et la 7 une seconde après son relâchement."""
    tc, sorties, port, _ = _tc(monkeypatch)
    tc.action("stop", origine, None, T)
    sorties.clear()
    _tenir(tc, port, 0x080, T + 50, T + 1250)
    port.emettre(trame(0x000) + trame(0x080))
    _appuyer(tc, port, 0x000, T + 1300)
    port.emettre(trame(0x080))
    _appuyer(tc, port, 0x000, T + 1350)
    assert sorties == []
    _appuyer(tc, port, 0x200, T + 1400)
    assert sorties == [("designate", "off", 0)]
    _appuyer(tc, port, 0x080, T + 2249)
    _appuyer(tc, port, 0x000, T + 2299)
    assert sorties == [("designate", "off", 0)]                        # renfoncée 1 ms trop tôt, relâchée
    _appuyer(tc, port, 0x080, T + 3249)
    assert sorties == [("designate", "off", 0), ("designate", "on", 0)]


def test_une_touche_deja_tenue_au_stop_est_suspecte_aussi(monkeypatch):
    tc, sorties, port, _ = _tc(monkeypatch)
    _tenir(tc, port, 0x080, T, T + 500)
    sorties.clear()
    _tenir(tc, port, 0x082, T + 550, T + 1700)
    port.emettre(trame(0x000))
    _appuyer(tc, port, 0x080, T + 1750)
    assert sorties == STOP_PAGE


def test_hors_silence_l_anti_rebond_ne_change_pas(monkeypatch):
    """Sans STOP avant : chaque front agit, un tremblement compris, comme avant la décision 78."""
    tc, sorties, port, _ = _tc(monkeypatch)
    _tenir(tc, port, 0x080, T, T + 1500)
    port.emettre(trame(0x000))
    _appuyer(tc, port, 0x080, T + 1550)
    assert sorties == [("designate", "on", 0)] * 2


def test_un_bouton_retenu_puis_colle_ne_rend_muet_que_lui(monkeypatch):
    """T220 (3) : la 5 retenue pour « Couper » reste enfoncée ; la 7 agit 1 s après, et STOP toujours."""
    tc, sorties, port, _ = _tc(monkeypatch)
    _attendre(tc, "coupe")
    _tenir(tc, port, 0x020, T + 50, T + 1050)
    _appuyer(tc, port, 0x0A0, T + 1099)
    _appuyer(tc, port, 0x020, T + 1100)
    assert sorties == []
    _appuyer(tc, port, 0x220, T + 1150)
    assert sorties == [("designate", "off", 0)]
    sorties.clear()
    _appuyer(tc, port, 0x022, T + 1200)
    assert sorties == STOP_PAGE


def test_un_appui_apres_l_expiration_tenu_puis_tremblant_n_agit_pas(monkeypatch):
    """T220 (4) : la 7 enfoncée 50 ms trop tard, tenue 2 s, tremble au relâchement."""
    tc, sorties, port, _ = _tc(monkeypatch)
    _attendre(tc, "coupe")
    tc.tic(T + 10000)
    _tenir(tc, port, 0x080, T + 10050, T + 12050)
    port.emettre(trame(0x000))
    _appuyer(tc, port, 0x080, T + 12100)
    assert sorties == []


def test_la_touche_de_stop_n_est_jamais_suspecte(monkeypatch):
    """La 4 devient STOP et reste tenue, relâchée après le silence : STOP au premier front, et à chacun."""
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "stop")
    _tenir(tc, port, 0x010, T + 50, T + 100)
    _appuyer(tc, port, 0x000, T + 150)
    _tenir(tc, port, 0x010, T + 1200, T + 2500)
    assert gant.touches["stop"] == 4 and sorties == []
    port.emettre(trame(0x000))
    _appuyer(tc, port, 0x010, T + 2550)
    assert sorties == STOP_PAGE
    port.emettre(trame(0x000))
    _appuyer(tc, port, 0x010, T + 2600)
    assert sorties == STOP_PAGE * 2


def test_un_autre_bouton_est_accepte_pendant_le_silence_de_l_attente(monkeypatch):
    """Le premier appui de STOP ouvre un silence : la 7, enfoncée 50 ms après la 4, compte quand même."""
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "stop")
    _appuyer(tc, port, 0x010, T + 50)
    _appuyer(tc, port, 0x090, T + 100)
    assert tc.vue(T + 100)["corps"]["consigne"] == "Bouton 7 : relâche, attends"
    tc.action("stop", "ecran", None, T + 150)                          # et dans le silence d'un STOP
    sorties.clear()
    tc._garde_ms = None                                                 # la garde de l'écran n'est pas le sujet
    tc.action("reassigner", "ecran", "coupe", T + 200)
    _appuyer(tc, port, 0x0B0, T + 250)
    assert gant.touches == {**YAML, "coupe": 5} and sorties == []


def test_une_ecriture_lente_ne_mange_pas_le_silence(monkeypatch):
    """L'affectation à T + 50 bloque le tic 1,5 s : le silence court du tic SUIVANT, pas d'avant l'écriture."""
    tc, sorties, port, _ = _tc(monkeypatch)
    _attendre(tc, "coupe")
    _appuyer(tc, port, 0x020, T + 50)
    port.emettre(trame(0x000) + trame(0x020) + trame(0x080))
    _appuyer(tc, port, 0x000, T + 1550)
    _appuyer(tc, port, 0x080, T + 2549)
    assert sorties == []
    _appuyer(tc, port, 0x200, T + 2550)
    assert sorties == [("designate", "off", 0)]


# ---------------------------------------------------------------- touches collées
def test_un_bouton_colle_se_dit_a_l_ecran_tant_que_ca_dure(monkeypatch):
    tc, sorties, port, gant = _tc(monkeypatch)
    _tenir(tc, port, 0x100, T, T + 4950)                               # la 8, sans action
    assert tc.vue(T + 4999)["flash"] == ""
    tc.tic(T + 5000)
    assert tc.vue(T + 5000)["flash"] == "bouton 8 collé" and sorties == []
    assert tc.vue(T + 60000)["flash"] == "bouton 8 collé"
    tc._dire("problème noté", T + 60000)
    assert tc.vue(T + 60000)["flash"] == "problème noté"               # un bandeau plus récent passe devant
    tc._stop, tc._stop_ms = "attente", T + 60000
    assert tc.vue(T + 63001)["flash"] == "STOP non reçu · retente"    # l'alarme du STOP aussi
    tc._stop = None
    gant.horloge = lambda: 101.1
    assert tc.vue(T + 63001)["flash"] == ""                             # gant muet : on n'en sait plus rien
    gant.horloge = lambda: 100.0
    _appuyer(tc, port, 0x000, T + 63050)
    assert tc.vue(T + 63050)["flash"] == ""


def test_un_bouton_relache_puis_renfonce_n_est_pas_colle(monkeypatch):
    tc, _, port, _ = _tc(monkeypatch)
    _tenir(tc, port, 0x080, T, T + 3000)
    port.emettre(trame(0x000))
    _tenir(tc, port, 0x080, T + 3050, T + 8000)                        # relâché entre deux tics
    assert tc.vue(T + 8049)["flash"] == "" and tc.vue(T + 8050)["flash"] == "bouton 7 collé"


def test_le_stop_colle_se_dit_meme_arme_et_ne_retient_aucun_stop(monkeypatch):
    """Avec un autre bouton collé, c'est STOP qui se dit ; celui de l'écran part, celui du gant aussi dès
    qu'il se décolle. Conduire n'a pas de bandeau : la ligne du compte à rebours le dit, quand elle est libre."""
    tc, sorties, port, _ = _tc(monkeypatch)
    _tenir(tc, port, 0x003, T, T + 5000)
    assert sorties == STOP_PAGE
    assert tc.vue(T + 5000)["flash"] == "STOP du gant collé : STOP à l'écran"
    tc._arme, tc._centre_ms = True, None
    assert tc.vue(T + 5000)["corps"]["compte"] == "STOP du gant collé : STOP à l'écran"
    tc._centre_ms = T + 5000
    assert tc.vue(T + 5000)["corps"]["compte"] == "au centre : désarmé dans 10 s"
    tc._arme = False
    sorties.clear()
    tc.action("stop", "ecran", None, T + 5050)
    port.emettre(trame(0x001))
    _appuyer(tc, port, 0x003, T + 5100)
    assert sorties == STOP_PAGE * 2


# ---------------------------------------------------------------- contact et appui au même tic
def test_contact_et_appui_au_meme_tic(monkeypatch):
    """Le contact passe d'abord : l'action touchée retient l'appui, un STOP touché l'efface."""
    tc, sorties, port, gant = _tc(monkeypatch)
    tc.action("choisir", "ecran", 4, T)
    tc.tic(T)
    port.emettre(trame(0x080))
    _toucher(tc, 100, 210, T + 1000)                                    # « Noter un bug », la 7 en même temps
    assert gant.touches == {"suivant": 4, "stop": 1, "stop_impro": 6, "regard_libre": 9, "bug": 7} and sorties == []
    port.emettre(trame(0x200))
    _toucher(tc, 418, 290, T + 3000)
    assert sorties == STOP_PAGE


# ---------------------------------------------------------------- la garde d'apparition
def _toucher(tc, x, y, t):
    tc.pilotes.toucher.injecter(x, y)
    tc.tic(t)


def test_retour_touche_deux_fois_n_ouvre_pas_une_attente(monkeypatch):
    """« Retour » de l'attente (10, 192) est à la place de « Noter un bug » dans la liste : le second
    contact est refusé jusqu'à 1 s après la première image de la liste, à 1 ms près."""
    tc, _, _, _ = _tc(monkeypatch)
    _attendre(tc, "suivant")
    tc.tic(T + 200)
    _toucher(tc, 100, 210, T + 2000)                                    # la liste s'affiche à ce tic
    assert tc._affichee["ecran"] == "boutons"
    _toucher(tc, 100, 210, T + 2300)
    assert tc.vue(T + 2300)["ecran"] == "boutons" and tc.vue(T + 2300)["flash"] == "refusé : trop tôt, retouche dans 1 s"
    _toucher(tc, 100, 210, T + 2999)
    assert tc.vue(T + 2999)["ecran"] == "boutons" and tc._refus["code"] == "boutons_trop_tot"
    _toucher(tc, 100, 210, T + 3000)
    assert tc.vue(T + 3000)["ecran"] == "appui" and tc.vue(T + 3000)["corps"]["action"] == "Noter un bug"


def test_aucun_refuse_juste_apres_l_apparition_de_l_attente(monkeypatch):
    tc, _, _, gant = _tc(monkeypatch)
    _attendre(tc, "suivant")
    tc.tic(T + 200)                                                     # l'attente est affichée
    _toucher(tc, 350, 220, T + 1199)
    assert gant.touches == YAML and tc.vue(T + 1199)["flash"] == "refusé : trop tôt, retouche dans 1 s"
    _toucher(tc, 350, 220, T + 1200)
    assert gant.touches == {"stop": 1, "stop_impro": 6, "c_est_moi": 7, "regard_libre": 9}


def test_la_garde_ne_se_date_que_d_une_image_affichee(monkeypatch):
    """Écran en panne à T + 200 : personne n'a vu la liste. La seconde court de l'image qui s'affiche."""
    tc, _, _, _ = _tc(monkeypatch)
    tc.action("choisir", "ecran", 4, T)
    tc.pilotes.ecran.sante = lambda: "erreur"
    tc.tic(T + 200)
    tc.pilotes.ecran.sante = lambda: "ok"
    tc.tic(T + 1400)
    _toucher(tc, 100, 210, T + 2399)
    assert tc.vue(T + 2399)["ecran"] == "boutons" and tc._refus["code"] == "boutons_trop_tot"
    _toucher(tc, 100, 210, T + 2400)
    assert tc.vue(T + 2400)["ecran"] == "appui"


def test_la_garde_ne_retient_ni_stop_ni_retour_ni_le_gant(monkeypatch):
    tc, sorties, port, gant = _tc(monkeypatch)
    _attendre(tc, "suivant")
    tc.tic(T + 200)
    _toucher(tc, 418, 290, T + 250)
    assert sorties == STOP_PAGE and tc.vue(T + 250)["ecran"] == "boutons"
    tc.tic(T + 450)
    _toucher(tc, 350, 210, T + 500)                                     # « Retour » de la liste
    assert tc.vue(T + 500)["ecran"] == "reglages"
    _attendre(tc, "suivant", T + 3000)
    tc.tic(T + 3000)
    _appuyer(tc, port, 0x400, T + 3050)
    assert gant.touches["suivant"] == 10


# ---------------------------------------------------------------- jamais manche armé
def test_manche_arme_la_reassignation_ne_s_ouvre_pas():
    """Armé, on est sur Conduire : ses lignes n'existent pas ; passer sur Réglages désarme d'abord."""
    tc, sorties, _ = arme()
    tc.action("choisir", "ecran", 4, 1050)
    assert tc.action("reassigner", "ecran", "suivant", 1050) != ""
    assert tc._arme and tc.sous is None and tc.vue(1050)["ecran"] == "conduite"
    tc.action("onglet", "ecran", "reglages", 1100)
    assert not tc._arme and sorties == [("cmd_vel_remote", (0.0, 0.0), 0)] * 5 + [("jeu/console", {"cmd": "stop"}, 0)]


def test_attente_ouverte_armer_est_refuse_et_conduire_la_ferme(monkeypatch):
    tc, _, _, _ = _tc(monkeypatch)
    _attendre(tc, "suivant")
    assert tc.action("armer", "ecran", None, T) == "refusé : onglet Conduire seulement"
    tc.action("onglet", "ecran", "conduire", T)
    assert tc.sous is None and tc.vue(T)["ecran"] == "armer"


# ---------------------------------------------------------------- la mémoire
def _gant(memoire, touches=YAML):
    gant = sim.GantSim()
    gant.preparer({"gant": {"port": "/x", "touches": touches, "memoire": str(memoire)}})
    return gant


def _demarrer_le_noeud(gant):
    """`noeud.main`, ROS et le gabarit remplacés par des faux ; rend l'appareil factice."""
    from unittest import mock

    from telecommande_core import noeud
    app = mock.MagicMock()
    app.pilote.gant = gant
    app.config = {"rendu_ms": 200, "manche": {"modele": "boitier", "lineaire_max": 0.25}}
    with mock.patch.object(noeud, "NoeudAppareil", return_value=app), mock.patch.object(noeud, "ros"):
        noeud.main()
    return app


def _journal_du_noeud(gant):
    """Ce que `noeud.main` écrit au journal au démarrage."""
    return [appel.args[0] for appel in _demarrer_le_noeud(gant).ros.get_logger().info.call_args_list]


def test_le_noeud_passe_son_domaine_a_la_logique(monkeypatch, tmp_path):
    """La pastille « SIM » (décision 80) lit le domaine du processus, celui où partent les Twist."""
    for domaine, attendu in (("43", True), ("42", False)):
        monkeypatch.setenv("ROS_DOMAIN_ID", domaine)
        etat = _demarrer_le_noeud(_gant(tmp_path / "absent.json")).demarrer.call_args.args[0]
        assert etat.__self__.sim is attendu


def test_la_table_changee_survit_au_redemarrage(monkeypatch, tmp_path):
    memoire = tmp_path / "gant.json"
    tc, _, port, _ = _tc(monkeypatch, memoire)
    _attendre(tc, "suivant")
    _appuyer(tc, port, 0x400, T + 50)
    assert tc.vue(T + 50)["flash"] == "Suivant = bouton 10"
    assert json.loads(memoire.read_text()) == {"stop": 1, "stop_impro": 6, "c_est_moi": 7, "regard_libre": 9,
                                               "suivant": 10}
    assert _gant(memoire).touches == {"stop": 1, "stop_impro": 6, "c_est_moi": 7, "regard_libre": 9, "suivant": 10}
    assert [f.name for f in tmp_path.iterdir()] == ["gant.json"]


def test_le_fichier_prime_d_un_seul_bloc(tmp_path):
    """Une action du YAML absente du fichier reste sans touche : pas de mélange des deux tables."""
    (tmp_path / "gant.json").write_text('{"stop": 5}')
    assert _gant(tmp_path / "gant.json").touches == {"stop": 5}


def test_fichier_absent_table_du_yaml_sans_rien_dire(tmp_path):
    gant = _gant(tmp_path / "gant.json")
    assert gant.touches == YAML and gant.origine == "gant : table du YAML"


@pytest.mark.parametrize("contenu", [
    b"", b'{"stop": 1', b"\xff\xfe", b"[" * 200000, b"[1]", b"null", b'{"suivant": 4}', b'{"stop": 12}',
    b'{"stop": 1, "suivant": 1}', b'{"stop": 1, "armer": 2}', b'{"stop": "1"}'])
def test_fichier_refuse_table_du_yaml_dite_au_journal(tmp_path, contenu):
    memoire = tmp_path / "gant.json"
    memoire.write_bytes(contenu)
    gant = _gant(memoire)
    assert gant.touches == YAML and gant.origine.startswith(f"gant : {memoire} refusé, table du YAML (")
    assert _journal_du_noeud(gant) == [gant.origine]


def test_memoire_illisible_un_dossier_table_du_yaml(tmp_path):
    gant = _gant(tmp_path)
    assert gant.touches == YAML and "refusé, table du YAML" in gant.origine


def test_fichier_refuse_dit_a_l_ecran_jusqu_au_premier_contact(monkeypatch, tmp_path):
    """Le STOP du gant n'est peut-être plus sur le bouton qu'on croit : le journal ne suffit pas."""
    memoire = tmp_path / "gant.json"
    memoire.write_text('{"suivant": 4}')
    tc, _, port, _ = _tc(monkeypatch, memoire)
    tc._flash_ms = None                                                 # « manche désarmé » de _tc
    assert tc.vue(T)["flash"] == "gant : réglage perdu, boutons d'origine"
    tc._stop, tc._stop_ms = "attente", T - 3001
    assert tc.vue(T)["flash"] == "STOP non reçu · retente"            # l'alarme du STOP passe devant
    tc._stop = None
    tc._toucher(5, 100, T)
    assert tc.vue(T)["flash"] == ""
    tc.action("choisir", "ecran", 4, T)
    assert tc.vue(T)["corps"]["aide"] == "gant : réglage perdu, boutons d'origine"
    tc.action("reassigner", "ecran", "suivant", T)
    _appuyer(tc, port, 0x400, T + 50)                                  # une table neuve est gardée
    assert tc.vue(T + 50)["corps"]["aide"] == "Touche une action pour changer son bouton (1er : près de la paume)."


def test_fichier_absent_ou_bon_rien_a_l_ecran(monkeypatch, tmp_path):
    (tmp_path / "bon.json").write_text('{"stop": 5}')
    for nom in ("absent.json", "bon.json"):
        assert _tc(monkeypatch, tmp_path / nom)[0].vue(T + 2500)["flash"] == ""


def test_le_fichier_provisoire_est_dans_le_meme_dossier(monkeypatch, tmp_path):
    """`os.replace` échoue entre deux montages : sur le Pi, le dossier des journaux en est un."""
    from telecommande_core.pilotes import table_gant
    vus, vrai = [], table_gant.os.replace
    monkeypatch.setattr(table_gant.os, "replace", lambda a, b: (vus.append((a, b)), vrai(a, b)))
    assert _gant(tmp_path / "gant.json").affecter({"stop": 2}) is True
    assert vus == [(f"{tmp_path}/gant.json.tmp", f"{tmp_path}/gant.json")]


def test_une_ecriture_coupee_laisse_l_ancien_fichier(monkeypatch, tmp_path):
    """Coupure au milieu de l'écriture : le fichier en service garde l'ancienne table, entière."""
    from telecommande_core.pilotes import table_gant
    memoire = tmp_path / "gant.json"
    memoire.write_text('{"stop": 5}')

    def coupee(touches, f):
        f.write('{"sto')
        raise OSError(28, "No space left on device")
    gant = _gant(memoire)
    monkeypatch.setattr(table_gant.json, "dump", coupee)
    assert gant.affecter({"stop": 2}) is False
    assert memoire.read_text() == '{"stop": 5}' and gant.touches == {"stop": 2}


@pytest.mark.parametrize("memoire", ["", "/dossier/absent/gant.json"])
def test_pas_gardee_la_table_sert_quand_meme_et_l_ecran_le_dit(monkeypatch, memoire):
    tc, _, port, gant = _tc(monkeypatch, memoire)
    _attendre(tc, "suivant")
    _appuyer(tc, port, 0x400, T + 50)
    assert gant.touches["suivant"] == 10
    assert tc.vue(T + 50)["flash"] == "changé, mais perdu au redémarrage (pas écrit)"


def test_pas_gardee_la_table_neuve_n_est_plus_celle_du_yaml(monkeypatch, tmp_path):
    """Fichier refusé, puis table neuve impossible à écrire : « boutons d'origine » serait faux."""
    memoire = tmp_path / "gant.json"
    memoire.write_text('{"suivant": 4}')
    tc, _, port, gant = _tc(monkeypatch, memoire)
    gant.memoire = "/dossier/absent/gant.json"
    assert gant.refusee is True
    _attendre(tc, "suivant")
    _appuyer(tc, port, 0x400, T + 50)
    assert gant.refusee is False and gant.touches["suivant"] == 10
    assert tc.vue(T + 50)["corps"]["aide"] == "Touche une action pour changer son bouton (1er : près de la paume)."


# ---------------------------------------------------------------- sans gant, en sim, à l'écran
def test_sans_gant_la_ligne_est_refusee():
    tc, _, _ = arme()
    tc.action("onglet", "ecran", "reglages", T)
    assert tc.action("choisir", "ecran", 4, T) == "refusé : pas de gant sur cette machine"
    assert tc.vue(T)["ecran"] == "reglages"


def test_en_sim_le_sous_ecran_s_affiche_et_l_attente_se_ferme():
    from vues import telecommande
    tc = telecommande()
    tc.action("onglet", "ecran", "reglages", T)
    _attendre(tc, "haut")
    for t in range(T, T + 10050, 50):
        tc.tic(t)
    assert tc.pilotes.ecran.derniere is not None and tc.vue(T + 10050)["ecran"] == "boutons"


def test_les_bandeaux_les_plus_longs_tiennent():
    """440 px, moins la marge de 10 de chaque côté du texte : rien de tronqué."""
    police = ecran._police("sans", 15, 700)
    for texte in ("Couper la réplique = bouton 10 · pris à Haut dans le fil", "STOP envoyé · ce bouton reste à STOP",
                  "STOP non reçu · retente · ce bouton reste à STOP", "changé, mais perdu au redémarrage (pas écrit)",
                  "Haut dans le fil = bouton 10 · pris à Couper la réplique", "abandonné, rien de changé"):
        assert ecran._tronque(texte, police, 440) == texte
    # Le bandeau d'un STOP collé reste sur l'écran Jeu, où la colonne des boutons le raccourcit.
    assert ecran._tronque("STOP du gant collé : STOP à l'écran", police, ecran.JEU_COL_X - 40) == "STOP du gant collé : STOP à l'écran"

"""garde : DEMARRAGE / ARME / VERROU, péremptions, réarmement, durée bornée (§5.5-5.6, §6.2).
Les tics ne tombent jamais pile sur un seuil (arrondi flottant), sauf dans la section T67 qui
vise exprès chaque borne avec des valeurs exactes en binaire."""
import dataclasses
import math

import pytest

from didier_corps_sur.garde import (ARME, DEMARRAGE, VERROU, Garde, ParametresGarde)


def garde(exige=False, duree=0.0):
    return Garde(ParametresGarde(capteur_perime_s=0.30, sante_s=1.0, superviseur_exige=exige,
                                 superviseur_perime_s=1.0, duree_max_mouvement_s=duree, pause_s=1.0,
                                 duree_max_pivot_s=12.0))


def nourrir(g, de, a, battement=False):
    """Balayages valides (et battements) à 10 Hz de `de` à `a` inclus."""
    i = round(de * 10)
    while i <= round(a * 10):
        t = i / 10
        if battement:
            g.battement(t)
        g.balayage_valide(t)
        i += 1


def test_demarrage_sans_capteur():
    g = garde()
    assert g.tic(5.0) == DEMARRAGE
    assert g.cause == "capteur_absent"


def test_demarrage_s_arme_seul_apres_une_seconde_saine():
    g = garde()
    nourrir(g, 0.0, 0.9)
    assert g.etat == DEMARRAGE
    assert g.cause == "sante_en_cours"
    nourrir(g, 1.0, 1.1)
    assert g.etat == ARME


def test_capteur_perdu():
    g = garde()
    nourrir(g, 0.0, 1.0)
    assert g.tic(1.25) == ARME
    assert g.tic(1.35) == VERROU
    assert g.cause == "capteur_perdu"


def test_superviseur_perdu():
    g = garde(exige=True)
    nourrir(g, 0.0, 5.0, battement=True)
    nourrir(g, 5.1, 5.9)                   # l'horloge ne fait qu'avancer (T82)
    assert g.tic(5.95) == ARME
    g.balayage_valide(6.05)
    assert g.tic(6.05) == VERROU
    assert g.cause == "superviseur_perdu"


def test_superviseur_exige_jamais_entendu():
    g = garde(exige=True)
    nourrir(g, 0.0, 3.0)
    assert g.etat == DEMARRAGE
    assert g.cause == "superviseur_absent"
    assert g.superviseur_etat(3.0) == "absent"


def test_superviseur_non_exige():
    assert garde().superviseur_etat(0.0) == "non_exige"


def test_e_stop_verrouille_sur_le_champ():
    g = garde()
    nourrir(g, 0.0, 1.5)
    assert g.noter_e_stop(True, 1.52) == VERROU
    assert g.cause == "e_stop"
    g.noter_e_stop(False, 1.6)
    nourrir(g, 1.6, 2.0)
    assert g.etat == VERROU          # relâcher rend la télécommande, pas l'autonomie


def test_e_stop_au_demarrage_empeche_d_armer():
    g = garde()
    g.noter_e_stop(True, 0.0)
    nourrir(g, 0.0, 2.0)
    assert g.etat == DEMARRAGE
    assert g.cause == "e_stop"


def test_rearmement_cause_presente_refuse():
    g = garde()
    nourrir(g, 0.0, 1.5)
    g.noter_e_stop(True, 1.52)
    nourrir(g, 1.6, 3.0)                 # capteur sain depuis longtemps
    ok, raison = g.rearmer(3.0)
    assert not ok
    assert "e_stop" in raison
    assert g.etat == VERROU


def test_rearmement_superviseur_encore_absent_refuse():
    g = garde(exige=True)
    nourrir(g, 0.0, 2.0, battement=True)
    nourrir(g, 2.1, 4.0)                 # battement coupé à 2,0 → VERROU à 3,1
    assert g.etat == VERROU
    ok, _ = g.rearmer(4.0)
    assert not ok


def test_rearmement_apres_capteur_perdu_attend_une_seconde_saine():
    g = garde()
    nourrir(g, 0.0, 1.0)
    g.tic(1.35)
    assert g.etat == VERROU
    nourrir(g, 2.0, 2.9)                 # sain depuis 2,0
    ok, raison = g.rearmer(2.9)          # 0,9 s
    assert not ok and "sain" in raison
    nourrir(g, 3.0, 3.1)
    ok, _ = g.rearmer(3.1)               # 1,1 s
    assert ok
    assert g.etat == ARME


def test_rearmement_sans_verrou_refuse():
    g = garde()
    assert g.rearmer(0.0)[0] is False


def _bouger(g, de, a, entree_nulle=False):
    """Entrée et sortie du canal follow à 20 Hz, de `de` à `a` inclus."""
    for i in range(round(de * 20), round(a * 20) + 1):
        t = i / 20
        g.noter_entree("follow", t, nulle=entree_nulle)
        g.noter_sortie("follow", t, nulle=entree_nulle or g.pause_duree)


def test_duree_bornee():
    g = garde(duree=4.0)
    _bouger(g, 0.0, 3.95)
    assert not g.pause_duree
    _bouger(g, 4.0, 4.05)
    assert g.pause_duree                 # PAUSE_DUREE à 4,05
    _bouger(g, 4.10, 5.0, entree_nulle=True)
    g.tic(5.0)
    assert g.pause_duree                 # entrées nulles depuis 0,9 s : maintenue
    _bouger(g, 5.05, 5.20, entree_nulle=True)
    g.tic(5.20)
    assert not g.pause_duree             # 1,1 s : levée


def test_duree_bornee_une_entree_qui_insiste_maintient_la_pause():
    g = garde(duree=4.0)
    _bouger(g, 0.0, 6.0)
    assert g.pause_duree


def test_duree_bornee_source_muette():
    g = garde(duree=4.0)
    _bouger(g, 0.0, 4.05)
    assert g.pause_duree
    # Plus rien après 4,05 : muette à 4,55, pause levée 1 s plus tard.
    g.tic(5.50)
    assert g.pause_duree
    g.tic(5.60)
    assert not g.pause_duree


def test_duree_bornee_interrompue_ne_compte_pas():
    # Revue Fable C1 (07/12) : l'interruption doit durer pause_s (1,0 s) pour remettre le compte à
    # zéro — avant, une seule sortie nulle (30 ms) suffisait. Sorties nulles de 3,02 à 4,05 (1,03 s).
    g = garde(duree=4.0)
    _bouger(g, 0.0, 3.0)
    g.noter_sortie("follow", 3.02, nulle=True)
    _bouger(g, 3.05, 4.05, entree_nulle=True)
    _bouger(g, 4.1, 6.5)
    assert not g.pause_duree


def test_duree_bornee_un_zero_bref_ne_remet_pas_le_compte_a_zero():
    """Revue Fable C1 : un zéro anticipé (une sortie nulle) puis la reprise aussitôt — le
    mouvement continue de compter depuis 0,0 : pause au-delà de 4,0 s, à 4,05."""
    g = garde(duree=4.0)
    _bouger(g, 0.0, 3.0)
    g.noter_sortie("follow", 3.02, nulle=True)
    _bouger(g, 3.05, 4.0)
    assert not g.pause_duree
    _bouger(g, 4.05, 4.05)
    assert g.pause_duree


def test_duree_desactivee():
    g = garde(duree=0.0)
    _bouger(g, 0.0, 10.0)
    assert not g.pause_duree


@pytest.mark.parametrize("canal", ["anim", "web"])
def test_duree_bornee_deux_canaux_relayes(canal):
    # Changer de canal ne remet pas le compteur à zéro.
    g = garde(duree=4.0)
    _bouger(g, 0.0, 2.0)
    for i in range(round(2.05 * 20), round(4.5 * 20) + 1):
        t = i / 20
        g.noter_entree(canal, t, nulle=False)
        g.noter_sortie(canal, t, nulle=g.pause_duree)
    assert g.pause_duree


# --- T67 (T60 suite, 06/12) : survivants de la mutation de garde.py -----------------------------
# Pas de 0,25 / 0,5 s : valeurs EXACTES en binaire, pour tomber PILE sur chaque borne (les tests
# ci-dessus l'évitent exprès) ; `math.nextafter` donne le premier instant au-delà.

def garde_exacte(exige=False, duree=0.0, pause=0.5):
    return Garde(ParametresGarde(capteur_perime_s=0.25, sante_s=1.0, superviseur_exige=exige,
                                 superviseur_perime_s=0.5, duree_max_mouvement_s=duree, pause_s=pause,
                                 duree_max_pivot_s=12.0))


def nourrir_exact(g, de, a):
    """Balayages valides tous les 0,25 s de `de` à `a` inclus."""
    for i in range(round(de * 4), round(a * 4) + 1):
        g.balayage_valide(i / 4)


def _pas(g, t, canal="follow", nulle=False):
    """Une consigne sur `canal` et sa sortie (nulle pendant la pause, comme le filtre)."""
    g.noter_entree(canal, t, nulle=nulle)
    g.noter_sortie(canal, t, nulle=nulle or g.pause_duree)


def test_etat_initial_grave():
    g = garde_exacte()
    assert g.etat == "DEMARRAGE"
    assert g.cause == "capteur_absent"           # avant tout tic, la cause est déjà publiable
    assert g.pause_duree is False


def test_parametres_figes():
    p = ParametresGarde(0.25, 1.0, False, 0.5, 0.0, 0.5, 12.0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        p.capteur_perime_s = 10.0


def test_capteur_perime_borne_exacte():
    g = garde_exacte()
    nourrir_exact(g, 0.0, 1.0)
    assert g.etat == ARME                        # sain depuis 0,0 : 1,0 s pile suffit
    assert g.tic(1.25) == ARME                   # 0,25 s pile : encore sain
    assert g.tic(math.nextafter(1.25, 2.0)) == VERROU
    assert g.cause == "capteur_perdu"


def test_superviseur_present_borne_exacte():
    g = garde_exacte(exige=True)
    g.battement(0.0)
    assert g.superviseur_etat(0.5) == "present"
    assert g.superviseur_etat(math.nextafter(0.5, 1.0)) == "absent"


def test_rearmement_vide_la_cause_flux_repete():
    # Verrou posé, levé, reposé, relevé : chaque réarmement rend ARME avec une cause VIDE.
    g = garde_exacte()
    nourrir_exact(g, 0.0, 1.0)
    for debut in (1.25, 2.25):
        assert g.noter_e_stop(True, debut) == VERROU
        assert g.cause == "e_stop"
        g.noter_e_stop(False, debut)
        nourrir_exact(g, debut, debut + 0.75)
        assert g.rearmer(debut + 0.75) == (True, "réarmé")
        assert (g.etat, g.cause) == (ARME, "")


def test_recul_d_horloge_juste_apres_une_perte_refus_immediat_seulement():
    """L'horloge des délais recule juste après une perte du capteur ; le réarmement immédiat est
    refusé (le balayage « d'avant » ne vaut pas santé retrouvée). Le recul en général (âge
    négatif) est couvert depuis T82 : voir les tests T82 plus bas."""
    g = garde_exacte()
    nourrir_exact(g, 0.0, 1.0)
    assert g.tic(1.5) == VERROU
    g.balayage_valide(1.125)                     # recul : 0,125 s après le dernier balayage
    ok, raison = g.rearmer(1.125)
    assert not ok and raison == "capteur sain depuis moins de 1.0 s"
    assert g.etat == VERROU


def test_duree_bornee_bornes_exactes():
    # Consignes toutes les 0,5 s : la sortie précédente a PILE le délai du mux (0,5 s), le canal
    # compte encore en mouvement ; la durée pile (2,0 s) ne met pas en pause, au-delà oui.
    g = garde_exacte(duree=2.0)
    for i in range(5):                           # 0,0 → 2,0
        _pas(g, i * 0.5)
    assert g.pause_duree is False
    _pas(g, 2.5)
    assert g.pause_duree is True


def test_duree_bornee_sous_une_seconde():
    g = garde_exacte(duree=0.5)
    for i in range(3):                           # 0,0 → 0,5
        _pas(g, i * 0.25)
    assert g.pause_duree is False
    _pas(g, 0.75)
    assert g.pause_duree is True


def test_duree_desactivee_drapeau_faux():
    g = garde_exacte(duree=0.0)
    for i in range(41):                          # 10 s de mouvement
        _pas(g, i * 0.25)
    assert g.pause_duree is False


def test_compte_depuis_la_premiere_sortie_non_nulle():
    # Sans entrée notée avant (appel direct du module), la première sortie non nulle ouvre le compte.
    g = garde_exacte(duree=0.5)
    for i in range(3):
        g.noter_sortie("follow", i * 0.25, nulle=False)
    assert g.pause_duree is False
    g.noter_sortie("follow", 0.75, nulle=False)
    assert g.pause_duree is True


def _jusqu_a_la_pause(g):
    """Consignes 0,0 → 2,0 puis 2,5 (duree 2,0) : pause posée à 2,5, sortie nulle à 2,5."""
    for i in range(6):
        _pas(g, i * 0.5)
    assert g.pause_duree is True


def test_pause_levee_borne_exacte():
    g = garde_exacte(duree=2.0, pause=0.5)
    _jusqu_a_la_pause(g)
    _pas(g, 3.0, nulle=True)                     # calme depuis 3,0 (muette ET nulle à 3,0)
    g.tic(3.25)
    assert g.pause_duree is True
    g.tic(3.5)                                   # 0,5 s pile
    assert g.pause_duree is False


def test_pause_nulle_levee_quand_la_source_devient_muette_puis_reprise_recomptee():
    # pause_s = 0 est accepté par les réglages. Pause posée par un TIC (la dernière sortie est
    # restée non nulle), source muette à 2,5 pile → pause levée à cet instant ; la source reprend
    # à 2,5 : le compte repart de 2,5, nouvelle pause seulement après 2,0 s de plus.
    g = garde_exacte(duree=2.0, pause=0.0)
    for i in range(5):                           # 0,0 → 2,0
        _pas(g, i * 0.5)
    g.tic(2.25)
    assert g.pause_duree is True
    g.tic(2.5)
    assert g.pause_duree is False
    for i in range(5, 10):                       # 2,5 → 4,5
        _pas(g, i * 0.5)
    assert g.pause_duree is False
    _pas(g, 5.0)
    assert g.pause_duree is True


def test_pause_levee_malgre_un_canal_qui_n_envoie_que_des_zeros():
    g = garde_exacte(duree=2.0, pause=0.5)
    _jusqu_a_la_pause(g)
    _pas(g, 3.0, nulle=True)
    _pas(g, 3.0, canal="web", nulle=True)        # web n'a jamais rien demandé d'autre que zéro
    g.tic(3.5)
    assert g.pause_duree is False


def test_pause_levee_malgre_un_canal_sans_entree():
    # Une sortie notée sur un canal qui n'a reçu aucune entrée ne retient pas la pause.
    g = garde_exacte(duree=2.0, pause=0.5)
    _jusqu_a_la_pause(g)
    g.noter_sortie("anim", 2.75, nulle=True)
    _pas(g, 3.0, nulle=True)
    g.tic(3.5)
    assert g.pause_duree is False


# --- T67, compléments de la relecture (06/12) : flux répétés -------------------------------------

def test_capteur_perdu_rearme_puis_reperdu():
    g = garde_exacte()
    nourrir_exact(g, 0.0, 1.0)
    for perte, reprise in ((1.0, 2.0), (3.0, 4.0)):
        assert g.tic(perte + 0.25) == ARME                     # 0,25 s pile : encore sain
        assert g.tic(perte + 0.5) == VERROU
        assert g.cause == "capteur_perdu"
        nourrir_exact(g, reprise, reprise + 1.0)
        assert g.etat == VERROU                                # le capteur revenu ne réarme pas
        assert g.rearmer(reprise + 1.0) == (True, "réarmé")
        assert (g.etat, g.cause) == (ARME, "")


def test_superviseur_perdu_revenu_reperdu():
    g = garde_exacte(exige=True)
    for i in range(0, 5):                                      # 0,0 → 1,0 : battement + balayage
        g.battement(i / 4)
        g.balayage_valide(i / 4)
    assert g.etat == ARME
    for dernier in (1.0, 3.0):
        g.balayage_valide(dernier + 0.25)
        g.balayage_valide(dernier + 0.5)                       # 0,5 s pile : encore présent
        assert (g.etat, g.superviseur_etat(dernier + 0.5)) == (ARME, "present")
        g.balayage_valide(dernier + 0.75)
        assert (g.etat, g.cause) == (VERROU, "superviseur_perdu")
        assert g.superviseur_etat(dernier + 0.75) == "absent"
        for i in range(round((dernier + 1.0) * 4), round((dernier + 2.0) * 4) + 1):
            g.battement(i / 4)
            g.balayage_valide(i / 4)
        assert g.superviseur_etat(dernier + 2.0) == "present"
        assert g.etat == VERROU                                # revenu ne réarme pas seul
        assert g.rearmer(dernier + 2.0) == (True, "réarmé")


def test_e_stop_verrouille_encore_apres_deux_rearmements():
    g = garde_exacte()
    nourrir_exact(g, 0.0, 1.0)
    for debut in (1.25, 2.25, 3.25):                           # le troisième suit deux réarmements
        assert g.noter_e_stop(True, debut) == VERROU
        assert g.cause == "e_stop"
        assert g.rearmer(debut) == (False, "cause présente : e_stop")
        g.noter_e_stop(False, debut)
        nourrir_exact(g, debut, debut + 0.75)
        assert g.rearmer(debut + 0.75) == (True, "réarmé")


def test_sante_d_une_seconde_exigee_au_second_rearmement():
    g = garde_exacte()
    nourrir_exact(g, 0.0, 1.0)
    for perte in (1.0, 4.0):
        g.tic(perte + 0.5)
        assert g.etat == VERROU
        nourrir_exact(g, perte + 1.0, perte + 1.75)            # sain depuis perte + 1,0
        assert g.rearmer(perte + 1.75) == (False, "capteur sain depuis moins de 1.0 s")
        nourrir_exact(g, perte + 2.0, perte + 2.0)             # 1,0 s pile
        assert g.rearmer(perte + 2.0) == (True, "réarmé")


# --- T82 (06/12) : un âge NÉGATIF (horloge des délais qui recule) vaut perte, pas fraîcheur -----

def test_t82_balayage_date_dans_le_futur_capteur_perdu():
    g = garde_exacte()
    nourrir_exact(g, 9.0, 10.0)
    assert g.etat == ARME
    assert g.tic(0.5) == VERROU                  # dernier balayage à 10,0 > 0,5 : perdu
    assert g.cause == "capteur_perdu"


def test_t82_battement_date_dans_le_futur_superviseur_absent():
    g = garde_exacte(exige=True)
    g.battement(10.0)
    assert g.superviseur_etat(0.5) == "absent"
    assert g.superviseur_etat(10.0) == "present"


def test_t82_superviseur_date_dans_le_futur_verrouille():
    # Le capteur vit à l'horloge revenue (balayages dès 0,5), le superviseur s'est tu à 10,0.
    # Depuis T85, le balayage de 0,5 constate D'ABORD la perte du relevé de 10,0 (âge négatif) :
    # la cause du verrou est capteur_perdu ; le superviseur, lui, reste perdu une fois le capteur
    # de nouveau sain depuis 1 s, et le réarmement est refusé à cause de lui.
    g = garde_exacte(exige=True)
    for i in range(36, 41):                      # 9,0 → 10,0 : battement + balayage
        g.battement(i / 4)
        g.balayage_valide(i / 4)
    assert g.etat == ARME
    assert g.balayage_valide(0.5) == VERROU
    assert g.cause == "capteur_perdu"
    nourrir_exact(g, 0.75, 1.5)
    assert g.superviseur_etat(1.5) == "absent"
    assert g.rearmer(1.5) == (False, "cause présente : superviseur_perdu")


def test_t82_rearmement_refuse_capteur_date_dans_le_futur():
    # Verrou (e_stop) relâché ; puis l'horloge recule sous le dernier balayage (10,0), plus aucun
    # balayage : le réarmement est refusé, capteur perdu.
    g = garde_exacte()
    nourrir_exact(g, 9.0, 10.0)
    g.noter_e_stop(True, 10.0)
    g.noter_e_stop(False, 10.0)
    assert g.rearmer(0.5) == (False, "cause présente : capteur_perdu")
    assert g.etat == VERROU


def test_t82_rearmement_refuse_superviseur_date_dans_le_futur():
    g = garde_exacte(exige=True)
    for i in range(36, 41):
        g.battement(i / 4)
        g.balayage_valide(i / 4)
    g.noter_e_stop(True, 10.0)
    g.noter_e_stop(False, 10.0)
    for i in range(0, 5):                        # horloge revenue : balayages 0,0 → 1,0, sans battement
        g.balayage_valide(i / 4)
    assert g.rearmer(1.0) == (False, "cause présente : superviseur_perdu")
    assert g.etat == VERROU


def test_t82_borne_age_negatif_capteur():
    # Un recul d'un rien (un flottant sous le dernier balayage) suffit : perdu (C1, relecture).
    g = garde_exacte()
    nourrir_exact(g, 0.0, 1.0)
    assert g.tic(1.0) == ARME                    # âge 0 : sain
    assert g.tic(math.nextafter(1.0, 0.0)) == VERROU
    assert g.cause == "capteur_perdu"


def test_t82_borne_age_negatif_superviseur():
    g = garde_exacte(exige=True)
    g.battement(1.0)
    assert g.superviseur_etat(1.0) == "present"
    assert g.superviseur_etat(math.nextafter(1.0, 0.0)) == "absent"


def test_t82_demarrage_apres_recul_s_arme_sur_balayages_frais():
    # B1 (relecture) en DEMARRAGE : dernier balayage à 10,0, l'horloge revient à 0, plus aucun
    # balayage valide jusqu'à 10,25 (en vrai : refusés, stamp non croissant), puis 1 s de
    # balayages frais. Le relevé perdu est oublié : la santé repart à 10,25, ARME à 11,25.
    g = garde_exacte()
    nourrir_exact(g, 9.25, 10.0)                 # sain depuis 0,75 s seulement
    assert (g.etat, g.cause) == (DEMARRAGE, "sante_en_cours")
    for i in range(0, 41):                       # tics 0,0 → 10,0
        g.tic(i / 4)
    nourrir_exact(g, 10.25, 11.0)
    assert (g.etat, g.cause) == (DEMARRAGE, "sante_en_cours")
    assert g.balayage_valide(11.25) == ARME


def test_t82_superviseur_date_dans_le_futur_n_arme_pas_le_demarrage():
    # A1 (relecture) en DEMARRAGE : battement daté 10,0, l'horloge revient à 0 et le superviseur
    # ne bat plus ; le lidar donne 1 s de santé de 9,0 à 10,0. Le battement perdu est oublié :
    # pas d'armement (avant, il paraissait frais à 10,0 et le corps s'armait seul).
    g = garde_exacte(exige=True)
    g.battement(10.0)
    for i in range(0, 36):                       # tics 0,0 → 8,75
        g.tic(i / 4)
    nourrir_exact(g, 9.0, 10.0)
    assert (g.etat, g.cause) == (DEMARRAGE, "superviseur_absent")
    assert g.superviseur_etat(10.0) == "absent"


# --- T85 (06/12) : la péremption du capteur se constate AVANT que le balayage du retour la rafraîchisse

def test_t85_trou_du_lidar_sans_tic_verrouille_au_retour():
    # ARME, dernier balayage à 1,0 ; aucun tic ni balayage pendant 0,5 s (> 0,25 s) : l'exécuteur
    # était figé. Le balayage du retour à 1,5 verrouille (avant T85 : ARME, trou invisible).
    g = garde_exacte()
    nourrir_exact(g, 0.0, 1.0)
    assert g.etat == ARME
    assert g.balayage_valide(1.5) == VERROU
    assert g.cause == "capteur_perdu"
    # Et la santé repart du retour : réarmement refusé avant 1 s saine, accepté à 2,5.
    nourrir_exact(g, 1.75, 2.25)
    assert g.rearmer(2.25) == (False, "capteur sain depuis moins de 1.0 s")
    nourrir_exact(g, 2.5, 2.5)
    assert g.rearmer(2.5) == (True, "réarmé")


def test_t85_trou_de_perime_s_pile_sans_tic_reste_arme():
    # Borne : 0,25 s pile depuis le dernier balayage, encore sain (≤), pas de verrou.
    g = garde_exacte()
    nourrir_exact(g, 0.0, 1.0)
    assert g.balayage_valide(1.25) == ARME
    assert g.balayage_valide(math.nextafter(1.5, 2.0)) == VERROU


def test_t85_garde_fou_trou_en_demarrage_relance_la_sante():
    # GARDE-FOU (vert avant et après T85 : l'ancien code relançait déjà la santé en DEMARRAGE) :
    # DEMARRAGE, 0,75 s sain ; trou de 0,5 s sans tic ; au retour la santé repart de 1,25, pas
    # d'armement avant 2,25. Il protège ce comportement contre une réécriture de T85.
    g = garde_exacte()
    nourrir_exact(g, 0.0, 0.75)
    assert (g.etat, g.cause) == (DEMARRAGE, "sante_en_cours")
    g.balayage_valide(1.25)
    assert (g.etat, g.cause) == (DEMARRAGE, "sante_en_cours")
    nourrir_exact(g, 1.5, 2.0)
    assert (g.etat, g.cause) == (DEMARRAGE, "sante_en_cours")
    assert g.balayage_valide(2.25) == ARME


def test_t85_garde_fou_premier_balayage_sans_releve_anterieur():
    # GARDE-FOU (vert avant et après T85) : aucun relevé antérieur, rien à constater ; la santé
    # part du premier balayage (à 5,0, après des tics sans capteur), ARME 1 s plus tard pile.
    g = garde_exacte()
    assert g.tic(4.0) == DEMARRAGE and g.cause == "capteur_absent"
    assert g.balayage_valide(5.0) == DEMARRAGE
    assert g.cause == "sante_en_cours"
    nourrir_exact(g, 5.25, 5.75)
    assert g.etat == DEMARRAGE
    assert g.balayage_valide(6.0) == ARME

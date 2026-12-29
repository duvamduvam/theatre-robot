"""Le gant (L4d-1c c-4, spec L4 décisions 36 et 57) : sa trame, son pilote série sur un port FACTICE
(faux_materiel.Port), horloge injectée, et ce que le nœud en fait. Valeurs gravées : chaque CRC est écrit
en littéral (calculé par une implémentation indépendante, vérifiée sur le vecteur canonique F4 de
test_trames.py), jamais recalculé par `crc8`.

Mutations jouées (chacune rougit au moins un test) :
  - niveau au lieu de front (masque rendu tel quel)       -> test_004_repete_ne_rend_rien
  - première trame comptée (état initial 0 au lieu de rien) -> test_004_en_premiere_trame_ne_rend_rien
  - `stop` après les autres                               -> test_005_rend_stop_puis_suivant
  - CRC non vérifié                                       -> test_crc_faux_rien
  - état non remis à zéro à la réouverture                -> test_touche_tenue_au_rebranchement_n_envoie_rien
  - touche hors table rendue                              -> test_touche_hors_table_ignoree
  - santé toujours ok                                     -> test_sante_comme_le_manche
  - STOP du gant sans désarmement (`_a_stop` sans `_zeros`) -> test_stop_du_gant_manche_arme_desarme
  - gant muet qui désarme                                 -> test_gant_muet_ne_desarme_pas_et_n_empeche_pas_d_armer
  - gant absent qui empêche d'armer                      -> test_gant_muet_ne_desarme_pas_et_n_empeche_pas_d_armer
  - STOP + SUIVANT au même tic, les deux agissent (d78)  -> test_d78_stop_et_suivant_dans_la_meme_trame_seul_le_stop_part
  - trame refusée qui date la santé                     -> test_sante_comme_le_manche
"""
import sys

import pytest

import faux_materiel
from telecommande_core.pilotes import serie, trames

CHEMIN = "/faux/gant"
TOUCHES = {"suivant": 0, "stop": 2, "stop_impro": 5, "c_est_moi": 9, "regard_libre": 11}
G0_000 = b"G;0;000;3a\n"
G1_004 = b"G;1;004;44\n"
G2_004 = b"G;2;004;e2\n"
G3_005 = b"G;3;005;87\n"
G4_000 = b"G;4;000;b5\n"
G5_008 = b"G;5;008;ef\n"
G1_001 = b"G;1;001;5f\n"
G2_000 = b"G;2;000;fe\n"


class Horloge:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def _ouvrir(p):
    if p.lecteur._fil is not None:
        p.lecteur._fil.join(2)


def _gant(monkeypatch, touches=TOUCHES):
    """Le pilote prêt, port ouvert et adopté (premier `lire`, rien d'émis)."""
    port = faux_materiel.Port()
    monkeypatch.setitem(sys.modules, "serial", faux_materiel.serial({CHEMIN: port}))
    h = Horloge()
    p = serie.Gant(h)
    p.preparer({"gant": {"port": CHEMIN, "touches": touches}})
    _ouvrir(p)
    assert p.lire() == []
    return p, port, h


# ---------------------------------------------------------------- la trame
def test_une_seule_source_pour_le_nombre_de_touches():
    """Le clavier 3 × 4 : douze touches, masque sur 12 bits ; les réglages bornent avec la même constante."""
    from telecommande_core import reglages
    assert trames.TOUCHES_GANT == 12 and trames.MASQUE_GANT == 0xFFF
    assert reglages.TOUCHES_GANT is trames.TOUCHES_GANT


def test_trames_du_gant_gravees():
    assert trames.encode_gant(0, 0) == "G;0;000;3a\n"
    assert trames.encode_gant(1, 0x004) == "G;1;004;44\n"
    assert trames.encode_gant(6, 0x1FFF) == "G;6;fff;ff\n"         # au-delà des douze touches : ignoré
    assert trames.encode_gant(256 + 7, 0x800) == "G;7;800;42\n"     # seq boucle sur un octet
    assert trames.decode_gant("G;1;004;44") == 0x004
    assert trames.decode_gant(b"G;6;fff;ff\r\n") == 0xFFF
    assert trames.decode_gant("G;255;004;69") == 0x004


@pytest.mark.parametrize("refusee", [
    "G;1;004;45",                    # CRC faux
    "G;1;04;87",                     # masque sur deux chiffres (CRC juste)
    "G;1;0004;03",                   # masque sur quatre chiffres (CRC juste)
    "G;1;00g;fa",                    # masque pas hexadécimal (CRC juste)
    "G;256;004;cf",                  # seq hors de l'octet (CRC juste)
    "G;1;004",                       # coupée
    "R;7;-169;-146;00;86",           # une trame du boîtier n'est pas une trame du gant
    "", None, 4,
])
def test_trame_du_gant_refusee(refusee):
    assert trames.decode_gant(refusee) is None


def test_une_trame_du_gant_n_est_pas_une_trame_du_boitier():
    assert trames.decode_frame("G;1;004;44") is None


# ---------------------------------------------------------------- le pilote (décision 57)
def test_000_puis_004_rend_stop(monkeypatch):
    p, port, _ = _gant(monkeypatch)
    port.emettre(G0_000)
    assert p.lire() == []
    port.emettre(G1_004)
    assert p.lire() == ["stop"]
    assert p.sante() == "ok"


def test_004_repete_ne_rend_rien(monkeypatch):
    p, port, _ = _gant(monkeypatch)
    port.emettre(G0_000 + G1_004)
    assert p.lire() == ["stop"]
    port.emettre(G2_004)
    assert p.lire() == []


def test_004_en_premiere_trame_ne_rend_rien(monkeypatch):
    """Une touche tenue au branchement n'envoie rien : la première trame pose l'état."""
    p, port, _ = _gant(monkeypatch)
    port.emettre(G1_004)
    assert p.lire() == []
    port.emettre(G2_004)
    assert p.lire() == []


def test_005_rend_stop_puis_suivant(monkeypatch):
    p, port, _ = _gant(monkeypatch)
    port.emettre(G0_000 + G3_005)
    assert p.lire() == ["stop", "suivant"]


def test_stop_en_tete_de_ce_qui_arrive_au_meme_tic(monkeypatch):
    """SUIVANT enfoncé une trame AVANT le STOP, lus au même tic : le STOP passe quand même en premier."""
    p, port, _ = _gant(monkeypatch)
    port.emettre(G0_000 + G1_001 + b"G;2;005;e5\n")
    assert p.lire() == ["stop", "suivant"]


def test_relachee_puis_renfoncee_rend_une_seconde_fois(monkeypatch):
    p, port, _ = _gant(monkeypatch)
    port.emettre(G0_000 + G1_004)
    assert p.lire() == ["stop"]
    port.emettre(G4_000 + b"G;5;004;cb\n")
    assert p.lire() == ["stop"]


def test_crc_faux_rien(monkeypatch):
    p, port, _ = _gant(monkeypatch)
    port.emettre(G0_000)
    p.lire()
    port.emettre(b"G;1;004;45\n")
    assert p.lire() == []


def test_trame_refusee_ne_change_pas_l_etat(monkeypatch):
    """Une trame corrompue au milieu d'un appui tenu ne fait ni relâcher ni renfoncer la touche."""
    p, port, _ = _gant(monkeypatch)
    port.emettre(G0_000 + G1_004)
    assert p.lire() == ["stop"]
    port.emettre(b"G;2;000;ff\n" + b"G;3;004;80\n")          # 000 au CRC faux, puis 004 de nouveau
    assert p.lire() == []


def test_touche_hors_table_ignoree(monkeypatch):
    """Touche 3 (0x008) : dans aucune des cinq actions."""
    p, port, _ = _gant(monkeypatch)
    port.emettre(G0_000 + G5_008)
    assert p.lire() == []
    assert p.lire_fronts() == []                               # le front a bien été vu, puis écarté
    port.emettre(b"G;6;000;71\n" + b"G;7;008;2b\n")
    assert p.lire_fronts() == [3]


def test_touche_tenue_au_rebranchement_n_envoie_rien(monkeypatch):
    """Débranché touche relâchée, rebranché touche tenue : la première trame après la réouverture ne
    fait aucun front."""
    p, port, h = _gant(monkeypatch)
    port.emettre(G0_000)
    assert p.lire() == []
    port.branche = False
    assert p.lire() == [] and p.sante() == "absent"
    port.branche, h.t = True, h.t + 1.0
    assert p.lire() == []                                       # l'essai de réouverture part
    _ouvrir(p)
    port.emettre(G1_004)
    assert p.lire() == [] and p.sante() == "ok" and port.ouvertures == 2
    port.emettre(G4_000 + b"G;5;004;cb\n")
    assert p.lire() == ["stop"]


def test_sante_comme_le_manche(monkeypatch):
    """Port ouvert, aucune trame valide depuis plus d'une seconde : `erreur` ; une trame refusée ne date
    rien ; la suivante, bonne, remet `ok`."""
    p, port, h = _gant(monkeypatch)
    port.emettre(G0_000)
    p.lire()
    h.t += 1.0
    port.emettre(b"G;1;004;45\n")
    p.lire()
    assert p.sante() == "ok"
    h.t += 0.001
    assert p.sante() == "erreur"
    port.emettre(G1_004)
    assert p.lire() == ["stop"] and p.sante() == "ok"


def test_sans_port_absent_sans_essai():
    p = serie.Gant(Horloge())
    p.preparer({"gant": {"port": "", "touches": None}})
    assert p.lire() == [] and p.sante() == "absent" and p.lecteur._fil is None


def test_rien_n_est_ecrit_lecture_a_timeout_nul(monkeypatch):
    p, port, _ = _gant(monkeypatch)
    port.emettre(G0_000 + G1_004)
    p.lire()
    assert port.reglages == {"baudrate": 115200, "timeout": 0, "exclusive": True}
    assert port.ecrit == []


# ---------------------------------------------------------------- le nœud (décision 57, côté sécurité)
def _noeud(monkeypatch, gant_port=True):
    """Télécommande armée à 1 000 ms (manche sim au centre), gant RÉEL sur port factice."""
    from test_roues import arme

    from telecommande_core.pilotes.base import Pilotes
    tc, sorties, pilotes = arme()
    port = faux_materiel.Port()
    monkeypatch.setitem(sys.modules, "serial", faux_materiel.serial({CHEMIN: port}))
    h = Horloge()
    gant = serie.Gant(h)
    gant.preparer({"gant": {"port": CHEMIN if gant_port else "", "touches": TOUCHES}})
    _ouvrir(gant)
    tc.pilotes = Pilotes(pilotes.ecran, pilotes.toucher, gant, pilotes.manche, pilotes.hote)
    return tc, sorties, pilotes, port, h


def test_stop_du_gant_manche_arme_desarme(monkeypatch):
    """E4 : STOP du gant, manche armé et poussé -> cinq Twist nuls, `animation` false, `jeu/console` stop
    (le STOP de la page scène, décision 12), désarmé ; plus rien sur `cmd_vel_remote` ensuite."""
    from test_roues import STOP_CONSOLE, ZERO, roues, tic
    tc, sorties, pilotes, port, h = _noeud(monkeypatch)
    port.emettre(G0_000)
    tic(tc, pilotes, 1050, (0.0, 1.0))
    assert tc._arme and sorties[-1][0] == "cmd_vel_remote" and sorties[-1][1] != (0.0, 0.0)
    sorties.clear()
    port.emettre(G1_004)
    tic(tc, pilotes, 1100, (0.0, 1.0))
    assert sorties[:7] == [ZERO] * 5 + [("animation", False, 0), STOP_CONSOLE]
    assert tc._arme is False and tc.vue(1100)["flash"] == "STOP envoyé"
    sorties.clear()
    for t in range(1150, 2000, 50):
        tic(tc, pilotes, t, (0.0, 1.0))
    assert roues(sorties) == []


def test_d78_stop_et_suivant_dans_la_meme_trame_seul_le_stop_part(monkeypatch):
    """Décision 78 : trame `005` (SUIVANT touche 0 et STOP touche 2 enfoncés ensemble), manche armé ->
    cinq Twist nuls, `animation` false, `jeu/console` stop, `audio` stop, désarmé ; aucune animation de
    réplique ; le bandeau garde « STOP envoyé »."""
    from test_roues import STOP_CONSOLE, ZERO, tic
    tc, sorties, pilotes, port, h = _noeud(monkeypatch)
    port.emettre(G0_000)
    tic(tc, pilotes, 1050, (0.0, 1.0))
    sorties.clear()
    port.emettre(G3_005)
    tic(tc, pilotes, 1100, (0.0, 1.0))
    assert sorties == [ZERO] * 5 + [("animation", False, 0), STOP_CONSOLE, ("audio", "stop", 0)]
    assert tc._arme is False and tc.vue(1100)["flash"] == "STOP envoyé"


def test_gant_muet_ne_desarme_pas_et_n_empeche_pas_d_armer(monkeypatch):
    """Décision 57 : on ne conduit pas au gant. Gant arraché, armé : rien ne désarme, le Twist continue ;
    gant jamais branché (port vide) : armer est accepté. La santé le dit (témoin `gant`)."""
    from test_roues import faire, tic

    from telecommande_core.pilotes.base import Pilotes
    tc, sorties, pilotes, port, h = _noeud(monkeypatch)
    port.emettre(G0_000)
    tic(tc, pilotes, 1050, (0.0, 1.0))
    port.branche = False
    for t in range(1100, 3000, 50):
        h.t = 100.0 + t / 1000
        tic(tc, pilotes, t, (0.0, 1.0))
    assert tc._arme is True and sorties[-1][0] == "cmd_vel_remote" and sorties[-1][1] != (0.0, 0.0)
    gant = [o for o in tc.etat(3000)[0] if o["nom"] == "gant"]
    assert gant == [{"nom": "gant", "type": "temoin", "valeur": False, "sante": "absent"}]

    absent = serie.Gant(Horloge())
    absent.preparer({"gant": {"port": "", "touches": None}})
    tc2, _, pilotes2 = faire()
    tc2.pilotes = Pilotes(pilotes2.ecran, pilotes2.toucher, absent, pilotes2.manche, pilotes2.hote)
    tic(tc2, pilotes2, 1000)
    assert absent.sante() == "absent" and tc2.action("armer", "ecran", None, 1000) == ""

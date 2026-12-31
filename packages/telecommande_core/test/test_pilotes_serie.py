"""Pilote série du manche à faders (L4d-1c c-2, spec L4 décisions 45, 54 à 56) : valeurs gravées, port
série FACTICE (faux_materiel.Port), horloge injectée. Le chemin roues commence ici.

Mutations jouées (chacune rougit au moins un test) :
  - CRC non vérifié (trame lue sans decode_frame)        -> test_trame_corrompue_ne_compte_pas
  - centre ignoré                                        -> test_centre_et_zone_morte_graves
  - gauche et droite échangés                            -> test_gauche_et_droite_dans_l_ordre
  - position rendue sur trame refusée                    -> test_trame_corrompue_ne_compte_pas
  - lire bloquant (timeout None)                         -> test_lecture_a_timeout_nul_rien_d_ecrit
  - exception de lecture non attrapée                    -> test_port_qui_leve_absent_puis_reouvert_une_fois_par_seconde
  - dernière position répétée quand le port se tait      -> test_port_muet_ne_rend_rien
  - une seule ligne rendue par appel (le retard)         -> test_lire_vide_tout_le_port_a_chaque_tic
  - ouverture dans le fil du tic                         -> test_ouverture_qui_bloque_ne_fige_pas_le_tic
  - santé toujours ok                                    -> test_aucune_trame_valide_pendant_1001_ms_erreur
"""
import sys
import time

import pytest

import faux_materiel
from telecommande_core.pilotes import serie

CHEMIN = "/faux/manche"
# Trames gravées en littéral (CRC-8 0x07 ; l'algorithme a son vecteur canonique dans test_trames.py).
T7 = b"R;7;-169;-146;00;86\n"
T1 = b"R;1;0;0;00;f3\n"
T2 = b"R;2;1000;-1000;00;4e\n"
T4 = b"R;4;0;0;00;ac\n"
T5 = b"R;5;0;0;00;bf\n"
T6 = b"R;6;0;0;00;8a\n"


class Horloge:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def _manche(monkeypatch, centre=(-169, -146), zone=150, ports=None):
    port = faux_materiel.Port()
    monkeypatch.setitem(sys.modules, "serial", faux_materiel.serial(ports or {CHEMIN: port}))
    h = Horloge()
    p = serie.MancheFaders(h)
    p.preparer({"manche": {"port": CHEMIN, "centre": centre, "zone_morte": zone}})
    _attendre_ouverture(p)
    return p, port, h


def _attendre_ouverture(p):
    if p.lecteur._fil is not None:
        p.lecteur._fil.join(2)


def test_trames_gravees():
    from telecommande_core.pilotes.trames import decode_frame
    t = decode_frame("R;7;-169;-146;00;86")
    assert (t.seq, t.x, t.y, t.flags) == (7, -169, -146, 0)
    for refusee in ("R;7;-169;-146;00;87", "R;7;-1690;-146;00;86", "R;7;-169;-146"):
        assert decode_frame(refusee) is None


@pytest.mark.parametrize("brut, attendu", [(-169, 0.0), (-19, 0.0), (-319, 0.0), (-18, 0.001), (-320, -0.001),
                                            (0, 0.027), (-585, -0.39), (662, 1.0), (1000, 1.0), (-1000, -1.0)])
def test_centre_et_zone_morte_graves(brut, attendu):
    """Décision 56 : centre -169, zone morte 150 EN BRUT (relecture adverse de c-2 : la même unité que
    le calibrage) ; la demi-course est le côté court (831), (|écart| - 150) / 681 en millièmes."""
    p = serie.MancheFaders()
    p.zone_morte = 150
    assert p.convertir(brut, -169) == attendu


def test_une_trame_rend_une_position(monkeypatch):
    p, port, _ = _manche(monkeypatch)
    port.emettre(T7)
    assert p.lire() == [(0.0, 0.0)]                # au centre mesuré de chaque fader
    assert p.sante() == "ok"


def test_gauche_et_droite_dans_l_ordre(monkeypatch):
    p, port, _ = _manche(monkeypatch, centre=(0, 0), zone=100)
    port.emettre(T2)
    assert p.lire() == [(1.0, -1.0)]


def test_deux_trames_d_un_meme_paquet_dans_l_ordre(monkeypatch):
    p, port, _ = _manche(monkeypatch)
    port.emettre(T7 + T2)
    assert p.lire() == [(0.0, 0.0), (1.0, -1.0)]


def test_trame_coupee_entre_deux_lectures_recollee(monkeypatch):
    p, port, _ = _manche(monkeypatch)
    port.emettre(T2[:9])
    assert p.lire() == []
    port.emettre(T2[9:])
    assert p.lire() == [(1.0, -1.0)]


def test_300_octets_sans_fin_de_ligne_jetes_puis_trame_suivante_lue(monkeypatch):
    p, port, _ = _manche(monkeypatch)
    port.emettre(b"x" * 300)
    assert p.lire() == []
    port.emettre(b"\n" + T2)
    assert p.lire() == [(1.0, -1.0)]
    assert len(p.lecteur._tampon) == 0


def test_trame_corrompue_ne_compte_pas(monkeypatch):
    """CRC faux, champ hors borne, ligne tronquée : rien, et la suivante, bonne, compte."""
    p, port, _ = _manche(monkeypatch)
    port.emettre(b"R;7;-169;-146;00;87\n" + b"R;7;-1690;-146;00;86\n" + b"R;7;-169;-146\n" + b"R;2;1000;-1000;00;4f\n")
    assert p.lire() == []
    port.emettre(T2)
    assert p.lire() == [(1.0, -1.0)]


def test_port_muet_ne_rend_rien(monkeypatch):
    """Le pire défaut (§13.10) : répéter une vieille position masquerait « manche muet »."""
    p, port, _ = _manche(monkeypatch)
    port.emettre(T2)
    assert p.lire() == [(1.0, -1.0)]
    assert p.lire() == [] and p.lire() == []


def test_lire_vide_tout_le_port_a_chaque_tic(monkeypatch):
    """Revue 5 §5 point 1 : trois tics de trames en attente (50 Hz pour 20 tics par seconde : deux ou
    trois par tic) ; chaque appel rend TOUT, la plus fraîche en dernier, et ne laisse rien derrière."""
    p, port, _ = _manche(monkeypatch, centre=(0, 0), zone=100)
    port.emettre(T1 + T4 + T5 + T6 + T2)
    assert p.lire() == [(0.0, 0.0)] * 4 + [(1.0, -1.0)]
    assert p.lire() == []
    for _ in range(3):
        port.emettre(T4 + T5 + T2)
    assert p.lire()[-1] == (1.0, -1.0) and port.recu == bytearray()
    # Après un tic gelé une seconde et plus (50 trames/s) : plus que ce qu'une lecture de 4 Kio rend.
    port.emettre((T4 + T5 + T6) * 120 + T2)
    lues = p.lire()
    assert len(lues) == 361 and lues[-1] == (1.0, -1.0) and port.recu == bytearray()


def test_lecture_a_timeout_nul_rien_d_ecrit(monkeypatch):
    """Décision 45 : lecture non bloquante, aucun octet écrit ; jamais 1 200 bauds (chargeur du RP2040)."""
    p, port, _ = _manche(monkeypatch)
    port.emettre(T7)
    p.lire()
    assert port.reglages == {"baudrate": 115200, "timeout": 0, "exclusive": True}
    assert port.ecrit == []


def test_ouverture_qui_bloque_ne_fige_pas_le_tic(monkeypatch):
    """Revue 5 §5 point 2 : un port USB malade retient `open` ; le tic ne l'attend pas."""
    port = faux_materiel.Port()
    port.bloque.clear()
    monkeypatch.setitem(sys.modules, "serial", faux_materiel.serial({CHEMIN: port}))
    p = serie.MancheFaders(Horloge())
    debut = time.monotonic()
    p.preparer({"manche": {"port": CHEMIN, "centre": (0, 0), "zone_morte": 100}})
    assert p.lire() == [] and p.sante() == "absent"
    assert time.monotonic() - debut < 0.5
    port.bloque.set()
    _attendre_ouverture(p)
    port.emettre(T2)
    assert p.lire() == [(1.0, -1.0)] and p.sante() == "ok"


def test_port_qui_leve_absent_puis_reouvert_une_fois_par_seconde(monkeypatch):
    p, port, h = _manche(monkeypatch)
    port.emettre(T7)
    assert p.lire() == [(0.0, 0.0)]
    port.branche = False
    assert p.lire() == [] and p.sante() == "absent"
    port.branche = True
    h.t += 0.999
    assert p.lire() == [] and p.lecteur._fil is None          # pas avant une seconde
    h.t += 0.001
    assert p.lire() == []                                       # l'essai part, dans son fil
    _attendre_ouverture(p)
    port.emettre(T2)
    assert p.lire() == [(1.0, -1.0)] and p.sante() == "ok" and port.ouvertures == 2


def test_aucune_trame_valide_pendant_1001_ms_erreur(monkeypatch):
    p, port, h = _manche(monkeypatch)
    port.emettre(T7)
    p.lire()
    h.t += 1.0
    port.emettre(b"R;7;-169;-146;00;87\n")                     # une trame refusée ne date rien
    p.lire()
    assert p.sante() == "ok"
    h.t += 0.001
    assert p.sante() == "erreur"
    port.emettre(T7)                                            # répétée (même numéro) : position figée, pas une lecture
    assert p.lire() == [] and p.sante() == "erreur"
    port.emettre(T2)
    assert p.lire() == [(1.0, -1.0)] and p.sante() == "ok"


def test_port_ouvert_sans_jamais_de_trame_erreur_apres_1_s(monkeypatch):
    p, port, h = _manche(monkeypatch)
    assert p.lire() == [] and p.sante() == "ok"
    h.t += 1.001
    assert p.sante() == "erreur"


def test_sans_chemin_absent_sans_essai():
    p = serie.MancheFaders(Horloge())
    p.preparer({"manche": {"port": "", "centre": None, "zone_morte": None}})
    assert p.lire() == [] and p.sante() == "absent" and p.lecteur._fil is None


def test_port_introuvable_absent(monkeypatch):
    monkeypatch.setitem(sys.modules, "serial", faux_materiel.serial({}))
    p = serie.MancheFaders(Horloge())
    p.preparer({"manche": {"port": CHEMIN, "centre": (0, 0), "zone_morte": 100}})
    _attendre_ouverture(p)
    assert p.lire() == [] and p.sante() == "absent"


# --- Nœud (décision 56) : avec ce pilote, « manche muet » fait ce que test_roues.py grave ---------------
def test_debranche_arme_desarme_muet_puis_rebranche_sans_rearmer(monkeypatch):
    """Câble arraché, armé : cinq Twist nuls puis `jeu/console` stop à 200 ms près, plus rien ensuite ;
    rebranché : santé `ok` sans redémarrage, toujours désarmé (rien ne réarme seul)."""
    import json

    from telecommande_core import logique
    from telecommande_core.pilotes import sim
    from telecommande_core.pilotes.base import Pilotes
    manche, port, h = _manche(monkeypatch)
    config = {"ecran": {"png": ""}, "rendu_ms": 200,
              "manche": {"modele": "faders", "lineaire_max": 0.25}}
    pilotes = Pilotes(sim.EcranSim(), sim.ToucherSim(), sim.GantSim(), manche, sim.HoteSim())
    pilotes.preparer(config | {"manche": config["manche"] | {"port": CHEMIN, "centre": (-169, -146),
                                                              "zone_morte": 150}})
    _attendre_ouverture(manche)
    sorties = []
    tc = logique.Telecommande(pilotes, config, lambda t, v, d=0: sorties.append((t, v, d)), heure=lambda t: "20:31")
    tc.action("onglet", "ecran", "conduire", 0)

    def tic(t, trame):
        h.t = t / 1000
        tc.battement(t)
        if trame:
            port.emettre(trame)
        tc.tic(t)
    for t in (600, 800):                         # armer exige trois battements dans la seconde (décision 62)
        tc.battement(t)
    tic(1000, T7)
    assert tc.action("armer", "ecran", None, 1000) == ""
    tic(1050, b"R;8;1000;1000;00;1e\n")                 # les deux faders à fond
    assert sorties[-1][0] == "cmd_vel_remote" and sorties[-1][1][0] > 0
    port.branche = False
    sorties.clear()
    for t in (1100, 1150, 1250, 1251):           # dernière position à 1050 : muet à 200 ms PASSÉES (1251)
        tic(t, None)
        assert tc._arme is (t < 1251)
    roues = [s for s in sorties if s[0] == "cmd_vel_remote" or (s[0] == "jeu/console" and "cmd" in s[1])]
    assert [s[1] for s in roues][-6:] == [(0.0, 0.0)] * 5 + [{"cmd": "stop"}]
    assert tc._arme is False and manche.sante() == "absent"
    assert "muet" in json.dumps(tc.vue(1251)["flash"], ensure_ascii=False)
    sorties.clear()
    port.branche, port.recu = True, bytearray()
    tic(2300, None)                              # l'essai de réouverture part (une seconde passée)
    _attendre_ouverture(manche)
    tic(2350, T7)
    assert manche.sante() == "ok" and tc._arme is False
    assert [s for s in sorties if s[0] == "cmd_vel_remote"] == []

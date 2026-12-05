"""Geste G4 : les 5 règles de la décision 13 (spec L3 §5), valeurs GRAVÉES, bornes à leur limite
(tenue 499 / 500 ms, prolongation, `..`, absolu) ; suite d'actions attendue en littéral.

Pilotes : theatre_gabarit.essais.Enregistreur (journal des appels, rendus fixés)."""
import types

import pytest

from theatre_gabarit.essais import Enregistreur
from sono_core.logique import Sono

BEGAIEMENT = "bugs-joues/begaiement.wav"
MANIFESTE = {BEGAIEMENT: 2160, "didier20/superbe-jack.mp3": None}
REGLAGES = {"audio": {"audios_dir": "/a", "manifeste": "/m.json"},
            "relais": {"pcf8574_adresse": 32,
                       "cut_voice": {"canal": 0, "tenue_ms": 500, "actif": "haut"},
                       "rideau": {"canal": 3, "tenue_ms": 100, "actif": "bas"}}}
AUDIO_REPOS = {"nom": "audio", "type": "audio", "valeur": "", "debut_ms": None, "duree_ms": None, "sante": "ok"}
CUT_REPOS = {"nom": "cut_voice", "type": "relais", "valeur": False, "sante": "ok"}
RIDEAU_REPOS = {"nom": "rideau", "type": "relais", "valeur": False, "sante": "ok"}


MURALE0 = 5_000_000_000   # heure du PC (ms) à l'instant monotone 1000 des essais


class Heure:
    """L'heure murale simulée : `ms` se règle à la main (un recul = on la baisse)."""
    def __init__(self, ms=MURALE0):
        self.ms = ms

    def __call__(self):
        return self.ms


def _sono(disponible=True, en_cours=True, sante_audio="ok", sante_relais="ok"):
    pilote = types.SimpleNamespace(
        audio=Enregistreur(sante=sante_audio, disponible=disponible, en_cours=en_cours),
        relais=Enregistreur(sante=sante_relais))
    return Sono(pilote, REGLAGES, MANIFESTE, Heure()), pilote


def _sans_sante(journal):
    return [a for a in journal if a[0] != "sante"]


def test_etat_initial_au_repos():
    sono, _ = _sono()
    assert sono.etat(0) == ([AUDIO_REPOS, CUT_REPOS, RIDEAU_REPOS], None)


def test_repos_arrete_l_audio_et_tous_les_relais():
    sono, p = _sono()
    sono.repos()
    assert p.audio.journal == [("arreter", ())]
    assert p.relais.journal == [("ecrire", (0, False)), ("ecrire", (3, False))]


# --- règle 1 : une piste à la fois ---------------------------------------------------------
def test_jouer_arrete_puis_joue_et_rejouer_repart_du_debut():
    sono, p = _sono()
    sono.audio(BEGAIEMENT, 1000)
    assert sono.etat(1000)[0][0] == {"nom": "audio", "type": "audio", "valeur": BEGAIEMENT,
                                     "debut_ms": MURALE0, "duree_ms": 2160, "sante": "ok"}
    sono.murale_ms.ms += 800
    sono.audio(BEGAIEMENT, 1800)
    assert sono.etat(1800)[0][0]["debut_ms"] == MURALE0 + 800
    assert _sans_sante(p.audio.journal) == [
        ("disponible", (BEGAIEMENT,)), ("arreter", ()), ("jouer", (BEGAIEMENT,)),
        ("disponible", (BEGAIEMENT,)), ("arreter", ()), ("jouer", (BEGAIEMENT,))]


def test_duree_inconnue_au_manifeste_reste_nulle():
    sono, _ = _sono()
    sono.audio("didier20/superbe-jack.mp3", 7)
    assert sono.etat(7)[0][0]["duree_ms"] is None
    assert sono.etat(7)[0][0]["debut_ms"] == MURALE0


def test_un_recul_de_l_heure_murale_ne_change_ni_la_tenue_ni_le_debut_publie():
    """T5 : tenues et débuts sont des durées sur l'horloge de la logique (monotone) ; l'heure murale
    ne sert qu'à PUBLIER `debut_ms`. Un recul d'une heure du PC pendant une tenue ne l'allonge pas."""
    sono, _ = _sono()
    sono.relais("cut_voice", 1000)
    sono.audio(BEGAIEMENT, 1000)
    sono.murale_ms.ms -= 3_600_000              # l'heure du PC recule d'une heure
    sono.tic(1499)
    assert sono.etat(1499)[0][1]["valeur"] is True
    sono.tic(1500)                              # la tenue de 500 ms finit à l'heure monotone
    organes = sono.etat(1500)[0]
    assert organes[1]["valeur"] is False
    # début publié = maintenant (murale, reculée) moins l'âge de la lecture (500 ms)
    assert organes[0]["debut_ms"] == MURALE0 - 3_600_000 - 500


def test_stop_arrete():
    sono, p = _sono()
    sono.audio(BEGAIEMENT, 1000)
    sono.audio("stop", 1500)
    assert sono.etat(1500) == ([AUDIO_REPOS, CUT_REPOS, RIDEAU_REPOS], None)
    assert _sans_sante(p.audio.journal)[-1] == ("arreter", ())


def test_fin_de_fichier_vue_au_tic():
    sono, p = _sono()
    sono.audio(BEGAIEMENT, 1000)
    sono.tic(1050)
    assert sono.etat(1050)[0][0]["valeur"] == BEGAIEMENT
    p.audio.rendus["en_cours"] = False
    sono.tic(3200)
    assert sono.etat(3200)[0][0] == AUDIO_REPOS


# --- règle 2 : refus de chemin ---------------------------------------------------------------
@pytest.mark.parametrize("chemin,code", [
    ("/home/ros2_ws/src/sono/medias/audios/bugs-joues/begaiement.wav", "chemin_invalide"),
    ("../x.wav", "chemin_invalide"),
    ("bugs-joues/../begaiement.wav", "chemin_invalide"),
    ("bugs-joues/..begaiement.wav", "chemin_invalide"),
    ("nexiste/pas.mp3", "audio_inconnu"),
    ("", "audio_inconnu"),
])
def test_refus_de_chemin_ne_coupe_pas_la_lecture(chemin, code):
    sono, p = _sono()
    sono.audio(BEGAIEMENT, 1000)
    sono.audio(chemin, 1200)
    sono.murale_ms.ms += 200
    organes, refus = sono.etat(1200)
    assert refus == {"code": code, "detail": chemin, "t_ms": 1200}
    assert organes[0]["valeur"] == BEGAIEMENT and organes[0]["debut_ms"] == MURALE0
    assert _sans_sante(p.audio.journal)[-1] == ("jouer", (BEGAIEMENT,))


def test_audio_absent_du_disque_erreur_jusqu_au_prochain_ordre_accepte():
    sono, p = _sono(disponible=False)
    sono.audio(BEGAIEMENT, 1000)
    organes, refus = sono.etat(1000)
    assert refus == {"code": "audio_absent", "detail": BEGAIEMENT, "t_ms": 1000}
    assert organes[0] == dict(AUDIO_REPOS, sante="erreur")
    assert _sans_sante(p.audio.journal) == [("disponible", (BEGAIEMENT,))]   # rien coupé, rien joué
    sono.audio("nexiste/pas.mp3", 1100)                  # un autre refus : l'erreur reste
    assert sono.etat(1100)[0][0]["sante"] == "erreur"
    sono.relais("cut_voice", 1200)                       # le prochain ordre ACCEPTÉ la lève
    assert sono.etat(1200)[0][0]["sante"] == "ok" and sono.etat(1200)[1] is None


def test_sante_du_pilote_reportee():
    sono, _ = _sono(sante_audio="absent", sante_relais="absent")
    organes, _ = sono.etat(0)
    assert [o["sante"] for o in organes] == ["absent", "absent", "absent"]


# --- règle 3 : relais en impulsion bornée ----------------------------------------------------
def test_impulsion_tenue_499_500():
    sono, p = _sono()
    sono.relais("cut_voice", 10_000)
    assert sono.etat(10_000)[0][1] == dict(CUT_REPOS, valeur=True)
    sono.tic(10_499)
    assert sono.etat(10_499)[0][1]["valeur"] is True
    sono.tic(10_500)
    assert sono.etat(10_500)[0][1]["valeur"] is False
    assert [a for a in p.relais.journal if a[0] == "ecrire"] == [("ecrire", (0, True)), ("ecrire", (0, False))]


def test_rejoue_pendant_la_tenue_prolonge_d_une_tenue():
    sono, p = _sono()
    sono.relais("cut_voice", 0)
    sono.relais("cut_voice", 200)             # fin 500 -> 1000 ; aucune écriture de plus
    sono.tic(999)
    assert sono.etat(999)[0][1]["valeur"] is True
    sono.tic(1000)
    assert sono.etat(1000)[0][1]["valeur"] is False
    assert [a for a in p.relais.journal if a[0] == "ecrire"] == [("ecrire", (0, True)), ("ecrire", (0, False))]


def test_rejoue_apres_la_fin_repart_d_une_tenue():
    sono, _ = _sono()
    sono.relais("rideau", 0)
    sono.tic(100)
    sono.relais("rideau", 150)
    sono.tic(249)
    assert sono.etat(249)[0][2]["valeur"] is True
    sono.tic(250)
    assert sono.etat(250)[0][2]["valeur"] is False


def test_stop_remet_tous_les_relais_au_repos():
    sono, p = _sono()
    sono.relais("cut_voice", 0)
    sono.relais("rideau", 0)
    sono.relais("stop", 50)
    assert sono.etat(50)[0][1:] == [CUT_REPOS, RIDEAU_REPOS]
    assert [a for a in p.relais.journal if a[0] == "ecrire"] == [
        ("ecrire", (0, True)), ("ecrire", (3, True)), ("ecrire", (0, False)), ("ecrire", (3, False))]


def test_relais_inconnu_rien_ne_bouge():
    sono, p = _sono()
    sono.relais("klaxon", 5)
    assert sono.etat(5) == ([AUDIO_REPOS, CUT_REPOS, RIDEAU_REPOS],
                            {"code": "relais_inconnu", "detail": "klaxon", "t_ms": 5})
    assert [a for a in p.relais.journal if a[0] == "ecrire"] == []


def test_aucun_relais_actif_sans_fin():
    sono, _ = _sono()
    for t in range(0, 5000, 100):             # 50 ordres : la fin recule d'une tenue chacun
        sono.relais("rideau", t)
    sono.tic(5000 + 100 * 50)
    assert sono.etat(10_000)[0][2]["valeur"] is False


# --- règle 5 : payload illisible -------------------------------------------------------------
@pytest.mark.parametrize("valeur,detail", [(5, "5"), (None, "null"), ({"a": 1}, '{"a": 1}'),
                                           (["x"], '["x"]'), (True, "true")])
@pytest.mark.parametrize("ordre", ["audio", "relais"])
def test_payload_non_chaine_illisible(ordre, valeur, detail):
    sono, _ = _sono()
    getattr(sono, ordre)(valeur, 3)
    assert sono.etat(3) == ([AUDIO_REPOS, CUT_REPOS, RIDEAU_REPOS],
                            {"code": "ordre_illisible", "detail": detail, "t_ms": 3})


def test_refus_remis_a_nul_par_un_ordre_accepte_et_detail_borne():
    sono, _ = _sono()
    sono.audio("x" * 600, 1)
    assert sono.etat(1)[1] == {"code": "audio_inconnu", "detail": "x" * 512, "t_ms": 1}
    sono.audio("stop", 2)
    assert sono.etat(2)[1] is None


# --- suite d'actions attendue, en littéral ---------------------------------------------------
def test_suite_d_actions():
    sono, p = _sono()
    sono.repos()
    sono.audio(BEGAIEMENT, 100)
    sono.relais("cut_voice", 200)
    sono.audio("../x.wav", 300)
    sono.tic(700)
    sono.relais("stop", 800)
    sono.audio("stop", 900)
    assert _sans_sante(p.audio.journal) == [
        ("arreter", ()), ("disponible", (BEGAIEMENT,)), ("arreter", ()), ("jouer", (BEGAIEMENT,)),
        ("en_cours", ()), ("arreter", ())]
    assert _sans_sante(p.relais.journal) == [
        ("ecrire", (0, False)), ("ecrire", (3, False)), ("ecrire", (0, True)),
        ("ecrire", (0, False)), ("ecrire", (0, False)), ("ecrire", (3, False))]
    assert sono.etat(900) == ([AUDIO_REPOS, CUT_REPOS, RIDEAU_REPOS], None)

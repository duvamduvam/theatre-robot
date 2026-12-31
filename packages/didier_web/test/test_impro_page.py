"""STOP IMPRO sur la page scène (lot L1, 28/12) : ce que le bouton envoie, et ce qu'il affiche — l'état du
sélecteur (`jeu/impro_state`), jamais celui du clic. Le vrai scene_jeu.js joué par node, avec le harnais
de test_accuse_stop ; messages et libellés GRAVÉS."""
import json
import subprocess

import pytest

from didier_web.web_protocol import (TOPICS_LECTURE, ProtocolError, effective_whitelist, parse_client_message,
                                     scene_stop_commands, stop_all_commands)
from test_accuse_stop import HARNAIS, SCENE_JEU_JS, node

JOUER = """
const vus = [];
for (const [quoi, arg] of ETAPES) {
  if (quoi === "t") { maintenant = arg; }
  else if (quoi === "ecrivain") { state.isWriter = arg; }
  else if (quoi === "clic") { $(arg).cliquer(); }
  else if (quoi === "state") { afficherJeu(arg); }
  vus.push([$("impro").textContent, $("impro").classList.has("impro-allumee")]);
}
console.log(JSON.stringify({ vus: vus, envois: envois }));
"""
ALLUMEE, ETEINTE, INCONNU = ["IMPRO ALLUMÉE", True], ["IMPRO ÉTEINTE", False], ["IMPRO ?", False]
CLIC = ["clic", "impro"]


def jouer(etapes):
    script = (HARNAIS + SCENE_JEU_JS.read_text(encoding="utf-8")
              + "\nconst ETAPES = " + json.dumps(etapes) + ";\n" + JOUER)
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(sortie.stdout)


def etat(t_ms, impro=None, cause="cmd"):
    """Un `state` du pont, jeu vivant : corps/etat neuf, et jeu/impro_state si `impro` est donné."""
    topics = {"jeu/intention": {"msg": {"action": "rien", "t_ms": t_ms, "verrou": False}},
              "corps/etat": {"msg": {"v": 2, "t_ms": t_ms, "phrase": "ok"}}}
    if impro is not None:
        topics["jeu/impro_state"] = {"msg": {"impro": impro, "cause": cause, "t_ms": t_ms}}
    return ["state", {"topics": topics, "jeu_paire": None}]


@node
def test_l_etat_affiche_est_celui_du_selecteur_pas_celui_du_clic():
    r = jouer([etat(0, "off", "demarrage"), CLIC, etat(1, "on"), CLIC, etat(2, "off")])
    assert r["vus"] == [ETEINTE, ETEINTE, ALLUMEE, ALLUMEE, ETEINTE]
    # Rien d'autre : ni ordre au jeu, ni lancement de séance.
    assert r["envois"] == [["jeu/impro", "on"], ["jeu/impro", "off"]]


@node
def test_allumer_puis_eteindre_sans_etat_entre_les_deux_eteint():
    """L'état affiché a jusqu'à 2 s de retard : le second clic, et les suivants, éteignent (relecture du 29/12)."""
    r = jouer([etat(0, "off"), CLIC, CLIC, CLIC])
    assert r["envois"] == [["jeu/impro", "on"], ["jeu/impro", "off"], ["jeu/impro", "off"]]
    # Un état d'AVANT le premier clic, arrivé entre les deux, ne le confirme pas.
    assert jouer([etat(0, "off"), CLIC, etat(1, "off"), CLIC])["envois"] == [["jeu/impro", "on"], ["jeu/impro", "off"]]


@node
def test_un_allumage_refuse_se_redemande_apres_5_s():
    """Refusé, « on » n'est jamais confirmé : passé 5 s, l'état affiché fait foi de nouveau."""
    for delai, second in ((5000, "off"), (5001, "on")):
        r = jouer([etat(0, "off"), CLIC, ["t", delai], etat(delai, "off", "e_stop"), CLIC])
        assert r["envois"] == [["jeu/impro", "on"], ["jeu/impro", second]], delai


@node
def test_l_extinction_confirmee_le_clic_suivant_rallume():
    r = jouer([etat(0, "on"), CLIC, etat(1, "off"), CLIC])
    assert r["envois"] == [["jeu/impro", "off"], ["jeu/impro", "on"]]


@node
@pytest.mark.parametrize("cause, libelle", [
    ("e_stop", "IMPRO ÉTEINTE · arrêt d'urgence"), ("corps_sur", "IMPRO ÉTEINTE · corps verrouillé"),
    ("sans_superviseur", "IMPRO ÉTEINTE · personne ne surveille"), ("inconnue", "IMPRO ÉTEINTE")])
def test_la_cause_d_une_extinction_subie_se_lit_sur_le_bouton(cause, libelle):
    assert jouer([etat(0, "off", cause)])["vus"] == [[libelle, False]]


@node
def test_etat_inconnu_affiche_un_point_d_interrogation_et_le_clic_eteint():
    vide = ["state", {"topics": {}, "jeu_paire": None}]
    r = jouer([vide, CLIC, etat(1), etat(2, "ON"), etat(3, True), CLIC])
    assert r["vus"] == [INCONNU] * 6
    assert r["envois"] == [["jeu/impro", "off"], ["jeu/impro", "off"]]


@node
def test_jeu_muet_l_etat_n_est_plus_affiche():
    """Sélecteur mort : le pont ressert son dernier état latché, la page ne le croit que 5 s."""
    mort = etat(0, "on")
    r = jouer([mort, ["t", 5000], mort, ["t", 5001], mort])
    assert [r["vus"][i] for i in (0, 2, 4)] == [ALLUMEE, ALLUMEE, INCONNU]


@node
def test_lecture_seule_n_envoie_rien():
    assert jouer([etat(0, "off"), ["ecrivain", False], CLIC])["envois"] == []


@node
def test_le_gros_stop_de_la_scene_n_eteint_pas_l_impro():
    """Deux gestes distincts : arrêter Didier (STOP) et lui retirer l'initiative (IMPRO)."""
    assert jouer([etat(0, "on"), ["clic", ".jeu-stop"]])["envois"] == [{"type": "scene_stop"}]
    assert "jeu/impro" not in [topic for topic, _valeur in scene_stop_commands(True)]


@pytest.mark.parametrize("repetition", [True, False])
def test_le_stop_general_eteint_l_impro_apres_les_roues(repetition):
    ordres = stop_all_commands(repetition)
    assert ordres.count(("jeu/impro", "off")) == 1
    assert ordres.index(("animation", False)) < ordres.index(("jeu/impro", "off"))


def test_le_pont_accepte_la_commande_et_jamais_l_etat():
    for repetition in (True, False):
        recu = parse_client_message('{"type": "cmd", "topic": "jeu/impro", "value": "off"}',
                                    effective_whitelist(repetition))
        assert (recu["topic"], recu["value"]) == ("jeu/impro", "off")
        with pytest.raises(ProtocolError):
            parse_client_message('{"type": "cmd", "topic": "jeu/impro_state", "value": "on"}',
                                 effective_whitelist(repetition))
    assert "jeu/impro_state" in TOPICS_LECTURE

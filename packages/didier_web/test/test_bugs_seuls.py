"""Interrupteur « Bugs tout seuls » de la page scène (25/12) : ce qu'il envoie, et ce qu'il affiche —
l'état du sélecteur (`bugs_seuls` de jeu/intention), jamais celui du clic. Le vrai scene_jeu.js joué par
node, avec le harnais de test_accuse_stop ; messages et libellés GRAVÉS."""
import json
import subprocess

import pytest

from didier_web.web_protocol import ProtocolError, effective_whitelist, parse_client_message
from test_accuse_stop import HARNAIS, SCENE_JEU_JS, node

JOUER = """
const vus = [];
for (const [quoi, arg] of ETAPES) {
  if (quoi === "t") { maintenant = arg; }
  else if (quoi === "ecrivain") { state.isWriter = arg; }
  else if (quoi === "clic") { $("bugs-seuls").cliquer(); }
  else if (quoi === "state") { afficherJeu(arg); }
  vus.push([$("bugs-seuls").textContent, $("bugs-seuls").classList.has("bugs-allumes")]);
}
console.log(JSON.stringify({ vus: vus, envois: envois }));
"""
ETEINTS, ALLUMES, INCONNU = (["Bugs tout seuls : ÉTEINTS", False], ["Bugs tout seuls : ALLUMÉS", True],
                             ["Bugs tout seuls : ?", False])
CLIC = ["clic", None]


def jouer(etapes):
    script = (HARNAIS + SCENE_JEU_JS.read_text(encoding="utf-8")
              + "\nconst ETAPES = " + json.dumps(etapes) + ";\n" + JOUER)
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(sortie.stdout)


def etat(t_ms, **champs):
    """Un `state` du pont, jeu vivant : jeu/intention avec ces champs, corps/etat neuf."""
    return ["state", {"topics": {
        "jeu/intention": {"msg": dict({"action": "rien", "t_ms": t_ms, "verrou": False}, **champs)},
        "corps/etat": {"msg": {"v": 2, "t_ms": t_ms, "phrase": "ok"}}}, "jeu_paire": None}]


@node
def test_l_etat_affiche_est_celui_du_selecteur_pas_celui_du_clic():
    r = jouer([etat(0, bugs_seuls=False), CLIC, etat(1, bugs_seuls=True), CLIC, etat(2, bugs_seuls=False)])
    assert r["vus"] == [ETEINTS, ETEINTS, ALLUMES, ALLUMES, ETEINTS]
    # Ni `presence`, ni lancement de séance : un interrupteur, pas un ordre.
    assert r["envois"] == [["jeu/console", {"cmd": "bugs_seuls", "actif": True}],
                           ["jeu/console", {"cmd": "bugs_seuls", "actif": False}]]


@node
def test_etat_inconnu_affiche_un_point_d_interrogation_et_le_clic_eteint():
    """Jamais reçu, sélecteur sans ce champ (mode dégradé), valeur qui n'est pas un booléen."""
    vide = ["state", {"topics": {}, "jeu_paire": None}]
    r = jouer([vide, CLIC, etat(1), etat(2, bugs_seuls="true"), etat(3, bugs_seuls=1)])
    assert r["vus"] == [INCONNU] * 5
    assert r["envois"] == [["jeu/console", {"cmd": "bugs_seuls", "actif": False}]]


@node
def test_jeu_muet_l_etat_n_est_plus_affiche():
    """Sélecteur mort : le pont ressert sa dernière intention, la page ne la croit que 5 s."""
    mort = etat(0, bugs_seuls=True)
    r = jouer([mort, ["t", 5000], mort, ["t", 5001], mort])
    assert [r["vus"][i] for i in (0, 2, 4)] == [ALLUMES, ALLUMES, INCONNU]


@node
def test_lecture_seule_n_envoie_rien():
    assert jouer([etat(0, bugs_seuls=False), ["ecrivain", False], CLIC])["envois"] == []


def test_le_pont_ne_l_accepte_qu_en_repetition():
    """`jeu/console` : sim seulement ; la valeur passe telle quelle, le sélecteur juge le booléen."""
    brut = json.dumps({"type": "cmd", "topic": "jeu/console", "value": {"cmd": "bugs_seuls", "actif": True}})
    assert parse_client_message(brut, effective_whitelist(True))["value"] == {"cmd": "bugs_seuls", "actif": True}
    with pytest.raises(ProtocolError):
        parse_client_message(brut, effective_whitelist(False))

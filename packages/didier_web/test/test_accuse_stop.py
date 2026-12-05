"""T56 (décision de David du 05/12) — l'accusé du gros STOP du panneau Jeu de la page scène.

Le pont juge (didier_web.paire_jeu.verrouille, `jeu_verrouille` du state) ; la page tient le cycle et
peint le bouton : rouge au repos, clignote (classe `jeu-stop-attente`) tant qu'aucun corps/etat reçu
APRÈS le clic ne dit Didier verrouillé, gris (`jeu-stop-accuse`) une fois accusé et jusqu'à ce que
Didier reparte ; « STOP non reçu · retente » sous la paire au-delà de CORPS_MUET_MS (5 s). Le VRAI
scene_jeu.js est joué par node (comme lumieres.js dans test_apercu_lumieres.py), DOM et horloge
simulés. Valeurs GRAVÉES ; contrôlé par mutation (rapportée dans la PR).
"""
import json
import pathlib
import shutil
import subprocess

import pytest

from didier_web import paire_jeu, web_protocol
from theatre_contrats import corps_etat

SCENE_JEU_JS = pathlib.Path(paire_jeu.__file__).parent.parent / "static" / "scene_jeu.js"
NOEUD = shutil.which("node")


def corps(cause="aucune", marche="en_route", t_ms=0):
    return {"v": 1, "t_ms": t_ms, "marche": marche, "cause": cause, "qui_relance": None,
            "repart_dans_s": None, "geste": None, "ici": {"sur": None, "proches": []}, "phrase": "ok"}


# ---------------------------------------------------------------- le pont
@pytest.mark.parametrize("cause, attendu", [
    ("david_stop_console", True), ("david_stop_voix", True), ("david_route_off", True),
    ("corps_sur_verrou", True), ("aucune", False), ("didier_pause", False), ("corps_sur_zone", False),
    ("seance_non_lancee", False), ("geste_fini", False),
])
def test_verrouille_selon_la_cause(cause, attendu):
    assert paire_jeu.verrouille({"corps/etat": {"msg": corps(cause, "arrete"), "age_s": 0.5}}) is attendu


def test_verrouille_none_sans_corps_frais():
    """Périmé à 3,0 / 3,1 s (corps_etat.PEREMPTION_S), absent ou illisible : None, jamais un avis."""
    frais = {"corps/etat": {"msg": corps("david_stop_console", "arrete"), "age_s": 3.0}}
    assert paire_jeu.verrouille(frais) is True
    assert paire_jeu.verrouille({"corps/etat": dict(frais["corps/etat"], age_s=3.1)}) is None
    assert paire_jeu.verrouille({}) is None
    assert paire_jeu.verrouille({"corps/etat": {"msg": "illisible", "age_s": 0.1}}) is None


def test_la_table_du_contrat():
    assert corps_etat.CAUSES_ACCUSE_STOP == ("david_stop_console", "david_stop_voix", "david_route_off",
                                            "corps_sur_verrou")


def test_build_state_porte_l_accuse():
    assert web_protocol.build_state({}, [], 0, False, jeu_verrouille=False)["jeu_verrouille"] is False
    assert web_protocol.build_state({}, [], 0, False, jeu_verrouille=True)["jeu_verrouille"] is True
    assert "jeu_verrouille" not in web_protocol.build_state({}, [], 0, False)


# ---------------------------------------------------------------- la page, jouée par node
HARNAIS = """
let maintenant = 0;
Date.now = () => maintenant;
globalThis.setInterval = () => 0;
function el() {
  const classes = new Set();
  const ecoutes = [];
  return { classList: { toggle(c, on) { if (on) { classes.add(c); } else { classes.delete(c); } },
                        has: (c) => classes.has(c) },
           textContent: "", title: "", hidden: false, style: {}, dataset: {}, value: "", children: [],
           replaceChildren() {}, append() {}, appendChild() {}, prepend() {},
           addEventListener(type, f) { if (type === "click") { ecoutes.push(f); } },
           cliquer() { ecoutes.forEach((f) => f()); } };
}
const elements = {};
const $ = (id) => elements[id] || (elements[id] = el());
$(".jeu-stop").dataset.jeu = "stop";
// Les boutons du panneau : seul le gros STOP compte ici (ses écouteurs, dans l'ordre de la page).
const document = { createElement: el, querySelector: (s) => $(s),
                   querySelectorAll: (s) => (s === ".jeu-bouton" ? [$(".jeu-stop")] : []),
                   visibilityState: "visible" };
const state = { isWriter: true, attenteAck: {}, rehearsal: true };
const envois = [];
function envoyer(m) { envois.push(m); }
function envoyerSaisie() {}
function envoyerCmd() {}
function logErreur() {}
function remplirCibles() {}
function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }
function valeurTopic(topics, nom) {
  const info = topics[nom];
  return info ? JSON.stringify(info.msg) : null;
}
"""

JOUER = """
const vus = [];
for (const [quoi, arg] of ETAPES) {
  if (quoi === "t") { maintenant = arg; }
  else if (quoi === "ecrivain") { state.isWriter = arg; }
  else if (quoi === "clic") { $(".jeu-stop").cliquer(); }
  else if (quoi === "state") { afficherJeu(arg); }
  else if (quoi === "voir") {
    peindreStopJeu();
    const c = $(".jeu-stop").classList;
    vus.push([c.has("jeu-stop-attente") ? "clignote" : c.has("jeu-stop-accuse") ? "gris" : "rouge",
              $("jeu-paire").textContent]);
  }
}
console.log(JSON.stringify({ vus: vus, envois: envois }));
"""


def jouer(etapes):
    script = HARNAIS + SCENE_JEU_JS.read_text(encoding="utf-8") + "\nconst ETAPES = " + json.dumps(etapes) + ";\n" + JOUER
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(sortie.stdout)


def etat_du_pont(cause="aucune", t_ms=0, verrouille=False, paire="en route"):
    """Un `state` du pont : corps/etat publié à `t_ms` (son brut change avec lui)."""
    msg = {"topics": {"corps/etat": {"msg": corps(cause, "arrete", t_ms), "age_s": 0.1}},
           "jeu_paire": {"allume": None, "texte": paire}}
    if verrouille is not None:
        msg["jeu_verrouille"] = verrouille
    return ["state", msg]


pytestmark_node = pytest.mark.skipif(NOEUD is None, reason="node absent : scene_jeu.js non joué")


@pytestmark_node
def test_rouge_au_repos_puis_clignote_puis_gris():
    r = jouer([["t", 0], etat_du_pont(), ["voir", None],
               ["t", 100], ["clic", None], ["voir", None],
               ["t", 2000], etat_du_pont("david_stop_console", 1500, True, "arrêté (console) jusqu'au GO"),
               ["voir", None]])
    assert r["vus"] == [["rouge", "en route"], ["clignote", "en route"], ["gris", "arrêté (console) jusqu'au GO"]]
    assert r["envois"] == [{"type": "scene_stop"}]          # le message du STOP ne change pas


@pytestmark_node
def test_seul_un_corps_etat_recu_apres_le_clic_accuse():
    """Le même brut qu'au clic (aucune nouvelle publication) n'accuse pas, même verrouillé."""
    r = jouer([["t", 0], etat_du_pont("corps_sur_verrou", 0, True), ["t", 100], ["clic", None],
               ["t", 2000], etat_du_pont("corps_sur_verrou", 0, True), ["voir", None],
               ["t", 2500], etat_du_pont("corps_sur_verrou", 2400, True), ["voir", None]])
    assert [v[0] for v in r["vus"]] == ["clignote", "gris"]


@pytestmark_node
def test_un_corps_etat_qui_laisse_avancer_n_accuse_pas():
    r = jouer([["t", 0], etat_du_pont(), ["t", 100], ["clic", None],
               ["t", 2000], etat_du_pont("aucune", 1900, False), ["voir", None]])
    assert r["vus"] == [["clignote", "en route"]]


@pytestmark_node
def test_sans_avis_du_pont_pas_d_accuse():
    """Brut neuf mais `jeu_verrouille` absent (le pont n'a pas de corps/etat frais) : il clignote."""
    r = jouer([["t", 0], etat_du_pont(), ["t", 100], ["clic", None],
               ["t", 2000], etat_du_pont("david_stop_console", 1900, None), ["voir", None]])
    assert [v[0] for v in r["vus"]] == ["clignote"]


@pytestmark_node
def test_non_recu_au_dela_de_cinq_secondes_sans_limite_de_clignotement():
    r = jouer([["t", 0], etat_du_pont(), ["t", 100], ["clic", None],
               ["t", 5100], ["voir", None], ["t", 5101], ["voir", None],
               ["t", 600000], ["voir", None]])
    assert r["vus"] == [["clignote", "en route"], ["clignote", "STOP non reçu · retente"],
                        ["clignote", "STOP non reçu · retente"]]


@pytestmark_node
def test_gris_jusqu_a_ce_que_didier_reparte():
    r = jouer([["t", 0], etat_du_pont(), ["t", 100], ["clic", None],
               ["t", 2000], etat_du_pont("david_stop_console", 1900, True), ["voir", None],
               ["t", 4000], etat_du_pont("david_stop_console", 3900, None), ["voir", None],   # pas frais : rouge
               ["t", 6000], etat_du_pont("david_stop_console", 5900, True), ["voir", None],   # revenu : gris
               ["t", 8000], etat_du_pont("aucune", 7900, False), ["voir", None],              # il repart
               ["t", 10000], etat_du_pont("david_stop_console", 9900, True), ["voir", None]])  # sans clic
    assert [v[0] for v in r["vus"]] == ["gris", "rouge", "gris", "rouge", "rouge"]


@pytestmark_node
def test_pas_de_jeu_au_clic_aucun_accuse():
    """Jamais de corps/etat, puis un corps/etat périmé au clic (plus de 5 s sans brut neuf)."""
    r = jouer([["t", 100], ["clic", None],
               ["t", 2000], etat_du_pont("david_stop_console", 1900, True), ["voir", None]])
    assert [v[0] for v in r["vus"]] == ["clignote"]
    r = jouer([["t", 0], etat_du_pont(), ["t", 5001], ["clic", None],
               ["t", 6000], etat_du_pont("david_stop_console", 5900, True), ["voir", None]])
    assert [v[0] for v in r["vus"]] == ["clignote"]
    r = jouer([["t", 0], etat_du_pont(), ["t", 5000], ["clic", None],                  # frais à 5,000 s
               ["t", 6000], etat_du_pont("david_stop_console", 5900, True), ["voir", None]])
    assert [v[0] for v in r["vus"]] == ["gris"]


@pytestmark_node
def test_un_nouveau_stop_relance_le_cycle():
    r = jouer([["t", 0], etat_du_pont(), ["t", 100], ["clic", None],
               ["t", 2000], etat_du_pont("david_stop_console", 1900, True), ["voir", None],
               ["t", 3000], ["clic", None], ["voir", None],
               ["t", 8001], ["voir", None]])
    assert r["vus"] == [["gris", "en route"], ["clignote", "en route"], ["clignote", "STOP non reçu · retente"]]
    assert r["envois"] == [{"type": "scene_stop"}, {"type": "scene_stop"}]


@pytestmark_node
def test_lecture_seule_rien_ne_part_rien_ne_clignote():
    r = jouer([["t", 0], etat_du_pont(), ["ecrivain", False], ["t", 100], ["clic", None], ["voir", None]])
    assert r == {"vus": [["rouge", "en route"]], "envois": []}

"""T56 (décisions de David du 05/12) — l'accusé du gros STOP du panneau Jeu de la page scène.

L'accusé est `jeu/intention` (son `verrou`, le verrou de David), que la page reçoit déjà dans les
topics du state (web_protocol.TOPICS_LECTURE). La page tient le cycle et peint le bouton : rouge au
repos ; cliqué avec un jeu vivant (corps/etat frais, CORPS_MUET_MS), clignote (classe
`jeu-stop-attente`) tant qu'aucune intention reçue APRÈS le clic ne dit `verrou` vrai, gris
(`jeu-stop-accuse`) une fois accusé et jusqu'à une intention à `verrou` faux ; « STOP non reçu ·
retente » sous la paire au-delà de 5 s ; un GO envoyé d'ici ou un nouveau STOP ferment le cycle. Le
VRAI scene_jeu.js est joué par node (même convention que test_apercu_lumieres.py et
test_web_protocol.py : sans node, ces tests sont sautés), DOM et horloge simulés. Valeurs GRAVÉES ;
contrôlé par mutation (rapportée dans la PR).
"""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

from didier_web import web_protocol

STATIC = pathlib.Path(web_protocol.__file__).parent.parent / "static"
SCENE_JEU_JS = STATIC / "scene_jeu.js"
NOEUD = shutil.which("node")


# ---------------------------------------------------------------- le pont et la feuille de style
def test_le_state_porte_jeu_intention():
    """R2 : la page lit l'accusé dans les topics du state ; jeu/intention doit y rester."""
    assert "jeu/intention" in web_protocol.TOPICS_LECTURE
    assert "corps/etat" in web_protocol.TOPICS_LECTURE


def _regle(css, selecteur):
    """Le corps d'une règle CSS (déclarations sans espaces superflus), selon son sélecteur exact."""
    trouve = re.findall(r"^" + re.escape(selecteur) + r" \{ (.*?) \}$", css, re.M)
    assert len(trouve) == 1, selecteur
    return trouve[0]


def test_les_regles_css_du_clignotement_et_du_gris():
    """R2 : présence ET contenu des deux règles ; le gris est après :hover (il gagne au survol)."""
    css = (STATIC / "scene.css").read_text(encoding="utf-8")
    assert _regle(css, ".jeu-stop.jeu-stop-attente") == "animation: jeu-stop-clignote 1s steps(1, end) infinite;"
    assert _regle(css, "@keyframes jeu-stop-clignote") == "50% { background: #2a1214; color: var(--stop); }"
    assert _regle(css, ".jeu-stop.jeu-stop-accuse") == "background: #5d544f; border-color: #8a7f78; color: #f4ede2;"
    assert css.index(".jeu-stop:hover") < css.index(".jeu-stop.jeu-stop-accuse")


# ---------------------------------------------------------------- la page, jouée par node
HARNAIS = """
let maintenant = 0;
Date.now = () => maintenant;
const intervalles = [];
globalThis.setInterval = (f, ms) => { intervalles.push([f.name, ms]); return 0; };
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
$(".jeu-go").dataset.jeu = "go";
// Les boutons de la paire, dans l'ordre de la page : leurs écouteurs, envoyerJeu d'abord.
const document = { createElement: el, querySelector: (s) => $(s),
                   querySelectorAll: (s) => (s === ".jeu-bouton" ? [$(".jeu-stop"), $(".jeu-go")] : []),
                   visibilityState: "visible" };
const state = { isWriter: true, attenteAck: {}, rehearsal: true };
const envois = [];
function envoyer(m) { envois.push(m); }
function envoyerSaisie(t, v) { envois.push([t, v]); }
function envoyerCmd(t, v) { envois.push(["cmd", t, v]); }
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
  else if (quoi === "seance") { state.seance = arg; }
  else if (quoi === "clic") { $(arg).cliquer(); }
  else if (quoi === "state") { afficherJeu(arg); }
  else if (quoi === "voir") {
    peindreStopJeu();
    const c = $(".jeu-stop").classList;
    vus.push([c.has("jeu-stop-attente") ? "clignote" : c.has("jeu-stop-accuse") ? "gris" : "rouge",
              $("jeu-paire").textContent]);
  }
}
console.log(JSON.stringify({ vus: vus, envois: envois, intervalles: intervalles }));
"""


def jouer(etapes):
    script = (HARNAIS + SCENE_JEU_JS.read_text(encoding="utf-8")
              + "\nconst ETAPES = " + json.dumps(etapes) + ";\n" + JOUER)
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(sortie.stdout)


STOP, GO, VOIR = ["clic", ".jeu-stop"], ["clic", ".jeu-go"], ["voir", None]


def etat(t_ms, verrou=False, corps=True, paire="en route"):
    """Un `state` du pont : jeu/intention publiée à `t_ms` (son brut change avec lui, None : absente),
    corps/etat publié aussi (son brut change : le jeu vit) sauf `corps=False`."""
    topics = {}
    if verrou is not None:
        topics["jeu/intention"] = {"msg": {"action": "attendre", "t_ms": t_ms, "verrou": verrou}, "age_s": 0.1}
    if corps:
        topics["corps/etat"] = {"msg": {"v": 1, "t_ms": t_ms, "phrase": "ok"}, "age_s": 0.1}
    return ["state", {"topics": topics, "jeu_paire": {"allume": None, "texte": paire}}]


node = pytest.mark.skipif(NOEUD is None, reason="node absent : scene_jeu.js non joué")


@node
def test_rafraichissement_periodique_pose():
    """R2 : STOP_NON_RECU paraît sans attendre le state suivant (peindreStopJeu toutes les 250 ms)."""
    assert ["peindreStopJeu", 250] in jouer([])["intervalles"]


@node
def test_rouge_au_repos_puis_clignote_puis_gris():
    r = jouer([["t", 0], etat(0), VOIR, ["t", 100], STOP, VOIR,
               ["t", 2000], etat(1900, True, paire="arrêté (console) jusqu'au GO"), VOIR])
    assert r["vus"] == [["rouge", "en route"], ["clignote", "en route"], ["gris", "arrêté (console) jusqu'au GO"]]
    assert r["envois"] == [{"type": "scene_stop"}]          # le message du STOP ne change pas


@node
def test_seule_une_intention_recue_apres_le_clic_accuse():
    """Le même brut qu'au clic (aucune nouvelle publication) n'accuse pas, même verrouillé."""
    r = jouer([["t", 0], etat(0, True), ["t", 100], STOP, ["t", 2000], etat(0, True), VOIR,
               ["t", 2500], etat(2400, True), VOIR])
    assert [v[0] for v in r["vus"]] == ["clignote", "gris"]


@node
def test_sans_verrou_ou_sans_intention_pas_d_accuse():
    for apres in (etat(1900, False), etat(1900, None), etat(1900, "console")):
        r = jouer([["t", 0], etat(0), ["t", 100], STOP, ["t", 2000], apres, VOIR])
        assert [v[0] for v in r["vus"]] == ["clignote"], apres


@node
def test_non_recu_au_dela_de_cinq_secondes_sans_limite_de_clignotement():
    r = jouer([["t", 0], etat(0), ["t", 100], STOP, ["t", 5100], VOIR, ["t", 5101], VOIR,
               ["t", 600000], VOIR])
    assert r["vus"] == [["clignote", "en route"], ["clignote", "STOP non reçu · retente"],
                        ["clignote", "STOP non reçu · retente"]]


@node
def test_gris_jusqu_a_ce_que_didier_reparte():
    r = jouer([["t", 0], etat(0), ["t", 100], STOP,
               ["t", 2000], etat(1900, True), VOIR,
               ["t", 4000], etat(3900, None), VOIR,                  # intention absente : rien ne change
               ["t", 9001], VOIR,                                    # corps/etat muet plus de 5 s : rouge
               ["t", 9500], etat(9400, True), VOIR,                  # le jeu revient : gris
               ["t", 10000], etat(9900, False), VOIR,                # verrou levé : rouge
               ["t", 12000], etat(11900, True), VOIR])               # sans nouveau STOP : rouge
    assert [v[0] for v in r["vus"]] == ["gris", "gris", "rouge", "gris", "rouge", "rouge"]


@node
def test_sans_jeu_vivant_au_clic_aucun_cycle():
    """C1 : jamais de corps/etat (vrai robot sans jeu), ou muet depuis plus de 5 s : rouge."""
    r = jouer([["t", 100], STOP, VOIR, ["t", 600000], VOIR, ["t", 600001], etat(600000, True), VOIR])
    assert r["vus"] == [["rouge", ""], ["rouge", ""], ["rouge", "en route"]]
    assert r["envois"] == [{"type": "scene_stop"}]
    r = jouer([["t", 0], etat(0), ["t", 5001], STOP, VOIR])
    assert [v[0] for v in r["vus"]] == ["rouge"]
    r = jouer([["t", 0], etat(0), ["t", 5000], STOP, VOIR])            # frais à 5,000 s
    assert [v[0] for v in r["vus"]] == ["clignote"]


@node
def test_go_ferme_le_cycle():
    """C4 : un GO envoyé d'ici ferme le cycle (clignotement comme gris) ; le GO part pareil."""
    r = jouer([["t", 0], etat(0), ["t", 100], STOP, ["t", 6000], VOIR, GO, VOIR,
               ["t", 6100], etat(6000, True), VOIR])
    assert r["vus"] == [["clignote", "STOP non reçu · retente"], ["rouge", "en route"], ["rouge", "en route"]]
    assert r["envois"] == [{"type": "scene_stop"}, ["jeu/console", {"cmd": "go", "presence": True}]]
    r = jouer([["t", 0], etat(0), ["t", 100], STOP, ["t", 2000], etat(1900, True), VOIR, GO, VOIR])
    assert [v[0] for v in r["vus"]] == ["gris", "rouge"]


@node
def test_un_nouveau_stop_relance_le_cycle():
    r = jouer([["t", 0], etat(0), ["t", 100], STOP, ["t", 2000], etat(1900, True), VOIR,
               ["t", 3000], STOP, VOIR, ["t", 8001], VOIR])
    assert r["vus"] == [["gris", "en route"], ["clignote", "en route"], ["clignote", "STOP non reçu · retente"]]
    assert r["envois"] == [{"type": "scene_stop"}, {"type": "scene_stop"}]


@node
def test_un_nouveau_stop_sans_jeu_ne_ferme_pas_le_cycle():
    """N1 (seconde relecture, décision inversée) : « retente » parti lui aussi dans le vide (corps/etat
    muet depuis plus de 5 s) — il clignote encore, le texte reste ; le STOP part pareil."""
    r = jouer([["t", 0], etat(0), ["t", 100], STOP, ["t", 6000], STOP, VOIR, ["t", 6600], VOIR])
    assert r["vus"] == [["clignote", "STOP non reçu · retente"], ["clignote", "STOP non reçu · retente"]]
    assert r["envois"] == [{"type": "scene_stop"}, {"type": "scene_stop"}]
    r = jouer([["t", 0], etat(0), ["t", 6000], STOP, VOIR])           # sans cycle : rien ne change
    assert r["vus"] == [["rouge", "en route"]]


@node
def test_lecture_seule_seul_le_stop_part():
    r = jouer([["t", 0], etat(0), ["ecrivain", False], ["t", 100], STOP, VOIR])
    assert r["envois"] == [{"type": "scene_stop"}]
    r = jouer([["t", 0], etat(0), ["ecrivain", False], ["t", 100], GO, VOIR])
    assert r["envois"] == []
    r = jouer([["t", 0], etat(0), ["t", 100], STOP, ["ecrivain", False], GO, VOIR])
    assert [v[0] for v in r["vus"]] == ["clignote"]


@node
def test_go_lance_la_seance_qui_attend():
    """Décision 7 (étude UX télécommande, 29/11), codée sur la page le 09/12 : séance en attente ou
    terminée (plus de « Démarrer » pour la relancer), GO envoie `rehearsal/cmd start` PUIS le GO du
    jeu ; en cours ou inconnue (vrai robot, régisseur muet) : le GO seul."""
    go = ["jeu/console", {"cmd": "go", "presence": True}]
    for lancer in ("attente", "terminee"):
        assert jouer([["seance", lancer], GO])["envois"] == [["cmd", "rehearsal/cmd", "start"], go], lancer
    for autre in ("en_cours", None):
        assert jouer([["seance", autre], GO])["envois"] == [go], autre
    assert jouer([["ecrivain", False], ["seance", "attente"], GO])["envois"] == []

"""« Suis-moi » et le clavier de la page scène (spec-suiveur-sim.md §2 à §4), les VRAIS scripts joués par
node (même convention que test_accuse_stop.py : sans node, ces tests sont sautés). Valeurs GRAVÉES ;
contrôlé par mutation (rapportée dans la PR).
"""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

from didier_web import web_protocol
from theatre_contrats import partenaire

STATIC = pathlib.Path(web_protocol.__file__).parent.parent / "static"
node = pytest.mark.skipif(shutil.which("node") is None, reason="node absent : scripts de la page non joués")

HARNAIS = """
let maintenant = 0;
Date.now = () => maintenant;
let minuterie = null;
globalThis.setInterval = (f, ms) => { if (ms === 100) { minuterie = f; } return ms; };
globalThis.clearInterval = () => { minuterie = null; };
const envois = [];
function el(nom, tagName) {
  const classes = new Set();
  const ecoutes = [];
  return { nom: nom, tagName: tagName || "DIV", dataset: {}, style: {}, children: [], textContent: "", value: "",
           classList: { toggle(c, on) { if (on) { classes.add(c); } else { classes.delete(c); } }, has: (c) => classes.has(c) },
           replaceChildren() {}, append() {}, appendChild() {}, prepend() {},
           addEventListener(type, f) { if (type === "click") { ecoutes.push(f); } },
           click() { ecoutes.forEach((f) => f()); },
           focus() { envois.push(["focus", nom]); }, blur() { envois.push(["blur", nom]); } };
}
const elements = {};
const $ = (id) => elements[id] || (elements[id] = el(id));
$(".jeu-stop").dataset.jeu = "stop";
$(".jeu-go").dataset.jeu = "go";
const clavier = { keydown: [], keyup: [] };
const document = { createElement: el, querySelector: (s) => $(s),
                   querySelectorAll: (s) => (s === ".jeu-bouton" ? [$(".jeu-stop"), $(".jeu-go")] : []),
                   addEventListener(type, f) { clavier[type].push(f); }, visibilityState: "visible" };
const window = { addEventListener() {} };
const state = { isWriter: true, attenteAck: {}, rehearsal: true, route: null, arretDavid: false };
const liaison = {};
function afficherMission() {}
function afficherCorpsSur() {}
function afficherAppareils() {}
function majVuePrincipale() {}
function envoyer(m) { envois.push(m.type); }
function envoyerSaisie(t, v) { envois.push([t, v]); }
function envoyerCmd(t, v) { envois.push([t, v]); }
function choisirOnglet(nom) { envois.push(["onglet", nom]); }
function logErreur() {}
function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }
"""

JOUER = """
installerPartenaire();
installerRaccourcis();
const verts = [];
for (const [quoi, arg, plus] of ETAPES) {
  if (quoi === "t") { maintenant = arg; }
  else if (quoi === "poser") { Object.assign(state, arg); }
  else if (quoi === "clic") { $(arg).click(); }
  else if (quoi === "state") {          // un message du pont, par le crochet de la page
    const topics = {};
    for (const [nom, valeur] of Object.entries(arg)) {
      if (valeur !== null) { topics[nom] = { msg: valeur, age_s: 0.1 }; }
    }
    liaison.surEtat({ topics: topics, jeu_paire: null });
    verts.push($("suis-moi").classList.has("en-cours"));
  }
  else if (quoi === "tic") { if (minuterie) { minuterie(); } }
  else {                                // keydown / keyup
    const ev = Object.assign({ key: arg, target: el("page"), shiftKey: false, ctrlKey: false, altKey: false,
                               metaKey: false, isComposing: false, repeat: false,
                               preventDefault() { envois.push("preventDefault"); } }, plus || {});
    if (ev.champ) { ev.target = el("champ", "INPUT"); }
    clavier[quoi].forEach((f) => f(ev));
  }
}
console.log(JSON.stringify({ envois: envois, verts: verts }));
"""


def jouer(*etapes):
    scripts = "".join((STATIC / nom).read_text(encoding="utf-8") for nom in ("scene.js", "scene_jeu.js", "scene_partenaire.js"))
    script = HARNAIS + scripts.replace('"use strict";', "") + "\nconst ETAPES = " + json.dumps(etapes) + ";\n" + JOUER
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


SUIS_MOI = ["clic", "suis-moi"]
ROUTE_OFF, ON, OFF = ["route", "off"], ["follow", "on"], ["follow", "off"]


def etat(route, suivi="off", arret=False):
    return ["state", {"route_state": route, "follow_state": suivi,
                      "rehearsal/state": {"seance": "en_cours", "arret_david": arret}}]


# ---------------------------------------------------------------- « Suis-moi » (§3)
@node
@pytest.mark.parametrize("coupee", ["off", "arrived"])
def test_route_coupee_d_abord_puis_follow_on_seulement_une_fois_vue(coupee):
    attente = [etat("on"), SUIS_MOI, etat("on"), etat("goto"), etat(None)]
    assert jouer(*attente)["envois"] == [ROUTE_OFF]                      # pas encore vue coupée : il attend
    r = jouer(*attente, etat(coupee), etat("off", "on"))
    assert r["envois"] == [ROUTE_OFF, ON]
    assert r["verts"] == [False, False, False, False, False, True]      # l'état publié, jamais le clic


@node
def test_route_deja_coupee_on_attend_quand_meme_un_state_recu_apres_le_clic():
    assert jouer(etat("off"), SUIS_MOI)["envois"] == [ROUTE_OFF]
    assert jouer(etat("off"), SUIS_MOI, etat("off"))["envois"] == [ROUTE_OFF, ON]
    # Route remise entre-temps : c'est l'état de CE message qui compte, pas celui du précédent.
    assert jouer(etat("off"), SUIS_MOI, etat("on"))["envois"] == [ROUTE_OFF]


@node
def test_rappuye_il_s_arrete():
    assert jouer(etat("off", "on"), SUIS_MOI, etat("off"))["envois"] == [OFF]
    # Second clic avant que l'état ne soit relu : c'est un arrêt, jamais un second départ.
    assert jouer(etat("off"), SUIS_MOI, SUIS_MOI, etat("off"))["envois"] == [ROUTE_OFF, OFF]
    assert jouer(etat("off"), SUIS_MOI, etat("off"), SUIS_MOI, etat("off"))["envois"] == [ROUTE_OFF, ON, OFF]


@node
def test_un_follow_on_refuse_n_est_pas_redemande():
    r = jouer(etat("off"), SUIS_MOI, etat("off"), etat("off"), etat("off"))
    assert r["envois"] == [ROUTE_OFF, ON]
    assert r["verts"] == [False] * 4


@node
@pytest.mark.parametrize("entre, envoye", [
    (["clic", ".jeu-stop"], ["scene_stop"]),
    (["keydown", "Escape"], ["scene_stop"]),
    (["clic", ".jeu-go"], [["jeu/console", {"cmd": "go", "presence": True}]]),
    (["poser", {"isWriter": False}], []),
    (["t", 5001], []),
])
def test_une_demande_en_attente_tombe(entre, envoye):
    assert jouer(etat("on"), SUIS_MOI, entre, etat("off"), etat("off"))["envois"] == [ROUTE_OFF, *envoye]


@node
def test_un_arret_de_david_pose_pendant_l_attente_la_fait_tomber():
    """« stop » dit, ou STOP de la télécommande, entre le clic et le `follow on`."""
    assert jouer(etat("on"), SUIS_MOI, etat("off", arret=True), etat("off"))["envois"] == [ROUTE_OFF]
    # Arrêté AVANT le clic : « Suis-moi » est le nouveau départ voulu.
    assert jouer(etat("off", arret=True), SUIS_MOI, etat("off", arret=True))["envois"] == [ROUTE_OFF, ON]


@node
def test_sans_la_main_rien_ne_part():
    assert jouer(["poser", {"isWriter": False}], etat("off"), SUIS_MOI, etat("off"))["envois"] == []


# ---------------------------------------------------------------- flèches (§2)
def _marche(dx, dy, allure):
    return ["sim/partenaire_cmd", {"dx": dx, "dy": dy, "repere": "didier", "allure": allure}]


@node
def test_fleches_vues_de_didier_deux_allures():
    r = jouer(["keydown", "ArrowUp"], ["keydown", "Shift", {"shiftKey": True}], ["tic"],
              ["keydown", "ArrowLeft", {"shiftKey": True}], ["keyup", "Shift"], ["tic"], ["keyup", "ArrowUp"],
              ["keyup", "ArrowLeft"], ["tic"])
    envois = [e for e in r["envois"] if e != "preventDefault"]
    assert envois == [_marche(1, 0, "lente"), _marche(1, 0, "normale"), _marche(1, 1, "normale"),
                      _marche(1, 1, "lente"), _marche(0, 1, "lente")]
    for _topic, valeur in envois:                        # ce que lit partenaire_sim_node
        assert partenaire.lire_options(json.dumps(valeur)) == ("didier", valeur["allure"])


# ---------------------------------------------------------------- Entrée, Échap (§4)
@node
def test_entree_va_au_champ_echap_en_sort_puis_stop():
    assert jouer(["keydown", "Enter"])["envois"] == ["preventDefault", ["onglet", "jouer"], ["focus", "scene-texte"]]
    assert jouer(["keydown", "Enter", {"champ": True}])["envois"] == []          # le formulaire l'envoie
    assert jouer(["keydown", "Escape", {"champ": True}])["envois"] == [["blur", "champ"]]
    assert jouer(["keydown", "Escape"])["envois"] == ["scene_stop"]
    # Échap gardé enfoncé dans le champ : la répétition du clavier n'est pas un STOP.
    assert jouer(["keydown", "Escape", {"champ": True}], ["keydown", "Escape", {"repeat": True}])["envois"] == [
        ["blur", "champ"]]


@node
@pytest.mark.parametrize("plus", [{"ctrlKey": True}, {"altKey": True}, {"metaKey": True}, {"isComposing": True}])
@pytest.mark.parametrize("touche", ["Enter", "Escape", "ArrowLeft"])
@pytest.mark.parametrize("champ", [False, True])
def test_aucun_raccourci_avec_un_modificateur_ni_pendant_un_accent(touche, plus, champ):
    assert jouer(["keydown", touche, {**plus, "champ": champ}])["envois"] == []


@node
@pytest.mark.parametrize("touche", ["Enter", "Escape", "ArrowUp"])
def test_le_clavier_ne_fait_rien_hors_repetition(touche):
    """Le vrai robot : la page y est la même, le clavier n'y commande rien."""
    assert jouer(["poser", {"rehearsal": False}], ["keydown", touche])["envois"] == []


def test_le_bouton_dit_dire_et_les_touches_sont_rappelees():
    html = (STATIC / "scene.html").read_text(encoding="utf-8")
    assert re.findall(r'<form id="scene-form-texte".*?<button type="submit">(.*?)</button>', html, re.S) == ["Dire"]
    assert re.findall(r'<p class="scene-touches([^>]*)>(.*?)</p>', html) == [
        (' scene-repetition" data-onglet="jouer" hidden', "Entrée : écrire · Échap : sortir du champ, puis STOP · "
         "Flèches : marcher (vu de Didier) · Maj : plus vite")]
    # « Suis-moi » : dans le bloc de la route, masqué hors répétition.
    bloc = html[html.index('<div class="jeu-route scene-repetition" hidden>'):html.index('<div class="jeu-commandes">')]
    assert re.findall(r'<button id="([^"]+)" type="button"', bloc) == ["suis-moi"]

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
const vueJouee = { principale: null, bouton: null };
const document = { createElement: el, querySelector: (s) => (s === ".scene-tuile.principale" ? vueJouee.principale
                     : s.startsWith("#exterieur-vues") ? vueJouee.bouton : $(s)),
                   querySelectorAll: (s) => (s === ".jeu-bouton" ? [$(".jeu-stop"), $(".jeu-go")] : []),
                   addEventListener(type, f) { clavier[type].push(f); }, visibilityState: "visible" };
const window = { addEventListener() {} };
const state = { isWriter: true, attenteAck: {}, rehearsal: true };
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
const boutons = [];
const infos = [];
for (const [quoi, arg, plus] of ETAPES) {
  if (quoi === "t") { maintenant = arg; }
  else if (quoi === "poser") { Object.assign(state, arg); }
  else if (quoi === "vue") { vueJouee.principale = { dataset: { vue: arg } }; vueJouee.bouton = { dataset: { cam: plus } }; }
  else if (quoi === "clic") { $(arg).click(); }
  else if (quoi === "state") {          // un message du pont, par le crochet de la page
    const topics = {};
    for (const [nom, valeur] of Object.entries(arg)) {
      if (valeur !== null) { topics[nom] = { msg: valeur, age_s: plus === undefined ? 0.1 : plus }; }
    }
    liaison.surEtat({ topics: topics, jeu_paire: null });
    boutons.push([$("suis-moi").classList.has("en-cours"), $("suis-moi").textContent]);
    infos.push($("suivi-info").textContent);
  }
  else if (quoi === "tic") { if (minuterie) { minuterie(); } }
  else {                                // keydown / keyup
    const ev = Object.assign({ key: arg, target: el("page"), shiftKey: false, ctrlKey: false, altKey: false,
                               metaKey: false, isComposing: false, repeat: false,
                               preventDefault() { envois.push("preventDefault"); } }, plus || {});
    if (ev.champ === true) { ev.target = Object.assign(el("champ", "INPUT"), { type: "text" }); }
    else if (ev.champ) { ev.target = Object.assign(el("champ", ev.champ[0]), ev.champ[1]); }
    clavier[quoi].forEach((f) => f(ev));
  }
}
console.log(JSON.stringify({ envois: envois, boutons: boutons, infos: infos }));
"""


def jouer(*etapes):
    scripts = "".join((STATIC / nom).read_text(encoding="utf-8") for nom in ("scene.js", "scene_jeu.js", "scene_partenaire.js"))
    script = HARNAIS + scripts.replace('"use strict";', "") + "\nconst ETAPES = " + json.dumps(etapes) + ";\n" + JOUER
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


SUIS_MOI = ["clic", "suis-moi"]
FOCUS_RENDU, ROUTE_OFF, ON, OFF = ["blur", "suis-moi"], ["route", "off"], ["follow", "on"], ["follow", "off"]
DEMANDE, ARRET = [FOCUS_RENDU, ROUTE_OFF, ON], [FOCUS_RENDU, OFF]     # ce qu'envoie un clic


def etat(suivi, route="off"):
    return ["state", {"route_state": route, "follow_state": suivi, "rehearsal/state": {"seance": "en_cours"}}]


# ---------------------------------------------------------------- « Suis-moi » (§3)
@node
@pytest.mark.parametrize("route", ["on", "goto", "off", "arrived", None])
@pytest.mark.parametrize("suivi", ["off", None])
def test_le_clic_coupe_la_route_et_demande_le_suivi_aussitot(suivi, route):
    """L'attente de la route coupée est dans person_follower : la page ne retient aucune demande."""
    assert jouer(etat(suivi, route), SUIS_MOI)["envois"] == DEMANDE


@node
@pytest.mark.parametrize("entre", [[], [["clic", ".jeu-stop"]], [["keydown", "Escape"]], [["t", 5001]]])
def test_apres_le_clic_plus_rien_ne_part_tout_seul(entre):
    """STOP perdu (relecture du 29/12) : un `follow on` retenu par la page partait APRÈS l'arrêt."""
    r = jouer(etat("off", "on"), SUIS_MOI, *entre, etat("off"), etat("off", "arrived"), etat("attente"))
    assert [e for e in r["envois"] if e != "scene_stop"] == DEMANDE


@node
def test_le_bouton_montre_l_etat_publie_jamais_le_clic():
    r = jouer(etat("off"), SUIS_MOI, etat("off"), etat("attente"), etat("on"), etat("off"), etat(None))
    assert r["boutons"] == [[False, "Suis-moi"], [False, "Suis-moi"], [False, "Suis-moi (attente)"],
                            [True, "Suis-moi"], [False, "Suis-moi"], [False, "Suis-moi"]]


@node
def test_le_texte_a_cote_du_bouton_est_celui_de_person_follower():
    def avec(texte):
        return ["state", {"follow_state": "on", "follow_info": texte}]
    r = jouer(avec("il se tourne vers toi"), avec("suivi coupé : STOP de la console"), avec(""), avec(None))
    assert r["infos"] == ["il se tourne vers toi", "suivi coupé : STOP de la console", "", ""]
    html = (STATIC / "scene.html").read_text(encoding="utf-8")
    assert re.search(r'Suis-moi</button>\s*<span id="suivi-info"', html)


@node
def test_un_suiveur_muet_n_est_plus_montre_en_marche():
    """T236 : mort, son dernier « on » restait vert."""
    from theatre_contrats import suivi
    source = (STATIC / "scene_jeu.js").read_text(encoding="utf-8")
    assert float(re.search(r"const SUIVEUR_MUET_S = ([0-9.]+);", source)[1]) == suivi.PEREMPTION_S == 3.0
    r = jouer(etat("on") + [3.0], etat("on") + [3.1])
    assert r["boutons"] == [[True, "Suis-moi"], [False, "Suis-moi"]]
    assert r["infos"] == ["", "le suiveur ne répond plus"]
    # Son clic l'arrête : un « on » resterait dans sa file et partirait au dégel (relecture du 31/12).
    for dernier in ("on", "off", "attente"):
        assert jouer(etat(dernier) + [3.1], SUIS_MOI, SUIS_MOI)["envois"] == ARRET + ARRET
    assert jouer(etat("on") + [3.1], etat("off"), SUIS_MOI)["envois"] == DEMANDE      # revenu


@node
def test_rappuye_il_s_arrete():
    assert jouer(etat("on"), SUIS_MOI)["envois"] == ARRET
    assert jouer(etat("attente"), SUIS_MOI)["envois"] == ARRET
    # Second clic avant que l'état ne soit relu (2 s) : c'est un arrêt, jamais un second départ.
    assert jouer(etat("off"), SUIS_MOI, SUIS_MOI)["envois"] == DEMANDE + ARRET
    # Un state d'AVANT l'effet du clic dit encore « off » : recliquer arrête quand même.
    assert jouer(etat("off"), SUIS_MOI, ["t", 2900], etat("off"), SUIS_MOI)["envois"] == DEMANDE + ARRET
    # Toujours « off » 3 s après : demande refusée ou tombée, le clic suivant en est une nouvelle.
    assert jouer(etat("off"), SUIS_MOI, ["t", 3000], etat("off"), SUIS_MOI)["envois"] == DEMANDE + DEMANDE
    # Arrêté par un clic : le clic d'après redemande, sans attendre 3 s.
    assert jouer(etat("off"), SUIS_MOI, SUIS_MOI, etat("off"), SUIS_MOI)["envois"] == DEMANDE + ARRET + DEMANDE


@node
def test_sans_la_main_rien_ne_part():
    assert jouer(["poser", {"isWriter": False}], etat("off"), SUIS_MOI, etat("off"))["envois"] == [FOCUS_RENDU]


@node
def test_sans_la_main_le_stop_part():
    assert jouer(["poser", {"isWriter": False}], ["keydown", "Escape"])["envois"] == ["scene_stop"]


# ---------------------------------------------------------------- flèches (§2)
def _marche(dx, dy, allure, repere="didier", angle=0):
    return ["sim/partenaire_cmd", {"dx": dx, "dy": dy, "repere": repere, "angle": angle, "allure": allure}]


@node
@pytest.mark.parametrize("principale, vue, repere, angle", [
    ("exterieur", "large", "didier", -2.9275), ("exterieur", "face", "didier", 3.14159),
    ("exterieur", "dos", "didier", 0), ("exterieur", "gauche", "didier", -1.5708),
    ("exterieur", "public", "monde", 1.0561), ("camera", "large", "didier", 0), ("visage", "large", "didier", -2.9275)])
def test_les_fleches_suivent_l_image_affichee(principale, vue, repere, angle):
    r = jouer(["vue", principale, vue], ["keydown", "ArrowUp"])
    assert r["envois"][1:] == [_marche(1, 0, "lente", repere, angle)]


def test_les_angles_des_vues_sont_ceux_des_cameras():
    """La page recopie l'orientation des caméras : une caméra déplacée sans elle inverserait les flèches."""
    js = (STATIC / "scene_partenaire.js").read_text(encoding="utf-8")
    table = dict(re.findall(r"(\w+): (-?[\d.]+)", js[js.index("PARTENAIRE_ANGLES_VUES = {"):].split("}")[0]))
    paquets = STATIC.parent.parent
    urdf = (paquets / "didier_description/urdf/dadou_robot_gz.urdf.xacro").read_text(encoding="utf-8")
    vraies = dict(re.findall(r'vue_exterieure nom="(\w+)" pose="[^"]* (\S+)"', urdf))
    for nom, lien in (("dos", "chase"), ("face", "face")):
        vraies[nom] = re.search(lien + r'_camera_joint" type.*?rpy="\S+ \S+ (\S+)"', urdf, re.S).group(1)
    monde = (paquets / "didier_sim/worlds/nantes.sdf").read_text(encoding="utf-8")
    vraies["public"] = re.search(r'name="camera_public"><static>true</static><pose>[^<]* (\S+)</pose>', monde).group(1)
    assert {k: float(v) for k, v in table.items()} == {k: float(v) for k, v in vraies.items()}


@node
def test_fleches_deux_allures():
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
@pytest.mark.parametrize("champ, envoye", [
    (["INPUT", {"type": "text"}], [["blur", "champ"]]),
    (["INPUT", {"type": "search"}], [["blur", "champ"]]),
    (["INPUT", {"type": "number"}], [["blur", "champ"]]),
    (["TEXTAREA", {}], [["blur", "champ"]]),
    (["DIV", {"isContentEditable": True}], [["blur", "champ"]]),
    (["INPUT", {"type": "range"}], ["scene_stop"]),         # le curseur de vitesse garde le focus
    (["INPUT", {"type": "checkbox"}], ["scene_stop"]),
    (["INPUT", {"type": "file"}], ["scene_stop"]),
    (["SELECT", {}], ["scene_stop"]),
    (["BUTTON", {"type": "button"}], ["scene_stop"]),
])
def test_echap_ne_sort_que_d_un_champ_de_texte_ailleurs_c_est_stop(champ, envoye):
    assert jouer(["keydown", "Escape", {"champ": champ}])["envois"] == envoye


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
         "Flèches : marcher (dans l'image) · Maj : plus vite")]
    # « Suis-moi » : dans le bloc de la route, masqué hors répétition.
    bloc = html[html.index('<div class="jeu-route scene-repetition" hidden>'):html.index('<div class="jeu-commandes">')]
    assert re.findall(r'<button id="([^"]+)" type="button"', bloc) == ["suis-moi"]

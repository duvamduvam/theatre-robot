"""T284 : quand Didier jette plusieurs phrases de suite, le badge de la conversation le dit (vrai script, node)."""
import json
import pathlib
import shutil
import subprocess

import pytest

from didier_web import web_protocol

SCENE = pathlib.Path(web_protocol.__file__).parent.parent / "static" / "scene.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent : script de la page non joué")
def test_le_badge_dit_que_didier_ne_comprend_pas():
    source = SCENE.read_text(encoding="utf-8")
    debut = source.index("const LIBELLE_ETAT_CHAT")
    libelles = source[debut:source.index("};", debut) + 2]
    fonctions = source[source.index("function majBadgeEtat"):source.index("function afficherEtatScene")]
    js = """
const badge = {}; const $ = () => badge; const vus = [];
%s
%s
function voir(chat) { majBadgeChat(chat); vus.push([badge.textContent, badge.className]); }
const jete = (n) => compterJetes({verdict: "jeté : rien de compréhensible", jetes_de_suite: n});
jete(2); voir("listening");
jete(3); voir("listening"); voir("off"); voir(null);
compterJetes({verdict: "jeté (arrêt d'urgence ou panne de scène)", jetes_de_suite: null}); voir("thinking");
compterJetes({verdict: "gardé", jetes_de_suite: null}); voir("listening");
console.log(JSON.stringify(vus));
""" % (libelles, fonctions)
    sortie = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30, check=True)
    alerte = ["ne te comprend pas (3 phrases) : voir Audio", "badge badge-alerte"]
    assert json.loads(sortie.stdout) == [
        ["écoute", "badge badge-on"], alerte, ["off", "badge badge-off"], ["", "badge badge-off"],
        alerte, ["écoute", "badge badge-on"]]

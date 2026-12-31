"""T296 : une séquence jouée jusqu'au bout propose elle-même la validation de ses roues ; rien ne part sans le clic
de David. Le vrai scene_editeur.js joué par node, avec le harnais de test_accuse_stop. Valeurs GRAVÉES."""
import json
import subprocess

from test_accuse_stop import HARNAIS, STATIC, node

PAGE = """
function noeud(balise) {
  const ecoutes = [];
  return { balise, textContent: "", hidden: false, disabled: false, children: [],
           append(...e) { this.children.push(...e); }, addEventListener(t, f) { ecoutes.push(f); },
           cliquer() { ecoutes.forEach((f) => f()); } };
}
document.createElement = noeud;
$("roues-lignes").appendChild = (e) => { $("roues-lignes").children.push(e); };
$("scene-roues").hidden = true;
$("scene-editeur").hidden = true;
const minuteries = [];
globalThis.setTimeout = (f) => minuteries.push(f);
globalThis.clearTimeout = () => {};
function urlHttp(chemin) { return chemin; }
let servi = [];
globalThis.fetch = async () => ({ ok: true, json: async () => servi });
const element = (name, rejeu, roues) => ({ name, rejeu, roues });
const ligne = (i) => $("roues-lignes").children[i].children;
const voir = () => [$("scene-roues").hidden, $("roues-lignes").children.map((l) => [l.children[0].textContent,
                    l.children[1].hidden, l.children[1].disabled])];
const verdict = async (name, code, id) => {
  surVerdictPorte({ kind: "sequence", name, code, id, ok: true, detail: [] });
  await new Promise((f) => setImmediate(f));
};
state.validationSim = true;
"""


def jouer(etapes):
    script = HARNAIS + PAGE + (STATIC / "scene_editeur.js").read_text(encoding="utf-8") + \
        "\n(async () => {\nconst vus = [];\n" + etapes + \
        "\nconsole.log(JSON.stringify({ vus, envois: envois.map((e) => [e.type, e.name]) }));\n})();"
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert sortie.returncode == 0, sortie.stderr
    return json.loads(sortie.stdout)


@node
def test_proposee_a_la_fin_rien_ne_part_sans_le_clic_puis_validee():
    r = jouer("""
      servi = [element("bugs-joues/danse_x", "a_jour", "a_faire"), element("bugs-joues/tic", "a_jour", "a_faire")];
      await verdict("bugs-joues/danse_x", "tamponnee"); await verdict("bugs-joues/danse_x", "deja_tamponnee");
      await verdict("bugs-joues/tic", "tamponnee"); vus.push(voir(), envois.length);
      ligne(0)[1].cliquer(); const id = envois[0].id;
      await verdict("bugs-joues/danse_x", "roues_validees", id); vus.push(voir());
    """)
    assert r["vus"] == [
        [False, [["danse x : jouée jusqu'au bout. ", False, False], ["tic : jouée jusqu'au bout. ", False, False]]], 0,
        [False, [["danse x : roues validées pour le robot.", True, False],
                 ["tic : jouée jusqu'au bout. ", False, False]]]]
    assert r["envois"] == [["valider_roues", "bugs-joues/danse_x"]]


@node
def test_jamais_proposee_si_coupee_deja_validee_ou_hors_sim_ni_cliquable_en_lecture_seule():
    r = jouer("""
      servi = [element("a/coupee", "a_faire", "a_faire"), element("a/faite", "a_jour", "a_jour"),
               element("a/vue", "a_jour", "a_faire")];
      await verdict("a/coupee", "interrompue"); await verdict("a/faite", "deja_tamponnee");
      await verdict("a/coupee", "tamponnee"); await verdict("a/effacee", "tamponnee");
      state.validationSim = false; await verdict("a/vue", "tamponnee"); vus.push(voir());
      state.validationSim = true; state.isWriter = false; await verdict("a/vue", "tamponnee");
      ligne(0)[1].cliquer(); vus.push(voir());
    """)
    assert r["vus"] == [[True, []], [False, [["vue : jouée jusqu'au bout. ", False, True]]]]
    assert r["envois"] == []


@node
def test_un_refus_ou_un_silence_se_dit_et_le_bouton_reste():
    r = jouer("""
      servi = [element("a/vue", "a_jour", "a_faire")];
      await verdict("a/vue", "tamponnee"); ligne(0)[1].cliquer();
      await verdict("a/vue", "non_rejouee", envois[0].id); vus.push(voir()[1]);
      ligne(0)[1].cliquer(); minuteries.at(-1)(); vus.push(voir()[1]);
    """)
    assert r["vus"] == [[["vue : pas validée (non_rejouee). ", False, False]],
                        [["a/vue : pas de réponse de la porte sim (5 s)", False, False]]]

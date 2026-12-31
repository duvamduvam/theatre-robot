"""T296 : une séquence jouée jusqu'au bout propose elle-même la validation de ses roues ; rien ne part sans le clic
de David. Le vrai scene_editeur.js joué par node, avec le harnais de test_accuse_stop. Valeurs GRAVÉES."""
import json
import os
import re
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
const attendre = (ms) => { maintenant += ms; };
const cliquer = (i) => { attendre(1000); ligne(i)[1].cliquer(); };
function urlHttp(chemin) { return chemin; }
let servi = [];
globalThis.fetch = async () => ({ ok: true, json: async () => servi });
const element = (name, rejeu, roues) => ({ name, rejeu, roues });
const ligne = (i) => $("roues-lignes").children[i].children;
const voir = () => [$("scene-roues").hidden, $("roues-lignes").children.map((l) => [l.children[0].textContent,
                    l.children[1].hidden, l.children[1].disabled])];
const verdict = async (name, code, id, empreinte = code.endsWith("tamponnee") ? "v1" : undefined,
                       avertissements) => {
  surVerdictPorte({ kind: "sequence", name, code, id, ok: true, detail: [], empreinte, avertissements });
  await new Promise((f) => setImmediate(f));
};
state.validationSim = true;
"""


def jouer(etapes):
    script = HARNAIS + PAGE + (STATIC / "scene_editeur.js").read_text(encoding="utf-8") + \
        "\n(async () => {\nconst vus = [];\n" + etapes + \
        "\nconsole.log(JSON.stringify({ vus, envois: envois.map((e) => [e.type, e.name, e.empreinte]) }));\n})();"
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False,
                            env={**os.environ, "TZ": "UTC"})
    assert sortie.returncode == 0, sortie.stderr
    return json.loads(sortie.stdout)


@node
def test_proposee_a_la_fin_rien_ne_part_sans_le_clic_puis_validee():
    r = jouer("""
      servi = [element("bugs-joues/danse_x", "a_jour", "a_faire"), element("bugs-joues/tic", "a_jour", "a_faire")];
      await verdict("bugs-joues/danse_x", "tamponnee"); await verdict("bugs-joues/danse_x", "deja_tamponnee");
      await verdict("bugs-joues/tic", "tamponnee"); vus.push(voir(), envois.length);
      cliquer(0); const id = envois[0].id;
      await verdict("bugs-joues/danse_x", "roues_validees", id); vus.push(voir());
    """)
    assert r["vus"] == [
        [False, [["danse x : jouée jusqu'au bout à 00:00. ", False, False], ["tic : jouée jusqu'au bout à 00:00. ", False, False]]], 0,
        [False, [["danse x : roues validées pour le robot. ", True, False],
                 ["tic : jouée jusqu'au bout à 00:00. ", False, False]]]]
    assert r["envois"] == [["valider_roues", "bugs-joues/danse_x", "v1"]]


@node
def test_jamais_proposee_si_coupee_deja_validee_ou_hors_sim_ni_cliquable_en_lecture_seule():
    r = jouer("""
      servi = [element("a/coupee", "a_faire", "a_faire"), element("a/faite", "a_jour", "a_jour"),
               element("a/vue", "a_jour", "a_faire")];
      await verdict("a/coupee", "interrompue"); await verdict("a/faite", "deja_tamponnee");
      await verdict("a/coupee", "tamponnee"); await verdict("a/effacee", "tamponnee");
      state.validationSim = false; await verdict("a/vue", "tamponnee"); vus.push(voir());
      state.validationSim = true; state.isWriter = false; await verdict("a/vue", "tamponnee");
      cliquer(0); vus.push(voir());
    """)
    assert r["vus"] == [[True, []], [False, [["vue : jouée jusqu'au bout à 00:00. ", False, True]]]]
    assert r["envois"] == []


@node
def test_un_recul_jamais_vu_est_dit_avant_le_clic_et_le_reste_jusqu_au_bout():
    """T305 : le corps sûr a retenu le recul en sim ; David ne valide pas sans le savoir."""
    r = jouer("""
      servi = [element("a/recul", "a_jour", "a_faire")];
      await verdict("a/recul", "tamponnee", undefined, "v1", ["recul_jamais_vu"]); vus.push(voir()[1][0][0]);
      cliquer(0); minuteries.at(-1)(); vus.push(voir()[1][0][0]);
      cliquer(0); await verdict("a/recul", "roues_validees", envois[1].id, undefined, ["recul_jamais_vu"]); vus.push(voir()[1][0][0]);
      await verdict("a/recul", "tamponnee", undefined, "v2"); vus.push(voir()[1][0][0]);
    """)
    alerte = "\n⚠️ RECUL JAMAIS VU en sim : le corps sûr l'a retenu (arrière non vu) "
    assert r["vus"] == ["recul : jouée jusqu'au bout à 00:00." + alerte, "a/recul : pas de réponse de la porte sim (5 s)" + alerte,
                        "recul : roues validées pour le robot." + alerte, "recul : NOUVELLE VERSION, jouée jusqu'au bout à 00:00. "]


@node
def test_un_refus_ou_un_silence_se_dit_et_le_bouton_reste():
    r = jouer("""
      servi = [element("a/vue", "a_jour", "a_faire")];
      await verdict("a/vue", "tamponnee"); cliquer(0);
      await verdict("a/vue", "non_rejouee", envois[0].id); vus.push(voir()[1]);
      cliquer(0); minuteries.at(-1)(); vus.push(voir()[1]);
      cliquer(0); surReponseEditeur({ type: "err", reason: "écriture non détenue" }); vus.push(voir()[1]);
    """)
    assert r["vus"] == [[["vue : pas validée (non_rejouee). ", False, False]],
                        [["a/vue : pas de réponse de la porte sim (5 s) ", False, False]],
                        [["refusé par le pont : écriture non détenue ", False, False]]]


@node
def test_le_bouton_qui_vient_d_apparaitre_ne_prend_pas_un_clic_et_la_version_part_avec_la_demande():
    r = jouer("""
      servi = [element("a/vue", "a_jour", "a_faire")];
      await verdict("a/vue", "tamponnee"); attendre(999); ligne(0)[1].cliquer(); vus.push(envois.length);
      attendre(1); ligne(0)[1].cliquer(); vus.push(envois.length);
      await verdict("a/vue", "tamponnee", undefined, "v2"); ligne(0)[1].cliquer(); vus.push(envois.length);
      cliquer(0);
      await verdict("a/sans_version", "tamponnee", undefined, null);
    """)
    assert r["vus"] == [0, 1, 1]
    assert r["envois"] == [["valider_roues", "a/vue", "v1"], ["valider_roues", "a/vue", "v2"]]


@node
def test_un_double_clic_ne_valide_pas_la_voisine_quand_les_lignes_bougent():
    r = jouer("""
      servi = [element("a/une", "a_jour", "a_faire"), element("a/deux", "a_jour", "a_faire")];
      await verdict("a/une", "tamponnee"); await verdict("a/deux", "tamponnee"); cliquer(0); attendre(5000);
      await verdict("a/une", "roues_validees", envois[0].id);
      attendre(999); ligne(1)[1].cliquer(); vus.push(envois.length);
      attendre(1); ligne(1)[1].cliquer(); vus.push(envois.length);
    """)
    assert r["vus"] == [1, 2]
    assert r["envois"] == [["valider_roues", "a/une", "v1"], ["valider_roues", "a/deux", "v1"]]


@node
def test_une_autre_version_jouee_se_dit():
    r = jouer("""
      servi = [element("a/vue", "a_jour", "a_faire")];
      await verdict("a/vue", "tamponnee"); attendre(120000);
      await verdict("a/vue", "tamponnee", undefined, "v2"); vus.push(ligne(0)[0].textContent);
      await verdict("a/vue", "deja_tamponnee", undefined, "v2"); vus.push(ligne(0)[0].textContent);
      await verdict("a/vue", "roues_validees"); await verdict("a/vue", "tamponnee", undefined, "v2");
      vus.push(ligne(0)[0].textContent);
    """)
    nouvelle = "vue : NOUVELLE VERSION, jouée jusqu'au bout à 00:02. "
    assert r["vus"] == [nouvelle, nouvelle, "vue : jouée jusqu'au bout à 00:02. "]


@node
def test_seul_le_verdict_de_sa_demande_compte_et_une_lecture_en_retard_ne_repropose_rien():
    r = jouer("""
      servi = [element("a/vue", "a_jour", "a_faire")];
      await verdict("a/vue", "tamponnee"); cliquer(0);
      await verdict("a/vue", "avis_note", "autre"); vus.push(voir()[1]);
      let rendre; globalThis.fetch = () => new Promise((f) => { rendre = () => f({ ok: true, json: async () => servi }); });
      await verdict("a/vue", "deja_tamponnee");
      await verdict("a/vue", "roues_validees", envois[0].id);
      rendre(); await new Promise((f) => setImmediate(f)); vus.push(voir()[1]);
    """)
    assert r["vus"] == [[["vue : jouée jusqu'au bout à 00:00. ", False, False]],
                        [["vue : roues validées pour le robot. ", True, False]]]


def test_le_groupe_est_le_dernier_de_la_colonne_rien_ne_bouge_a_son_apparition():
    page = (STATIC / "scene.html").read_text(encoding="utf-8")
    colonne = page[page.index('class="scene-rail-corps"'):page.index("</details>", page.index('class="scene-rail-corps"'))]
    groupes = re.findall(r'<div id="([^"]*)" class="scene-groupe[ "]', colonne)
    assert groupes[-3:] == ["scene-bugs", "scene-danses", "scene-roues"]

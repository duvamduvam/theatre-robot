"""Avis de David sur les bugs joués (lot B2 bis, 25/12) : ce que GET /api/bugs-joues en dit, et le panneau de la
page scène — le vrai scene_led.js joué par node, avec le harnais de test_accuse_stop. Valeurs GRAVÉES."""
import json
import pathlib
import shutil
import subprocess

from didier_web import lecture_donnees
from test_accuse_stop import HARNAIS, STATIC, node
from theatre_contrats import bugs_joues, donnees

DATA = pathlib.Path(__file__).resolve().parents[3] / "data"

PAGE = """
function noeud(balise) {
  const ecoutes = [];
  return { balise: balise, className: "", textContent: "", title: "", hidden: false, disabled: false, readOnly: false,
           value: "", dataset: {}, children: [], appendChild(e) { this.children.push(e); },
           addEventListener(type, f) { ecoutes.push(f); }, cliquer() { ecoutes.forEach((f) => f()); } };
}
document.createElement = noeud;
$("groupe-bugs").appendChild = (e) => { $("groupe-bugs").children.push(e); };
const liaison = {};
// Ce que scene.js appelle dans les autres fichiers de la page, sans rapport avec les bugs.
const majEditeurVisible = () => {}, majAudioVisible = majEditeurVisible, majBoutonRearmer = majEditeurVisible;
const majVuePrincipale = majEditeurVisible, surVerdictPorte = majEditeurVisible;
const erreurs = [];
logErreur = (m) => { erreurs.push(m); };
globalThis.requestAnimationFrame = () => 0;
function urlHttp(chemin) { return chemin; }
function nouvelIdEdition() { return "id-1"; }
function creerBoutonCatalogue(topic, id, libelle) { return Object.assign(noeud("button"), { textContent: libelle }); }
let servi = null;
globalThis.fetch = async () => ({ ok: true, json: async () => servi });
const bug = (id, avis) => ({ id: id, desc: "d", duree_s: 3, apres_protocole_camera: true, direction: null, avis: avis });
const page = (avis, erreur) => ({ acceptes: [bug("tic", avis), bug("coupure", null)], refuses: [], avis_erreur: erreur || null });
function voir(i) {
  const [btn, etat, note, saisie] = $("groupe-bugs").children[i].children;
  return [btn.textContent, etat.textContent, $("groupe-bugs").children[i].dataset.avis, note.value,
          saisie.hidden, note.readOnly, saisie.children.map((b) => b.disabled)];
}
const carte = (i) => $("groupe-bugs").children[i].children;
"""


def jouer(etapes, *autres):
    pages = [(STATIC / f).read_text(encoding="utf-8") for f in ("scene_led.js",) + autres]
    script = HARNAIS + PAGE + "\n".join(pages) + "\n(async () => {\nconst vus = [];\n" + etapes + \
        "\nconsole.log(JSON.stringify({ vus, envois, erreurs }));\n})();"
    sortie = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert sortie.returncode == 0, sortie.stderr
    return json.loads(sortie.stdout)


ACTIF, INERTE = [False, False, [False, False]], [False, True, [True, True]]


@node
def test_l_etat_vient_du_registre_et_la_note_du_bug_modifie_tombe():
    r = jouer("""
      state.validationSim = true;
      servi = page({ valeur: "a_refaire", note: "trop lent", empreinte: "E" });
      await installerBugs(); vus.push(voir(0), voir(1));
      carte(1)[2].value = "en cours de frappe";
      servi = page({ valeur: "garder", note: "", empreinte: "E" });
      await surVerdictBug({ kind: "sequence", name: "bugs-joues/tic", code: "avis_note" }); vus.push(voir(0), voir(1));
      servi = page(null);
      await surVerdictBug({ kind: "sequence", name: "essai/calme", code: "tamponnee" }); vus.push(voir(0));
      await surVerdictBug({ kind: "sequence", name: "bugs-joues/tic", code: "tamponnee" }); vus.push(voir(0));
    """)
    garder = ["Tic", "garder", "garder", ""] + ACTIF
    assert r["vus"] == [["Tic", "à refaire", "a_refaire", "trop lent"] + ACTIF,
                        ["Coupure", "pas encore vu", "", ""] + ACTIF, garder,
                        ["Coupure", "pas encore vu", "", "en cours de frappe"] + ACTIF,
                        garder,                                         # une autre séquence : rien n'est relu
                        ["Tic", "pas encore vu", "", ""] + ACTIF]
    assert r["erreurs"] == [] and r["envois"] == []


@node
def test_les_boutons_envoient_avis_bug_et_rien_en_lecture_seule():
    r = jouer("""
      state.validationSim = true; servi = page(null); await installerBugs();
      carte(0)[2].value = "  bras trop haut ";
      carte(0)[3].children[1].cliquer(); carte(1)[3].children[0].cliquer(); vus.push(voir(0));
      state.isWriter = false; majAvisBugs(); carte(0)[3].children[0].cliquer(); vus.push(voir(0));
      state.isWriter = true; state.validationSim = false; majAvisBugs(); vus.push(voir(0)[4]);
    """)
    assert r["envois"] == [
        {"type": "avis_bug", "id": "id-1", "name": "bugs-joues/tic", "avis": "a_refaire", "note": "bras trop haut"},
        {"type": "avis_bug", "id": "id-1", "name": "bugs-joues/coupure", "avis": "garder", "note": ""}]
    # L'état ne suit pas le clic ; vrai robot (validationSim faux) : boutons absents.
    assert r["vus"] == [["Tic", "pas encore vu", "", "  bras trop haut "] + ACTIF,
                        ["Tic", "pas encore vu", "", "  bras trop haut "] + INERTE, True]


@node
def test_un_avis_non_enregistre_ou_illisible_se_dit():
    r = jouer("""
      servi = page(null); await installerBugs();
      servi = page(null, "registre cassé");
      await surVerdictBug({ kind: "sequence", name: "bugs-joues/tic", code: "erreur_ecriture", detail: ["disque"] });
      vus.push(voir(0)[1]);
      servi = page(null); await surVerdictBug({ name: "bugs-joues/tic", code: "tamponnee" }); vus.push(voir(0)[1]);
    """)
    assert r["vus"] == ["avis illisible", "pas encore vu"]
    assert r["erreurs"] == ["avis sur bugs-joues/tic non enregistré : disque",
                            "avis sur les bugs illisibles : registre cassé"]


@node
def test_note_bornee_comme_au_contrat_et_page_branchee():
    """Vrais scene.js et scene_conversation.js : l'arrivée de la main met les boutons à jour, un verdict du flux
    validation_sim relit les avis."""
    r = jouer("""
      servi = page(null); await installerBugs(); vus.push(carte(0)[2].maxLength, voir(0)[4]);
      state.validationSim = true; liaison.surLiaison(); vus.push(voir(0)[4]);
      servi = page({ valeur: "garder", note: "", empreinte: "E" });
      liaison.surFeed({ topic: "validation_sim", msg: { name: "bugs-joues/tic", code: "avis_note" } });
      await new Promise((f) => setTimeout(f, 20)); vus.push(voir(0)[1]);
    """, "scene.js", "scene_conversation.js")
    assert r["vus"] == [bugs_joues.NOTE_MAX_CHARS, True, False, "garder"]
    assert bugs_joues.NOTE_MAX_CHARS == 120


def test_api_avis_de_la_version_courante_et_registre_illisible(tmp_path):
    shutil.copytree(DATA / "json", tmp_path / "json")
    sha = donnees.empreinte_contenu("sequence", "bugs-joues/tic", tmp_path)
    avis = {"valeur": "garder", "note": "drôle", "empreinte": sha}
    registre = tmp_path / "json" / "validations-sim.json"
    registre.write_text(json.dumps({"version": 1, "sequence": {
        "bugs-joues/tic": {"avis": avis}, "bugs-joues/coupure": {"avis": dict(avis, empreinte="ancienne")}}}))
    page = lecture_donnees.bugs_joues(tmp_path, "/absent")
    assert {b["id"]: b["avis"] for b in page["acceptes"] if b["avis"]} == {"tic": avis}
    assert len(page["acceptes"]) == 9 and page["avis_erreur"] is None
    registre.write_text("{")
    page = lecture_donnees.bugs_joues(tmp_path, "/absent")
    assert len(page["acceptes"]) == 9 and page["avis_erreur"].startswith("Expecting property name")


@node
def test_les_danses_vont_dans_l_onglet_choregraphies():
    r = jouer("""
      $("groupe-danses").appendChild = (e) => { $("groupe-danses").children.push(e); };
      servi = page(null); servi.acceptes.push({ ...bug("danse_reality", null), danse: true }); await installerBugs();
      vus.push($("groupe-bugs").children.map((c) => c.children[0].textContent),
               $("groupe-danses").children.map((c) => c.children[0].textContent));
    """)
    assert r["vus"] == [["Tic", "Coupure"], ["Reality"]]

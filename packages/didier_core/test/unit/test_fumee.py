"""Lot F — fumée nocturne : décision « due ? », pages, historique et purge (machines/sim/fumee_page.py).

Tout est hôte (ni ROS, ni Docker, ni Gazebo). Les valeurs attendues sont GRAVÉES dans les tests
(jamais recalculées avec la fonction testée). Le programme lui-même est testé dans
test_fumee_programme.py ; la preuve en sim est la fumée elle-même (docs/fumee/).
F3 (29/11) : fumee.sh et ses tests sont supprimés.
"""
import importlib.util
import json
import pathlib
import re
import subprocess
from datetime import datetime, timedelta, timezone

import pytest

# D6 : services de la sim et épreuves du plan gravés UNE fois (parc_sim.py).
from test.unit.parc_sim import CONTENEURS_SIM, IDS

# L1e-4c (11/11) : la fumée et les scripts de la sim vivent dans machines/sim/ du mono-dépôt.
SCRIPTS = pathlib.Path(__file__).resolve().parents[4] / "machines" / "sim"
FUMEE_PY = SCRIPTS / "fumee_page.py"

_spec = importlib.util.spec_from_file_location("fumee_page", FUMEE_PY)
fp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fp)

CET = timezone(timedelta(hours=1))
MAINTENANT = datetime(2026, 11, 10, 12, 0, tzinfo=CET)


def vert(sha="abc1234", jours_avant=2.0, essai=False):
    fin = MAINTENANT - timedelta(days=jours_avant)
    return {"id": "x", "sha": sha, "sha_complet": sha + "0" * 33, "verdict": "vert",
            "fin": fin.isoformat(), "essai": essai}


# --- decider : les cinq situations, valeurs gravées ----------------------------

def test_aucune_fumee_verte_est_due():
    due, raison, depuis = fp.decider(None, None, None, MAINTENANT)
    assert due is True
    assert raison == "aucune fumée verte connue"
    assert depuis == MAINTENANT


def test_main_inchangee_et_recente_n_est_pas_due():
    due, raison, depuis = fp.decider(vert(jours_avant=2), 0, None, MAINTENANT)
    assert (due, depuis) == (False, None)
    assert raison == "dernière fumée verte abc1234 = code de main, moins de 7 jours"


def test_un_commit_apres_la_verte_la_rend_due_depuis_ce_commit():
    commit = MAINTENANT - timedelta(hours=5)
    due, raison, depuis = fp.decider(vert(jours_avant=1), 3, commit, MAINTENANT)
    assert due is True
    assert raison == "3 commit(s) de code dans main depuis la dernière fumée verte (abc1234)"
    assert depuis == commit


def test_sept_jours_sans_fumee_la_rendent_due_meme_sans_commit():
    due, raison, depuis = fp.decider(vert(jours_avant=8), 0, None, MAINTENANT)
    assert due is True
    assert raison == "7 jours sans fumée verte (dernière : 2026-11-02)"
    assert depuis == datetime(2026, 11, 9, 12, 0, tzinfo=CET)


def test_la_frontiere_des_sept_jours():
    assert fp.decider(vert(jours_avant=7), 0, None, MAINTENANT)[0] is True      # 7 j pile : due
    assert fp.decider(vert(jours_avant=6.9), 0, None, MAINTENANT)[0] is False   # 6,9 j : pas due


def test_sha_inconnu_de_main_est_du_par_prudence():
    due, raison, _ = fp.decider(vert(), None, None, MAINTENANT)
    assert due is True
    assert raison == "le sha de la dernière fumée verte (abc1234) est inconnu de main"


def test_rappel_au_dela_de_deux_jours_seulement():
    assert fp.rappel_necessaire(MAINTENANT - timedelta(days=3), MAINTENANT) is True
    assert fp.rappel_necessaire(MAINTENANT - timedelta(days=1), MAINTENANT) is False
    assert fp.rappel_necessaire(MAINTENANT - timedelta(days=2), MAINTENANT) is False   # strictement plus de 2 j
    assert fp.rappel_necessaire(None, MAINTENANT) is False


def test_dernier_vert_ignore_les_rouges_et_les_essais():
    rouge = dict(vert("rouge11"), verdict="rouge", fin="2026-11-09T10:00:00+01:00")
    essai = dict(vert("essai22", essai=True), fin="2026-11-09T11:00:00+01:00")
    ancien = dict(vert("ancien3"), fin="2026-11-01T10:00:00+01:00")
    assert fp.dernier_vert([ancien, rouge, essai])["sha"] == "ancien3"
    assert fp.dernier_vert([rouge, essai]) is None
    assert fp.dernier_vert([]) is None


# --- compteurs et verdict ---------------------------------------------------------

def test_ordre_canonique_des_epreuves():
    assert [i for i, _ in fp.EPREUVES] == IDS


def test_completer_marque_non_lancees_les_suivantes():
    complet = fp.completer_epreuves([{"id": "image", "statut": "vert"}, {"id": "rtf", "statut": "rouge"}])
    assert [(e["id"], e["statut"]) for e in complet] == [
        (i, {"image": "vert", "rtf": "rouge"}.get(i, "non_lance")) for i in IDS]


# --- git : les commits de docs/fumee ne rendent pas une fumée due ------------------

def _git(depot, *args):
    return subprocess.run(["git", "-C", str(depot), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def depot(tmp_path):
    d = tmp_path / "depot"
    d.mkdir()
    _git(d, "init", "-q", "-b", "main")
    _git(d, "config", "user.email", "t@t")
    _git(d, "config", "user.name", "t")
    _git(d, "config", "commit.gpgsign", "false")
    return d


def _commit(depot, chemin, message):
    f = depot / chemin
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(message, encoding="utf-8")
    _git(depot, "add", "--", chemin)
    _git(depot, "commit", "-q", "-m", message)
    return _git(depot, "rev-parse", "HEAD")


def test_les_commits_de_docs_fumee_ne_comptent_pas(depot):
    sha_teste = _commit(depot, "packages/code.txt", "code 1")
    _commit(depot, "docs/fumee/2026-11-07.html", "page de la fumée")      # le commit de la fumée elle-même
    n, premier = fp.commits_apres_sha(str(depot), sha_teste)
    assert (n, premier) == (0, None)
    _commit(depot, "packages/code.txt", "code 2")
    _commit(depot, "docs/fumee/index.html", "index")
    _commit(depot, "deploy/autre.txt", "autre")
    n, premier = fp.commits_apres_sha(str(depot), sha_teste)
    assert n == 2
    assert isinstance(premier, datetime)


def test_sha_absent_du_depot_donne_none(depot):
    _commit(depot, "packages/code.txt", "code 1")
    assert fp.commits_apres_sha(str(depot), "0123456789abcdef0123456789abcdef01234567") == (None, None)


# --- Règle du 10/11 : chemins TESTÉS seulement, et un rouge n'est rejoué qu'une fois ------

def test_liste_des_chemins_testes_gravee():
    # L1e-4c : les conf/ legacy du robot et de la vision sont devenues machines/ (déjà listé).
    assert fp.CHEMINS_TESTES == (
        "packages/", "data/", "deploy/", "machines/",
        "legacy/dadou_robot_ros/json/", "legacy/dadou_robot_ros/medias/", "legacy/dadou_robot_ros/db/")
    assert fp.ROUGES_MAX_PAR_CODE == 2


@pytest.mark.parametrize("chemin,compte", [
    ("packages/didier_jeu/x.py", 1), ("data/x.json", 1), ("deploy/hosts", 1), ("machines/robot.yml", 1),
    ("machines/sim/fumee.sh", 1), ("machines/vision/v.yaml", 1), ("legacy/dadou_robot_ros/json/a.json", 1),
    ("legacy/dadou_robot_ros/medias/a.png", 1), ("legacy/dadou_robot_ros/db/a.db", 1),
    # L1e-4c : les anciennes conf/ de legacy ne sont plus des chemins testés.
    ("legacy/dadou_robot_ros/conf/scripts/fumee.sh", 0), ("legacy/dadou_vision_ros/conf/v.yaml", 0),
    # la doc, même dans legacy/, ne déclenche rien (vécu le 08/11 : 14 commits d'étude du torse)
    ("docs/etude-torse.md", 0), ("docs/chantiers.md", 0), ("README.md", 0),
    ("CLAUDE.md", 0), ("legacy/dadou_vision_ros/README.md", 0), ("docs/fumee/index.html", 0),
    ("packagesX/faux.py", 0),
])
def test_seul_un_commit_sur_un_chemin_teste_compte(depot, chemin, compte):
    sha_vert = _commit(depot, "packages/code.txt", "code 1")
    _commit(depot, chemin, "modif")
    n, premier = fp.commits_apres_sha(str(depot), sha_vert)
    assert n == compte
    assert (premier is None) == (compte == 0)


def test_sha_de_code_saute_les_commits_de_doc(depot):
    code = _commit(depot, "packages/code.txt", "code 1")
    _commit(depot, "docs/etude.md", "étude")
    doc2 = _commit(depot, "README.md", "readme")
    assert fp.sha_de_code(str(depot), doc2) == code
    assert fp.sha_de_code(str(depot), "main") == code
    autre = _commit(depot, "deploy/hosts", "hôtes")
    assert fp.sha_de_code(str(depot), "main") == autre


def test_sha_de_code_sans_aucun_commit_de_code_est_none(depot):
    _commit(depot, "docs/etude.md", "étude")
    assert fp.sha_de_code(str(depot), "main") is None


def test_un_rouge_est_due_pour_une_confirmation():
    commit = MAINTENANT - timedelta(hours=5)
    due, raison, depuis = fp.decider(vert(jours_avant=1), 3, commit, MAINTENANT,
                                     rouges_meme_code=1, sha_code="def5678" + "0" * 33)
    assert due is True
    assert raison == ("relance de confirmation du rouge sur le code def5678 ; "
                      "3 commit(s) de code dans main depuis la dernière fumée verte (abc1234)")
    assert depuis == commit


@pytest.mark.parametrize("rouges", [2, 3, 9])
def test_deux_rouges_sur_le_meme_code_bloquent(rouges):
    commit = MAINTENANT - timedelta(hours=5)
    due, raison, depuis = fp.decider(vert(jours_avant=1), 3, commit, MAINTENANT,
                                     rouges_meme_code=rouges, sha_code="def5678" + "0" * 33)
    assert due is False
    assert raison == ("bloquée : {} fumées rouges sur le code def5678, plus de relance tant qu'aucun "
                      "commit de code n'arrive (3 commit(s) de code dans main depuis la dernière "
                      "fumée verte (abc1234))").format(rouges)
    assert depuis == commit          # gardé : c'est lui qui fait partir le rappel « > 2 jours »


def test_le_blocage_l_emporte_aussi_sur_les_sept_jours_et_sans_verte():
    due, raison, depuis = fp.decider(vert(jours_avant=10), 0, None, MAINTENANT,
                                     rouges_meme_code=2, sha_code="def5678")
    assert (due, depuis) == (False, datetime(2026, 11, 7, 12, 0, tzinfo=CET))
    assert raison.startswith("bloquée : 2 fumées rouges sur le code def5678")
    due, raison, depuis = fp.decider(None, None, None, MAINTENANT, rouges_meme_code=2, sha_code="def5678")
    assert (due, depuis) == (False, MAINTENANT)
    due, _, _ = fp.decider(None, None, None, MAINTENANT, rouges_meme_code=1, sha_code="def5678")
    assert due is True


def test_rien_de_du_reste_pas_du_meme_avec_des_rouges():
    """Des rouges sans rien de dû (ex. vieux rouges d'un code devenu vert) : pas due, pas bloquée."""
    due, _, depuis = fp.decider(vert(jours_avant=1), 0, None, MAINTENANT, rouges_meme_code=5, sha_code="x")
    assert (due, depuis) == (False, None)


def _res(sha_complet, verdict, fin, essai=False):
    return {"sha": sha_complet[:7], "sha_complet": sha_complet, "verdict": verdict, "fin": fin, "essai": essai}


def test_rouges_sur_code_compte_par_sha_de_code(depot):
    """Un commit de doc après un rouge ne change pas le code : le rouge suivant est le même code."""
    a = _commit(depot, "packages/code.txt", "code A")
    b = _commit(depot, "packages/code.txt", "code B")
    c_doc = _commit(depot, "docs/etude.md", "doc après B")
    verte = _res(a, "vert", "2026-11-08T21:00:00+01:00")
    resultats = [_res(a, "rouge", "2026-11-08T20:00:00+01:00"),            # AVANT la verte : ignoré
                 verte,
                 _res(b, "rouge", "2026-11-08T23:00:00+01:00"),
                 _res(b, "rouge", "2026-11-08T23:30:00+01:00", essai=True),  # essai provoqué : ignoré
                 _res(c_doc, "rouge", "2026-11-09T00:00:00+01:00"),
                 _res("f" * 40, "rouge", "2026-11-09T01:00:00+01:00")]      # sha inconnu : ignoré
    assert fp.rouges_sur_code(str(depot), resultats, verte, b) == 2
    assert fp.rouges_sur_code(str(depot), resultats, verte, a) == 0
    assert fp.rouges_sur_code(str(depot), resultats, None, a) == 1         # sans verte : tout compte
    assert fp.rouges_sur_code(str(depot), resultats, verte, None) == 0


def _ecrire_resultat(depot, ident, res):
    """Une fumée passée = une ligne de docs/fumee/historique.jsonl (16/11 : plus de journaux/)."""
    fp.ajouter_historique(depot / "docs" / "fumee", dict(res, id=ident))


def _reecrire_fin_du_vert(depot, fin):
    """La verte du banc, relue dans l'historique, réécrite avec une autre fin (la dernière ligne
    d'un id gagne)."""
    res = next(r for r in fp.lire_resultats(depot / "docs" / "fumee") if r["verdict"] == "vert")
    fp.ajouter_historique(depot / "docs" / "fumee", dict(res, fin=fin))


def _due(depot, maintenant):
    return subprocess.run(["python3", str(FUMEE_PY), "due", "--sortie", str(depot / "docs" / "fumee"),
                           "--depot", str(depot), "--maintenant", maintenant.isoformat()],
                          capture_output=True, text=True)


def test_cli_due_ref_origin_main_voit_le_code_que_main_local_ignore(depot):
    """F2 (28/11) : la minuterie du programme décide sur origin/main (la révision qu'elle teste) ;
    la branche main LOCALE du checkout de David, jamais mise à jour hors de main, ne voyait rien."""
    ici = datetime.now().astimezone()
    a = _commit(depot, "packages/code.txt", "code A")
    _ecrire_resultat(depot, "2026-11-28-0100", _res(a, "vert", (ici - timedelta(hours=3)).isoformat()))
    _git(depot, "checkout", "-q", "-b", "travail")
    b = _commit(depot, "packages/code.txt", "code B")       # arrivé sur origin, pas dans main locale
    _git(depot, "update-ref", "refs/remotes/origin/main", b)
    _git(depot, "checkout", "-q", "main")
    sans = _due(depot, ici)
    assert sans.returncode == 1 and sans.stdout.startswith("pas_due\tdernière fumée verte {} = code de main".format(a[:7]))
    avec = subprocess.run(["python3", str(FUMEE_PY), "due", "--sortie", str(depot / "docs" / "fumee"), "--depot",
                           str(depot), "--ref", "origin/main", "--maintenant", ici.isoformat()],
                          capture_output=True, text=True)
    assert avec.returncode == 0 and avec.stdout.startswith("due\t1 commit(s) de code dans main depuis la dernière "
                                                           "fumée verte ({})".format(a[:7]))


def test_cli_due_rouge_puis_confirmation_puis_blocage_puis_nouveau_code(depot):
    """Le scénario du 08/11 rejoué : un rouge, UNE confirmation, puis silence jusqu'au code suivant."""
    ici = datetime.now().astimezone()          # les commits portent l'heure réelle
    a = _commit(depot, "packages/code.txt", "code A")
    _ecrire_resultat(depot, "2026-11-09-2100", _res(a, "vert", (ici - timedelta(hours=3)).isoformat()))
    b = _commit(depot, "packages/code.txt", "code B")
    p = _due(depot, ici)
    assert p.returncode == 0 and p.stdout.startswith("due\t1 commit(s) de code dans main")
    _ecrire_resultat(depot, "2026-11-09-2300", _res(b, "rouge", (ici - timedelta(hours=2)).isoformat()))
    p = _due(depot, ici)
    assert p.returncode == 0
    assert p.stdout.startswith("due\trelance de confirmation du rouge sur le code {} ; ".format(b[:7]))
    _commit(depot, "docs/etude.md", "doc")              # la doc ne débloque rien
    _ecrire_resultat(depot, "2026-11-09-2330", _res(b, "rouge", (ici - timedelta(hours=1)).isoformat()))
    p = _due(depot, ici)
    assert p.returncode == 1
    etat, raison, depuis, rappel = p.stdout.rstrip("\n").split("\t")
    assert etat == "bloquee" and raison.startswith("bloquée : 2 fumées rouges sur le code " + b[:7])
    assert depuis != "" and rappel == "non"
    assert _due(depot, ici + timedelta(days=3)).stdout.rstrip("\n").split("\t")[3] == "oui"
    _commit(depot, "packages/code.txt", "code C")       # nouveau code : de nouveau due
    p = _due(depot, ici)
    assert p.returncode == 0 and p.stdout.startswith("due\t2 commit(s) de code dans main")


def test_cli_doc_seule_apres_la_verte_n_est_pas_due(depot):
    ici = datetime.now().astimezone()
    a = _commit(depot, "packages/code.txt", "code A")
    _ecrire_resultat(depot, "2026-11-09-2100", _res(a, "vert", (ici - timedelta(hours=3)).isoformat()))
    for i in range(14):
        _commit(depot, "docs/etude-torse.md", "étude {}".format(i))
    p = _due(depot, ici)
    assert p.returncode == 1
    assert p.stdout == "pas_due\tdernière fumée verte {} = code de main, moins de 7 jours\t\tnon\n".format(a[:7])


# --- pages -------------------------------------------------------------------------

def resultat(epreuves, verdict="vert", **plus):
    base = {"version": 1, "id": "2026-11-07-2130", "sha": "9c937d0", "sha_complet": "9c937d0" + "0" * 33,
            "sale": False, "branche": "main", "mode": "force", "raison": "lancée à la main (force)",
            "debut": "2026-11-07T21:30:00+01:00", "fin": "2026-11-07T22:10:00+01:00", "duree_s": 2400,
            "rtf": 0.97, "rtf_min": 0.8, "charge_1min": 1.7, "nb_coeurs": 32, "essai": False,
            "image_reconstruite": False, "notes": [], "epreuves": epreuves, "verdict": verdict,
            "bloquant": None, "page": "2026-11-07.html"}
    base.update(plus)
    return base


def test_page_verte_porte_sha_rtf_et_verifications():
    tout = [{"id": "image", "statut": "vert", "detail": "inchangée"},
            {"id": "demarrage", "statut": "vert"},
            {"id": "rtf", "statut": "vert", "obtenu": "0.97"},
            {"id": "namespace", "statut": "vert", "ok": 5, "attendu": 5, "ko": 0, "journal": "namespace.log"},
            {"id": "catalogue", "statut": "vert", "ok": 4, "attendu": 4, "ko": 0},
            {"id": "parle", "statut": "vert", "ok": 3, "attendu": 3, "ko": 0},
            {"id": "edition", "statut": "vert", "ok": 12, "attendu": 12, "ko": 0},
            {"id": "machines", "statut": "vert", "ok": 5, "attendu": 5, "ko": 0},
            {"id": "sono", "statut": "vert", "ok": 12, "attendu": 12, "ko": 0},
            {"id": "audio", "statut": "vert", "ok": 10, "attendu": 10, "ko": 0},
            {"id": "corps_sur", "statut": "vert", "ok": 25, "attendu": 25, "ko": 0},
            {"id": "pannes", "statut": "vert", "ok": 12, "attendu": 12, "ko": 0},
            {"id": "chantiers", "statut": "vert", "ok": 21, "attendu": 21, "ko": 0, "duree_s": 585},
            {"id": "a1", "statut": "vert", "ok": 14, "attendu": 14, "ko": 0},
            {"id": "bugs", "statut": "vert", "ok": 49, "attendu": 49, "ko": 0},
            {"id": "telecommande", "statut": "vert", "ok": 10, "attendu": 10, "ko": 0},
            {"id": "objets", "statut": "vert", "ok": 12, "attendu": 12, "ko": 0},
            {"id": "conversation", "statut": "vert", "ok": 13, "attendu": 13, "ko": 0}]
    page = fp.rendre_page(resultat(tout))
    assert "<code>9c937d0</code>" in page
    assert "07/11/2026 à 21:30" in page
    assert "Durée 40 min 00 s" in page
    assert "<strong>0.97</strong> (seuil 0.8)" in page
    # ÉPREUVES (18 lignes du tableau) et VÉRIFICATIONS d'une épreuve (ses « N OK ») ne se mélangent pas.
    assert "21 vérifications sur 21" in page and "14 vérifications sur 14" in page and "5 vérifications sur 5" in page
    assert " KO" not in page
    assert "18 épreuves sur 18 vertes, aux valeurs gravées." in page
    # 16/11 : plus de lien vers des journaux versionnés — le nom du fichier et le dossier LOCAL.
    assert "<code>namespace.log</code>" in page and 'href="journaux/' not in page
    assert "<code>~/tmp/didier/fumee-brut/2026-11-07-2130/</code>" in page
    assert "9 min 45 s" in page
    assert "non lancée" not in page


def test_page_rouge_dit_ou_et_ce_qui_n_a_pas_ete_lance():
    epreuves = [{"id": "image", "statut": "vert"}, {"id": "demarrage", "statut": "vert"},
                {"id": "rtf", "statut": "rouge", "obtenu": "0.49", "detail": "RTF 0.49 < 0.8"}]
    page = fp.rendre_page(resultat(epreuves, verdict="rouge", bloquant="rtf", rtf=0.49))
    assert "ROUGE à l&#x27;épreuve « Sonde du facteur temps réel (20 s) » : les suivantes n&#x27;ont pas été lancées." in page
    # Toutes les épreuves après image, demarrage et rtf (le plan : parc_sim.EPREUVES_PLAN, D6).
    assert page.count("non lancée") == len(IDS[3:])
    assert f"2 épreuves sur {len(IDS)} vertes." in page
    assert "RTF 0.49 &lt; 0.8" in page                      # échappé


def test_page_distingue_epreuves_et_verifications_d_une_epreuve_rouge():
    epreuves = [{"id": "image", "statut": "vert"}, {"id": "conversation", "statut": "rouge", "ok": 16, "attendu": 20, "ko": 4}]
    page = fp.rendre_page(resultat(epreuves, verdict="rouge", bloquant="conversation"))
    assert "16 vérifications sur 20, 4 KO" in page
    assert "1 épreuves sur 18 vertes." in page


def test_page_n_injecte_pas_de_html_et_signale_essai_et_arbre_sale():
    epreuves = [{"id": "rtf", "statut": "rouge", "detail": "<script>alert(1)</script>"}]
    page = fp.rendre_page(resultat(epreuves, verdict="rouge", essai=True, sale=True, sha="9c937d0-dirty",
                                   notes=["note <b>grasse</b>"]))
    assert "<script>" not in page and "<b>grasse</b>" not in page
    assert "essai provoqué" in page
    assert "arbre modifié au départ" in page
    assert "<code>9c937d0-dirty</code>" in page


# --- Scripts de vérification et garde-fous du programme (repris des tests de fumee.sh, F3 29/11) -----

def test_les_compteurs_gravees_sont_ceux_des_scripts_de_verification():
    """Le chiffre gravé vaut le nombre de verdict() réellement présents dans le script lancé."""
    ns = (SCRIPTS / "validate-namespace.sh").read_text(encoding="utf-8")
    cat = (SCRIPTS / "validate-catalogue.sh").read_text(encoding="utf-8")
    assert len(re.findall(r'verdict "\$\(', ns)) == 5
    assert len(re.findall(r'verdict "\$\(', cat)) == 4
    # validate-data-edit.sh : épreuves numérotées « verdict(…, "N. … ») » dans son python.
    edition = (SCRIPTS / "validate-data-edit.sh").read_text(encoding="utf-8")
    assert re.findall(r'"(\d+)\. \S', edition) == [str(n) for n in range(1, 14)]
    # validate-machines.sh (L2b) : M1-M4 et M6, un verdict() chacun ; L3b : M11 (la sono).
    machines = (SCRIPTS / "validate-machines.sh").read_text(encoding="utf-8")
    assert re.findall(r'^verdict\([^,]+, "(M\d+)', machines, re.M) == ["M1", "M2", "M3", "M4", "M6", "M11"]
    # validate-sono.sh (L3b, spec L3 §4) : SO1-SO12, un verdict() chacun, dans l'ordre.
    sono = (SCRIPTS / "validate-sono.sh").read_text(encoding="utf-8")
    assert re.findall(r'^\s*verdict\(.*?"(SO\d+) ', sono, re.M | re.S) == ["SO%d" % n for n in range(1, 13)]
    # validate-telecommande.sh (L4a-2 + L4b + L4c + L4d-1a, spec L4 §4 et §12.1) : TC1-TC22, un verdict()
    # chacun, dans l'ordre (L4d-1a : TC19 liaison perdue, TC20 le lien revient, TC21 un seul écrivain).
    # T6 (05/12) : TC23 et TC24 (ex-V-R1) se jouent AVANT TC22, l'arrêt du service, qui reste le dernier.
    tc = (SCRIPTS / "validate-telecommande.sh").read_text(encoding="utf-8")
    assert re.findall(r'^\s*verdict\(.*?"(TC\d+) ', tc, re.M | re.S) == (
        ["TC%d" % n for n in range(1, 22)] + ["TC23", "TC24", "TC22"])
    # validate-objets.sh (O1) : E1a-e, E2a-h, E4a-c, un verdict() chacun (16). T115 (10/12) : E2a-e =
    # le banc à 22 m PAR ÉTAPES (décision du 09/12 au soir), E2f-h = un objet au-delà de 40 m refusé,
    # zéro roue (relecture Fable T115, point 2 ; la garde de la bouche éprouvée en sim en E2b et E2f).
    objets_ = (SCRIPTS / "validate-objets.sh").read_text(encoding="utf-8")
    assert re.findall(r'f?"(E\d[a-h]) ', objets_) == ["E1a", "E1b", "E1c", "E1d", "E1e", "E2a", "E2b", "E2c",
                                                      "E2d", "E2e", "E2f", "E2g", "E2h", "E4a", "E4b", "E4c",
                                                      "E5a", "E5b", "E5c"]   # T101 : « viens par ici »
    # validate-corps-sur.sh (CS, A0-4) : 25 verdict() étiquetés CS1a … CS13, dans l'ordre de la spec §8.5 ;
    # T90-a (07/12) : + CS14a-c (cercle de pivot) et CS15 (impasse de la table basse rejouée) = 29, dans
    # corps_sur_pivot.py, appelé par le script après CS13 (cliquet de taille).
    cs = (SCRIPTS / "corps_sur_banc.py").read_text(encoding="utf-8")   # lancé par validate-corps-sur.sh (D32)
    assert "import corps_sur_pivot" in cs.split('if faire("CS13")')[1]
    cs += (SCRIPTS / "corps_sur_pivot.py").read_text(encoding="utf-8")
    assert re.findall(r'^\s*verdict\(.*?f"(CS\d+[a-d]?) ', cs, re.M | re.S) == [
        "CS1a", "CS1b", "CS1c", "CS2a", "CS2b", "CS2c", "CS2d", "CS3", "CS4a", "CS4b", "CS5", "CS6", "CS7",
        "CS8a", "CS8b", "CS8c", "CS9a", "CS9b", "CS10a", "CS10b", "CS11", "CS12a", "CS12b", "CS12c", "CS13",
        "CS14a", "CS14b", "CS14c", "CS15"]
    # validate-rehearsal-faults.sh (V-R2, au plan depuis F2, 28/11) : 13 verdict(), T3 « relance retenue
    # sous un STOP » compris (PR #68) : 1 (T1) + 3 (T2, régisseur muet : T319) + 6 (T3) + 3 (T4).
    pannes = (SCRIPTS / "validate-rehearsal-faults.sh").read_text(encoding="utf-8")
    assert len(re.findall(r'^verdict "\$\(', pannes, re.M)) == 13
    # Mise en route en BOUCLE FERMÉE (fumée F2 du 28/11 : « start » `-1` perdu, 4/12 sans rien dire
    # de Didier) : ni `route on` ni `start` ne partent en un seul envoi hors de ROUTE() et START().
    code = [l for l in pannes.splitlines() if not l.lstrip().startswith("#")]
    assert not [l for l in code if re.search(r"\bP (route on|rehearsal/cmd start)\b", l)
                and not l.startswith(("ROUTE()", "START()"))]
    assert [l for l in code if "ROUTE on" in l] == ["sleep 2; P route_speed 1.0; ROUTE on; T0=$(date +%s); START; sleep 3"]
    assert "--dernier $NS/route_state=theatre_interfaces/msg/StringTime,latche" in pannes
    # T319 : un ❌ déjà rendu n'est jamais effacé par « mesure invalide » (la fumée rejouerait un vrai défaut).
    invalide = re.search(r"^INVALIDE\(\) \{.*?exit 2; \}$", pannes, re.M | re.S).group(0)
    for ko, code_attendu in ((0, 2), (1, 0)):
        r = subprocess.run(["bash", "-c", "capture_arreter() { :; }\nko=%d\n%s\nINVALIDE raison\nexit 0" % (ko, invalide)],
                           capture_output=True, text=True)
        assert (r.returncode, "MESURE INVALIDE" in r.stdout) == (code_attendu, ko == 0)
    # validate-audio.sh (onglet Audio, 22/11) : AU1-AU10, un verdict() chacun.
    audio_ = (SCRIPTS / "validate-audio.sh").read_text(encoding="utf-8")
    assert re.findall(r'^\s*verdict\(.*?"(AU\d+) ', audio_, re.M | re.S) == ["AU%d" % n for n in range(1, 11)]
    # validate-bugs.sh (BUGS, lots B2 bis et B5e) : B7, B8 (seul et page), R1 une fois ; R2 sur le premier bug ;
    # B1-B5 et B9 (NOMS) puis B6 pour CHAQUE fichier ; R3 à R6 et B10 une fois.
    bugs = (SCRIPTS / "validate-bugs.sh").read_text(encoding="utf-8")
    une_fois = re.findall(r'^\s*(?:verdict|juge|coupe_en_pivot)\(.*?"([BR]\d+) ', bugs, re.M)
    assert une_fois == ["B7", "B8", "B8", "B8", "R1", "R2", "B6", "R3", "R4", "R5", "R6", "B10"]
    assert re.findall(r'"(B\d) ', bugs.split("NOMS = (")[1].split(")\n")[0]) == ["B1", "B2", "B3", "B4", "B5", "B9"]
    joues = list((SCRIPTS.parents[1] / "data/json/sequences/bugs-joues").glob("*.json"))
    # Le « B8 (seul) » a deux écritures (jugé, ou rouge sans bug sorti) pour un seul verdict compté.
    assert len(joues) * 7 + len([x for x in une_fois if x != "B6"]) - 1 == 73
    # validate-conversation.sh (CONV, 16/11) : 14 verdict() étiquetés, dans cet ordre (B6 : 29/11).
    conv = (SCRIPTS / "validate-conversation.sh").read_text(encoding="utf-8")
    assert re.findall(r'^verdict\(.*?\n?\s*f?"([PTABC]\d) ', conv, re.M | re.S) == [
        "P1", "T0", "A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "B6", "C1", "C2", "C3"]


def test_validate_namespace_lit_le_graphe_sans_demon_et_avec_reprises():
    """Fumées du 19/11 07:50 et 07:52 : « bridge gz namespacé » KO (0 publisher lu PAR LE DÉMON)
    alors que le pont avait créé ground_truth/odom ; même image verte 2 min plus tard. Toute
    lecture du graphe du script passe sans démon, et le contrôle du pont a ses reprises."""
    ns = (SCRIPTS / "validate-namespace.sh").read_text(encoding="utf-8")
    code = "\n".join(l for l in ns.splitlines() if not l.lstrip().startswith("#"))
    lectures = re.findall(r"ros2 (?:topic|node|param) (?:list|info|get)[^\n|]*", code)
    assert len(lectures) == 4                       # topic list, node list, param get, topic info
    assert all("--no-daemon" in l for l in lectures), lectures
    pont = code[code.index("compte() {"):code.index('verdict "$([ "${pub_odom')]
    assert "for essai in 1 2 3 4; do" in pont and "break" in pont
    # La lecture des paramètres du mux a ses reprises (fumée 2026-11-23-2319 : un raté isolé).
    pget = code[code.index("pget() {"):code.index("prio=$(pget")]
    assert "for essai in 1 2 3; do" in pget and "return 0" in pget


def test_aucun_tube_docker_vers_grep_q_dans_les_scripts_sous_pipefail():
    motif = re.compile(r"^(?!\s*#).*docker (?:logs|ps)\b[^\n|]*\|\s*grep -q", re.M)   # hors commentaires
    fautifs = []
    for sh in sorted(SCRIPTS.glob("*.sh")):
        src = sh.read_text(encoding="utf-8")
        if "pipefail" in src:
            fautifs += ["%s:%d" % (sh.name, src[:m.start()].count("\n") + 1) for m in motif.finditer(src)]
    assert fautifs == []


def test_les_conteneurs_de_la_fumee_sont_ceux_du_compose():
    import yaml
    compose = yaml.safe_load((SCRIPTS / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    # Tous les services du compose, dans l'ordre du fichier (parc_sim.SERVICES_SIM, D6).
    assert [s["container_name"] for s in compose.values()] == list(CONTENEURS_SIM)


def test_le_programme_ne_commite_que_docs_fumee_et_n_eteint_jamais_le_pc():
    """Gravé depuis fumee.sh : jamais `git add .` / `-A` ni `commit -a` (le commit est un pathspec
    docs/fumee) ; jamais d'extinction (vécu le 07/11) : systemctl n'est lu que pour is-system-running."""
    for py in sorted((SCRIPTS / "fumee").glob("*.py")):
        code = "\n".join(l for l in py.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#"))
        assert not re.search(r'"add", "(-A|\.)"', code), py.name
        assert not re.search(r'"commit"[^\n]*"(-a|--all)"', code), py.name
        assert not re.search(r"poweroff|reboot|suspend", code), py.name
    assert '"add", "--", "docs/fumee"' in (SCRIPTS / "fumee" / "rapport.py").read_text(encoding="utf-8")


# --- Historique permanent et brut local (décision de David, 16/11) --------------------------

def test_ligne_historique_format_grave():
    """Une ligne par fumée, champs dans cet ordre, scores de TOUTES les épreuves (ordre canonique)."""
    epreuves = [{"id": "image", "statut": "vert"}, {"id": "demarrage", "statut": "vert"},
                {"id": "rtf", "statut": "vert", "obtenu": "0.998"},
                {"id": "namespace", "statut": "vert", "ok": 5, "attendu": 5, "ko": 0},
                {"id": "catalogue", "statut": "vert", "ok": 4, "attendu": 4, "ko": 0},
                {"id": "parle", "statut": "vert", "ok": 3, "attendu": 3, "ko": 0},
                {"id": "edition", "statut": "vert", "ok": 13, "attendu": 13, "ko": 0},
                {"id": "machines", "statut": "vert", "ok": 5, "attendu": 5, "ko": 0},
                {"id": "corps_sur", "statut": "vert", "ok": 25, "attendu": 25, "ko": 0},
                {"id": "chantiers", "statut": "rouge", "ok": 20, "attendu": 21, "ko": 1}]
    res = resultat(epreuves, verdict="rouge", bloquant="chantiers", rtf=0.998, notes=["pas dans l'historique"])
    assert fp.ligne_historique(res) == (
        '{"id": "2026-11-07-2130", "debut": "2026-11-07T21:30:00+01:00", "fin": "2026-11-07T22:10:00+01:00", '
        '"sha": "9c937d0", "sha_complet": "9c937d0000000000000000000000000000000000", "branche": "main", '
        '"mode": "force", "essai": false, "verdict": "rouge", "bloquant": "chantiers", "rtf": 0.998, '
        '"duree_s": 2400, "page": "2026-11-07.html", "epreuves": {"image": "vert", "demarrage": "vert", '
        '"rtf": "vert 0.998", "namespace": "vert 5/5", "catalogue": "vert 4/4", "parle": "vert 3/3", '
        '"edition": "vert 13/13", "machines": "vert 5/5", "sono": "non_lance", "audio": "non_lance", '
        '"corps_sur": "vert 25/25", "pannes": "non_lance", '
        '"chantiers": "rouge 20/21 1KO", "a1": "non_lance", "bugs": "non_lance", "telecommande": "non_lance", '
        '"objets": "non_lance", "conversation": "non_lance"}}\n')


def test_lire_resultats_lit_l_historique_derniere_ligne_gagnante(tmp_path):
    h = tmp_path / "historique.jsonl"
    h.write_text('{"id": "b", "fin": "2026-11-08T10:00:00+01:00", "verdict": "rouge"}\n'
                 "pas du json\n"
                 '{"id": "a", "fin": "2026-11-07T10:00:00+01:00", "verdict": "vert"}\n'
                 '{"id": "b", "fin": "2026-11-08T10:00:00+01:00", "verdict": "vert"}\n', encoding="utf-8")
    assert [(r["id"], r["verdict"]) for r in fp.lire_resultats(tmp_path)] == [("a", "vert"), ("b", "vert")]
    assert fp.lire_resultats(tmp_path / "absent") == []


@pytest.mark.parametrize("verdict, jours, traite, purge", [
    ("vert", 31, False, True),      # vert de plus de 30 jours : purgé
    ("vert", 29, False, False),     # vert récent : gardé
    ("rouge", 400, False, False),   # rouge : JAMAIS purgé automatiquement…
    ("rouge", 31, True, True),      # … sauf marqué TRAITE et plus de 30 jours
    ("rouge", 10, True, False),     # TRAITE mais récent : gardé
])
def test_regle_de_purge_gravee(verdict, jours, traite, purge):
    res = {"verdict": verdict, "fin": (MAINTENANT - timedelta(days=jours)).isoformat()}
    assert fp.a_purger(res, traite, MAINTENANT) is purge


def test_purger_le_brut_local(tmp_path):
    brut = tmp_path / "brut"
    for ident, verdict, jours, traite in [("vieux-vert", "vert", 40, False), ("vert-recent", "vert", 3, False),
                                          ("vieux-rouge", "rouge", 90, False), ("rouge-traite", "rouge", 40, True)]:
        d = brut / ident
        d.mkdir(parents=True)
        (d / "resultat.json").write_text(json.dumps(
            {"verdict": verdict, "fin": (MAINTENANT - timedelta(days=jours)).isoformat()}), encoding="utf-8")
        (d / "chantiers.log").write_text("x", encoding="utf-8")
        if traite:
            (d / "TRAITE").write_text("conclusion : docs/incidents/…\n", encoding="utf-8")
    (brut / "sans-resultat").mkdir()                         # interrompue avant finaliser : gardée
    assert fp.purger(brut, MAINTENANT) == ["rouge-traite", "vieux-vert"]
    assert sorted(p.name for p in brut.iterdir()) == ["sans-resultat", "vert-recent", "vieux-rouge"]


def test_le_depot_ignore_les_journaux_bruts():
    ignores = (SCRIPTS.parents[1] / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "docs/fumee/journaux/" in ignores

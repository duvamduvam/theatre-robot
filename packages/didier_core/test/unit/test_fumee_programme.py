"""Lot F1 (25/11) — le programme de fumée `machines/sim/fumee/` (spec docs/spec-F1-programme-fumee.md §7).

Tout est hôte : aucun docker, aucune sim. Les appels système passent par UN objet (banc.Systeme),
remplacé ici par `Faux`, qui joue docker, git et le thermomètre et note chaque commande. Valeurs
attendues GRAVÉES, jamais recalculées par le code testé.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SIM = Path(__file__).resolve().parents[4] / "machines" / "sim"
sys.path.insert(0, str(SIM))

from fumee import __main__ as programme  # noqa: E402
from fumee import banc as bancs, epreuve, images, minuterie, plan as plans, rapport, statut  # noqa: E402
from fumee.banc import CONTENEURS, ProfilEnergie, Systeme, Ventilateurs  # noqa: E402

# D6 : services de la sim et épreuves du plan gravés UNE fois (historique des ajouts : parc_sim.py).
from test.unit.parc_sim import (CONTENEURS_SIM, IDS, JOURNAUX_PROPRES, MACHINES_SIM,  # noqa: E402
                                SCRIPTS, SERVICES_SIM)

fp = rapport.fp
PLAN = plans.lire()


# --- Le faux système ---------------------------------------------------------------------

class FauxProc:
    pid = 0

    def __init__(self, rc, tours=2):
        self.rc, self.tours = rc, tours

    def poll(self):
        if self.tours <= 0:
            return self.rc
        self.tours -= 1
        return None


class Faux:
    """Docker, git et sensors joués : la sim « démarre » à `compose up`, les scripts rendent leur
    ligne finale gravée, `chaud(faux)` donne la température (None = pas de thermomètre)."""

    def __init__(self, en_ligne=True, chaud=None, comptes=None, etiquettes=None, sha="c0ffee" + "0" * 34):
        self.env = {"FUMEE_COEURS": "", "FUMEE_PROFIL": "0", "HOME": "/nulle-part"}
        self.cmds, self.lances, self.tues, self.t = [], [], [], 0.0
        self.captures = []   # CAPTURE_DIR donné à chaque lancement (un par ESSAI, 30/11)
        self.en_ligne, self.chaud, self.sim_up, self.en_cours = en_ligne, chaud, False, None
        self.comptes = comptes or {}        # script -> liste de (texte, rc), une par lancement
        self.etiquettes = etiquettes or {}  # image -> étiquette didier.empreinte
        self.sha = sha
        # F2 (28/11) : branche du checkout, sha de origin/main, fichiers touchés (git diff), origin.
        self.branche, self.sha_main, self.touches = "main", None, []
        self.origine = "git@github.com:proprio/theatre-robot.git"

    def sortie(self, cmd, entree=None, cwd=None, env=None, delai=None):
        self.cmds.append(list(cmd))
        j = " ".join(cmd)
        if cmd[0] == "powerprofilesctl":
            # Le faux powerprofilesctl de la fixture `ppc`, SEUL dans le PATH ; sans elle : absent.
            # Jamais le vrai (il est dans /usr/bin, hors de ce PATH).
            if "FAUX_PPC_ETAT" not in self.env:
                return 127, "powerprofilesctl absent (faux système)"
            return Systeme(self.env).sortie(cmd)
        if cmd[0] == "asusctl":
            # Le faux asusctl de la fixture `asus`, SEUL dans le PATH ; sans elle : absent. Jamais le
            # vrai : un test ne touche jamais aux ventilateurs du PC (06/12).
            if "FAUX_ASUS_ETAT" not in self.env:
                return 127, "asusctl absent (faux système)"
            return Systeme(self.env).sortie(cmd)
        if cmd[0] == "gh":
            # Le faux gh de la fixture `gh`, en tête du PATH ; sans elle : absent (jamais le vrai).
            if "FAUX_GH_APPELS" not in self.env:
                return 127, "gh absent (faux système)"
            return Systeme(self.env).sortie(cmd)
        if cmd[:1] == ["git"] and "diff" in cmd and "--name-only" in cmd:
            return 0, "".join(f + "\n" for f in self.touches)
        if cmd[:1] == ["git"] and "get-url" in cmd:
            return 0, self.origine + "\n"
        if cmd[:1] == ["git"] and "origin/main^{commit}" in cmd:
            return 0, (self.sha_main or self.sha) + "\n"
        if cmd[:2] == ["docker", "compose"]:
            if " up " in j + " ":
                self.sim_up = True
            if " down" in j:
                self.sim_up = False
            return 0, ""
        if cmd[:2] == ["docker", "ps"]:
            return 0, "\n".join(CONTENEURS) if self.sim_up else ""
        if "printenv ROS_DOMAIN_ID" in j:
            return 0, "43\n"
        if cmd[:2] == ["docker", "logs"]:
            return 0, "Summary: 5 packages finished [1min]\n"
        if cmd[:3] == ["docker", "image", "inspect"]:
            lue = self.etiquettes.get(cmd[-1])
            return (0, lue + "\n") if lue else (1, "No such image")
        if "python3 - rtf" in j:
            return 0, "RTF=0.950 messages=400\n"
        if "python3 - parle" in j:
            return 0, 'ETATS=["", "parle", ""]\nPARLE 3 OK\n'
        if "corps_sur_bringup.py" in j:
            return 0, "CORPS_SUR_BRINGUP arme rearmements=0 ok etat={}\n"
        if cmd[:1] == ["git"] and "rev-parse" in cmd:
            return 0, (self.branche if "--abbrev-ref" in cmd else self.sha) + "\n"
        return 0, ""

    def lancer(self, cmd, journal):
        script = cmd[-1].rsplit("/", 1)[1]
        self.lances.append(script)
        self.captures.append(next((a for a in cmd if a.startswith("CAPTURE_DIR=")), "").split("=", 1)[-1])
        texte, rc = (self.comptes.get(script) or [(None, 0)]).pop(0) if self.comptes.get(script) else (None, 0)
        if texte is None:   # par défaut : la ligne finale VERTE, à la valeur du plan
            ep = next(e for e in PLAN if e.script == script)
            texte = "{} : {} OK, 0 KO\n".format(ep.motif, ep.attendu)
        Path(journal).write_text(texte, encoding="utf-8")
        self.en_cours = script
        return FauxProc(rc)

    def tuer(self, proc):
        self.tues.append(self.en_cours)
        self.en_cours = None

    def temperature(self):
        return self.chaud(self) if self.chaud else None

    def joignable(self, hote):
        return self.en_ligne

    def dormir(self, secondes):
        self.t += secondes

    def horloge(self):
        return self.t

    def ups(self):
        return [c for c in self.cmds if c[:2] == ["docker", "compose"] and "up" in c]

    def builds(self):
        return [c for c in self.cmds if c[:2] == ["docker", "compose"] and "build" in c]


@pytest.fixture
def secrets(tmp_path, monkeypatch):
    """Les deux fichiers de la tête, factices (présence seule testée)."""
    a, o = tmp_path / "secrets.env", tmp_path / "vision-conf-secret"
    a.write_text("ANTHROPIC_API_KEY=factice-pour-le-test\n")
    o.write_text("openrouter_key=x\n")
    monkeypatch.setattr(epreuve, "SECRET_ANTHROPIC", a)
    monkeypatch.setattr(epreuve, "SECRET_OPENROUTER", o)


def contexte(tmp_path, sy, hors_ligne=False):
    arbre = tmp_path / "arbre"
    (arbre / "machines" / "sim").mkdir(parents=True, exist_ok=True)
    (arbre / "machines" / "sim" / "docker-compose.yml").write_text("services: {}\n")
    for d in ("tmp", "jdir", "etat"):
        (tmp_path / d).mkdir(exist_ok=True)
    return epreuve.Contexte(sy, arbre, SIM, tmp_path / "tmp", tmp_path / "jdir", "2026-11-25-2200",
                            tmp_path / "etat", hors_ligne=hors_ligne)


def statuts(resultats):
    return {r["id"]: r["statut"] for r in resultats}


def ligne(ep_id, ok, ko=0):
    ep = next(e for e in PLAN if e.id == ep_id)
    return "{} : {} OK, {} KO\n".format(ep.motif, ok, ko)


# --- 1. Lecture du plan ------------------------------------------------------------------

def test_conteneurs_deduits_du_compose_dans_l_ordre_du_fichier():
    # Lot L3a (spec L3 décision 21) : plus de liste écrite à la main ; gravé dans parc_sim (D6).
    assert CONTENEURS == CONTENEURS_SIM


def test_services_et_machines_a_noeuds_attendus_deduits():
    # Lot L3b : colcon ×5 et les nœuds attendus de robot, vision ET sono (spec L3 décision 21).
    # L4d-1b : la télécommande neuve déclare son nœud (attendu par Ansible) : la fumée l'attend aussi.
    from fumee import sim
    assert sim.SERVICES == SERVICES_SIM
    assert sim.machines_a_noeuds() == MACHINES_SIM


def test_services_du_compose_lecteur_stdlib(tmp_path):
    from fumee.banc import services_du_compose
    compose = tmp_path / "c.yml"
    compose.write_text("# en-tête\nname: x\n\nservices:\n  # commentaire\n  b:\n    image: i\n"
                       "    environment:\n      A: 1\n  \n  a:  # commentaire\n    image: j\nnetworks:\n  n:\n",
                       encoding="utf-8")
    assert services_du_compose(compose) == ("b", "a")


def test_lecteur_stdlib_du_compose_egal_a_pyyaml():
    """Bilan L3d (28/11) : le programme lit TOUT dans le compose (services, images, journaux) avec
    un lecteur stdlib ; sur le vrai fichier, il rend ce que rend PyYAML pour les clés lues."""
    import yaml
    from fumee.banc import COMPOSE, lire_compose
    lu, ref = lire_compose()["services"], yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))["services"]
    assert list(lu) == list(ref)
    for nom in ref:
        for cle in ("build", "volumes", "x-empreinte", "container_name", "image", "stop_signal", "network_mode",
                    "pid"):
            assert lu[nom].get(cle) == ref[nom].get(cle), (nom, cle)


COMPOSE_PROJO = ("services:\n  monde:\n    x-empreinte:\n      - machines/sim\n    build:\n      context: ./monde\n"
                 "    volumes:\n      - ${DIDIER_SIM_JOURNAUX:-${HOME}/tmp/didier/sim}/log:/home/ros2_ws/log\n"
                 "  robot:\n    volumes:\n      - ${DIDIER_SIM_JOURNAUX:-${HOME}/tmp/didier/sim}/log:/home/ros2_ws/log\n"
                 "  projo:\n    build:\n      context: ../projo/docker  # le Dockerfile du Pi\n"
                 "      additional_contexts:\n        conf: ../projo\n        projo_core: ../../packages/projo_core\n"
                 "    volumes:\n      - ../projo:/home/ros2_ws/src/projo/conf:ro\n"
                 "      - ${DIDIER_SIM_JOURNAUX:-${HOME}/tmp/didier/sim}/log-projo:/home/ros2_ws/log\n"
                 # pas un journal : la cible n'est pas /home/ros2_ws/log elle-même
                 "      - ${DIDIER_SIM_JOURNAUX:-${HOME}/tmp/didier/sim}/log/captures:/home/ros2_ws/logs:ro\n"
                 "  outil:\n    build:\n      context: ../outil\n")


def _image(service):
    """Ce qui fait l'image d'un service : `monde` le dossier de la sim, une machine son dossier
    docker/ et ses deux listes de paquets (le Dockerfile de son Pi)."""
    if service == "monde":
        return ("machines/sim",)
    return tuple(f"machines/{service}/{f}" for f in ("docker", "packages-docker.txt", "requirements.txt"))


def test_images_deduites_du_compose(tmp_path):
    """Bilan L3d : un appareil ajouté au compose a son image sans retouche du programme."""
    assert images.PAR_IMAGE == {s: _image(s) for s in SERVICES_SIM}
    c = tmp_path / "machines" / "sim" / "c.yml"   # les chemins du build sont relatifs au compose
    c.parent.mkdir(parents=True)
    c.write_text(COMPOSE_PROJO, encoding="utf-8")
    assert images.images_du_compose(c, tmp_path) == {
        "monde": ("machines/sim",), "robot": ("machines/sim",),
        "projo": ("machines/projo/docker", "machines/projo/packages-docker.txt", "machines/projo/requirements.txt"),
        "outil": ("machines/outil",)}


def test_journaux_et_recolte_deduits_du_compose(tmp_path):
    """Bilan L3d : les dossiers créés avant `up` et la récolte, lus sur les montages de log/."""
    from fumee import sim
    from fumee.banc import journaux_du_compose, journaux_par_service
    assert sim.JOURNAUX == ("log",) + tuple(f"log-{s}" for s in JOURNAUX_PROPRES)
    assert sim.RECOLTE == (("monde", "ros2_ws-log"),) + tuple((s, f"{s}-log") for s in JOURNAUX_PROPRES)
    c = tmp_path / "c.yml"
    c.write_text(COMPOSE_PROJO, encoding="utf-8")
    assert journaux_par_service(c) == {"monde": "log", "robot": "log", "projo": "log-projo"}
    assert journaux_du_compose(c) == ("log", "log-projo")
    assert sim.recolte(journaux_par_service(c)) == (("monde", "ros2_ws-log"), ("projo", "projo-log"))
    # Plus aucune liste de journaux écrite à la main.
    seance = (SIM / "seance-chantiers.sh").read_text(encoding="utf-8")
    assert "journaux_du_compose" in seance and "log-vision" not in seance
    assert "log-vision" not in (SIM / "fumee" / "sim.py").read_text(encoding="utf-8")
    n = len(SERVICES_SIM)
    assert fp.EPREUVES[:2] == [
        ("image", f"Images sim ×{n} (reconstruites seulement si un Dockerfile/compose a changé)"),
        ("demarrage", f"Sim headless, {n} conteneurs : domaine 43, colcon ×{n}, nœuds attendus")]


def test_plan_dans_l_ordre_de_la_page():
    assert [e.id for e in PLAN] == IDS
    assert [i for i, _ in fp.EPREUVES] == IDS          # la page range les épreuves dans le même ordre
    assert [e.id for e in PLAN if e.type == "interne"] == ["image", "demarrage", "rtf", "parle"]
    assert [e.id for e in PLAN if "*" in e.bloque] == ["image", "demarrage", "rtf", "corps_sur"]
    assert [e.id for e in PLAN if e.corps_sur_arme] == ["edition", "pannes", "chantiers", "a1", "bugs", "telecommande", "objets", "conversation"]
    assert [e.id for e in PLAN if e.facultative] == ["conversation"]
    assert [e.id for e in PLAN if e.famille == "logique"] == ["namespace", "catalogue", "parle", "machines", "audio"]


@pytest.mark.parametrize("texte, message", [
    ('[[epreuve]]\nid = "x"\nscript = "a.sh"\nmotif = "A"\ndelai_s = 9\nsim = {}\n',
     "plan, épreuve n°1 (x) : champ obligatoire « attendu » manquant"),
    ('[[epreuve]]\nid = "x"\ntype = "interne"\n', "plan, épreuve n°1 (x) : épreuve interne inconnue "
     "(internes : image, demarrage, rtf, parle)"),
    ('[[epreuve]]\nid = "image"\ntype = "interne"\ncouleur = 1\n', "plan, épreuve n°1 (image) : champ(s) inconnu(s) : couleur"),
    ('[[epreuve]]\nid = "image"\ntype = "interne"\n[[epreuve]]\nid = "image"\ntype = "interne"\n',
     "plan : id en double (image)"),
    ('[[epreuve]]\nid = "image"\ntype = "interne"\nbloque = ["zz"]\n', "plan, image : « bloque » cite un id inconnu"),
    ('[[epreuve]]\nid = "x"\nscript = "a.sh"\nattendu = 0\nmotif = "A"\ndelai_s = 9\nsim = {}\n',
     "plan, épreuve n°1 (x) : « attendu » doit être un entier positif"),
    ("rien = 1\n", "plan sans aucune [[epreuve]]"),
    ('[[epreuve]]\nid = "x"\nscript = "a.sh"\nattendu = 1\nmotif = "A"\ndelai_s = 9\nsim = {}\nfamille = "roues"\n',
     "plan, épreuve n°1 (x) : famille « roues » (familles : logique)"),
    ('[[epreuve]]\nid = "rtf"\ntype = "interne"\nfamille = "logique"\n', "plan, épreuve n°1 (rtf) : le socle n'a pas de famille"),
    ('[[epreuve]]\nid = "x"\nscript = "a.sh"\nattendu = 1\nmotif = "A"\ndelai_s = 9\nsim = {}\nfamille = "logique"\n'
     'corps_sur_arme = true\n', "plan, épreuve n°1 (x) : famille logique incompatible avec corps_sur_arme"),
    ('[[epreuve]]\nid = "x"\nscript = "a.sh"\nattendu = 1\nmotif = "A"\ndelai_s = 9\nfamille = "logique"\n'
     'sim = { regie = "chantiers" }\n', "plan, épreuve n°1 (x) : famille logique incompatible avec corps_sur_arme"),
])
def test_plan_invalide_refuse_avec_un_message_clair(tmp_path, texte, message):
    f = tmp_path / "plan.toml"
    f.write_text(texte)
    with pytest.raises(plans.PlanInvalide) as erreur:
        plans.lire(f)
    assert str(erreur.value).startswith(message)


def test_plan_toml_illisible_refuse(tmp_path):
    f = tmp_path / "plan.toml"
    f.write_text("[[epreuve]\n")
    with pytest.raises(plans.PlanInvalide, match="^plan illisible"):
        plans.lire(f)


def test_choisir_ajoute_le_socle_seul_et_partage_la_sim_de_la_premiere():
    choisis = plans.choisir(PLAN, ["objets", "a1"])
    assert [e.id for e in choisis] == ["image", "demarrage", "rtf", "a1", "objets"]   # ordre du plan
    assert choisis[1].sim == {"monde": "chantiers", "regie": "jeu-a1"}
    assert choisis[2].cle_sim == ("chantiers", "jeu-a1", False)
    assert [e.id for e in plans.choisir(PLAN, None)] == IDS


def test_choisir_refuse_un_id_inconnu_avec_la_liste_des_valides():
    with pytest.raises(plans.PlanInvalide) as erreur:
        plans.choisir(PLAN, ["a1", "a2"])
    assert str(erreur.value) == "épreuve(s) inconnue(s) : a2 ; ids valides : " + ", ".join(IDS)


# --- 2. Valeurs gravées du plan ---------------------------------------------------------------

def test_valeurs_attendues_du_plan_gravees():
    du_plan = {e.id: e.attendu for e in PLAN if e.attendu is not None}
    # L3b : machines 5 -> 6 (M11, la sono) et sono 12 (SO1-SO12). F2 : pannes 12 (V-R2) ; 13 le 31/12 (T319).
    # L4b : telecommande 10 -> 16 (TC8-TC12, l'ordre « roues » de la spec L4 §4 ; TC16, l'arrêt du service).
    # L4c : 16 -> 19 (TC15 et TC17 la paire STOP / GO de la page, TC18 le BUG ; l'arrêt devient TC19).
    # L4d-1a : 19 -> 22 (TC19 liaison perdue, TC20 le lien revient, TC21 un seul écrivain ; l'arrêt, TC22).
    # T6 (05/12) : 22 -> 24 (TC23 route off -> zéro, TC24 la télécommande écrase la route : ex-V-R1).
    # L5-3b (05/12, T55) : chantiers 21 -> 12 (les 9 vérifications des lubies écrites du scénario).
    # T90-a (07/12) : corps_sur 25 -> 29 (CS14a-c le cercle de pivot, CS15 l'impasse de la table basse).
    # S4-a (08/12) : conversation 20 -> 22 (scène E : E1 réponse, E2 « approche-toi un peu » -> avancer).
    # T115 (10-11/12) : objets 13 -> 16 (E2 réécrite : approche par étapes à 22 m, refus au-delà de 40 m).
    # T101 (15/12) : objets 16 -> 19 (E5a-c : « viens par ici », aller voir le partenaire de scène).
    # B2 bis (25/12) : + bugs 49 (B1-B6 pour les 8 bugs joués, B7 une fois).
    # B5e (26/12) : bugs 49 -> 66 (les roues : B1-B6 et B9 par bug ; B7, B8 x2, B10, R1-R6 une fois).
    # 26/12 soir : 66 -> 59, bras_en_greve supprimé (7 verdicts).
    assert du_plan == {"namespace": 5, "catalogue": 4, "parle": 3, "edition": 13, "machines": 6, "sono": 12,
                       "audio": 10, "corps_sur": 29, "pannes": 13, "chantiers": 12, "a1": 18, "telecommande": 24,
                       "bugs": 73, "objets": 19, "conversation": 22}
    # Script, motif et délai de chaque épreuve-script (F3, 29/11 : gravés ici, fumee.sh n'est plus).
    assert [(e.id, e.script, e.motif, e.delai_s) for e in PLAN if e.type == "script"] == [
        ("namespace", "validate-namespace.sh", "validate-namespace", 300),
        ("catalogue", "validate-catalogue.sh", "validate-catalogue", 180),
        ("edition", "validate-data-edit.sh", "validate-data-edit", 300),
        ("machines", "validate-machines.sh", "validate-machines", 180),
        ("sono", "validate-sono.sh", "=== SONO", 180),
        ("audio", "validate-audio.sh", "=== AUDIO", 180),
        ("corps_sur", "validate-corps-sur.sh", "=== CS", 1800),
        ("pannes", "validate-rehearsal-faults.sh", "=== V-R2", 900),
        ("chantiers", "validate-rehearsal-chantiers.sh", "=== V-R3", 1500),
        ("a1", "validate-jeu-a1.sh", "=== A1", 1500),
        ("bugs", "validate-bugs.sh", "=== BUGS", 1500),
        ("telecommande", "validate-telecommande.sh", "=== TELECOMMANDE", 400),   # T6 : TC23-TC24
        ("objets", "validate-objets.sh", "=== OBJ", 900),
        ("conversation", "validate-conversation.sh", "=== CONV", 600)]


def test_chemins_images_graves():
    assert images.CHEMINS_IMAGES == tuple(c for s in SERVICES_SIM for c in _image(s))


# --- 3. Verdict d'une épreuve -------------------------------------------------------------

A1 = next(e for e in PLAN if e.id == "a1")


@pytest.mark.parametrize("texte, rc, gardien, statut, ok, ko, detail", [
    ("=== A1 : 18 OK, 0 KO\n", 0, None, "vert", 18, 0, None),
    ("=== A1 : 13 OK, 1 KO\n", 1, None, "rouge", 13, 1, None),
    ("=== A1 : 15 OK, 0 KO\n", 0, None, "rouge", 15, 0, None),
    ("=== A1 : 18 OK, 0 KO\n", 2, None, "rouge", 18, 0, "compteur conforme mais code de retour 2"),
    ("trace\n", 124, None, "rouge", 0, 0, "aucun compteur lu en fin de script (code 124) : précondition, "
                                           "délai dépassé ou crash — voir le journal"),
    ("MESURE INVALIDE : capture_topics mort\n", 3, None, "invalide", 0, 0,
     "invalide : enregistreur des captures mort (MESURE INVALIDE, code 3) — défaut du banc, pas de Didier"),
    ("=== V-R2 : MESURE INVALIDE, DIDIER ARRÊTÉ PAR LE JEU (route pas ON au kill de reboot), aucun verdict\n", 2, None,
     "invalide", 0, 0, "invalide : Didier arrêté par une lubie du jeu au moment d'une panne (tirage du sélecteur) — "
                       "pas un défaut, à rejouer"),
    ("=== A1 : 3 OK, 0 KO\n", -15, "chaleur : paquet CPU à 86 °C pendant l'épreuve", "invalide", 0, 0,
     "invalide : chaleur : paquet CPU à 86 °C pendant l'épreuve"),
])
def test_verdict_d_une_epreuve(texte, rc, gardien, statut, ok, ko, detail):
    r = epreuve.verdict_script(texte, rc, A1, gardien)
    assert (r["statut"], r["ok"], r["ko"], r.get("detail")) == (statut, ok, ko, detail)
    assert r["journal"] == "a1.log" and r["attendu"] == 18


def test_image_absente_hors_ligne_invalide_sans_aucun_build(tmp_path):
    sy = Faux(en_ligne=False)
    r = images.phase(contexte(tmp_path, sy, hors_ligne=True))
    assert (r["statut"], r["detail"]) == ("invalide", "invalide : hors ligne, image(s) à reconstruire : "
                                                      + ", ".join(SERVICES_SIM))
    assert sy.builds() == []


# --- 4. Verdict d'une fumée -----------------------------------------------------------------

def _fumee(**autres):
    return [{"id": i, "statut": autres.get(i, "vert")} for i in IDS]


@pytest.mark.parametrize("epreuves, attendu", [
    (_fumee(), ("vert", None)),
    (_fumee(a1="rouge"), ("rouge", "a1")),
    (_fumee(a1="invalide"), ("invalide", None)),
    (_fumee(chantiers="invalide", objets="rouge"), ("rouge", "objets")),     # un rouge après une invalide l'emporte
    (_fumee(rtf="invalide", namespace="non_lance", conversation="non_lance"), ("invalide", None)),
])
def test_verdict_d_une_fumee(epreuves, attendu):
    assert rapport.verdict(epreuves) == attendu


def test_une_selection_n_est_pas_une_fumee_interrompue():
    jouees = [{"id": i, "statut": "vert"} for i in ("image", "demarrage", "rtf", "a1")]
    assert rapport.verdict(jouees) == ("vert", None)


def test_facultative_non_lancee_laisse_la_fumee_verte():
    ep = _fumee()[:-1] + [{"id": "conversation", "statut": "non_lance", "facultative": True}]
    assert rapport.verdict(ep) == ("vert", None)


def test_une_invalide_n_est_ni_derniere_verte_ni_un_rouge_pour_due():
    invalide = {"id": "i", "sha": "aaa", "sha_complet": "a" * 40, "verdict": "invalide",
                "fin": "2026-11-25T22:00:00+01:00", "essai": False}
    assert fp.dernier_vert([invalide]) is None
    # Aucun appel git pour une invalide : le dépôt peut ne pas exister.
    assert fp.rouges_sur_code("/nulle-part", [invalide], None, "a" * 40) == 0


def test_page_d_une_fumee_invalide_pastille_orange():
    res = {"id": "2026-11-25-2200", "debut": "2026-11-25T22:00:00+01:00", "verdict": "invalide",
           "epreuves": _fumee(a1="invalide")}
    page = fp.rendre_page(res)
    assert '<div class="bandeau b-invalide"><strong><span class="verdict invalide">invalide</span></strong> INVALIDE :' in page
    assert ".orange, .invalide { background:var(--orange); }" in page
    assert ".bandeau.b-invalide { border-left-color:var(--orange); }" in page


# --- 5. Rejeu --------------------------------------------------------------------------------

def _chaud_pendant(script, fois):
    """86 °C pendant les `fois` premiers lancements de `script`, 60 °C sinon."""
    return lambda sy: 86.0 if sy.en_cours == script and sy.lances.count(script) <= fois else 60.0


def test_invalide_par_la_chaleur_rejouee_seule_puis_verte(tmp_path):
    sy = Faux(chaud=_chaud_pendant("validate-jeu-a1.sh", 2))
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, ["a1", "objets"]))
    assert statuts(r) == {"image": "vert", "demarrage": "vert", "rtf": "vert", "a1": "vert", "objets": "vert"}
    assert sy.lances == ["validate-jeu-a1.sh"] * 3 + ["validate-objets.sh"]   # a1 seule, rejouée deux fois
    assert sy.tues == ["validate-jeu-a1.sh"] * 2
    assert r[3]["detail"] == "vert — après 2 rejeu(x)"
    assert [n for n in f.notes if "rejouée seule" in n] == [
        "a1 invalide (invalide : chaleur : paquet CPU à 86 °C pendant l'épreuve) : rejouée seule (1/2)",
        "a1 invalide (invalide : chaleur : paquet CPU à 86 °C pendant l'épreuve) : rejouée seule (2/2)"]
    assert len(sy.ups()) == 4   # sim du démarrage (partagée par a1), puis une sim neuve par rejeu, puis objets


# T116 (10/12) : une page scène restée ouverte prend l'écriture du pont web dès le démarrage de la
# sim ; sono et audio sortaient ROUGES (fumées du 09/12 22:14 et 23:30). C'est le banc, pas Didier.
AUTH_PAGE = ("[web_bridge-12] [INFO] [1796855640.123456789] [didier.web_bridge_node]: "
             "auth web acceptée id=7 writer=True\n")   # 1796855640 = 2026-12-09 22:34 UTC
PAGE_OUVERTE = "PRÉCONDITION : CLIENT WEB EXTÉRIEUR, le 1er client n'a pas la main (une page scène est ouverte ?)\n"


class FauxPageOuverte(Faux):
    """Le journal du robot montre une page scène qui a pris l'écriture avant toute épreuve."""

    def sortie(self, cmd, *a, **k):
        if list(cmd[:2]) == ["docker", "logs"] and cmd[-1] == "didier-sim-robot":
            self.cmds.append(list(cmd))
            return 0, "Summary: 5 packages finished [1min]\n" + AUTH_PAGE
        return super().sortie(cmd, *a, **k)


@pytest.fixture
def utc(monkeypatch):
    monkeypatch.setenv("TZ", "UTC")
    import time
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_heure_du_client_exterieur_lue_au_journal_du_robot(utc):
    script = "[web_bridge-12] [INFO] [1796855700.5] [didier.web_bridge_node]: auth web acceptée id=9 writer=False\n"
    assert epreuve.heure_client_exterieur(AUTH_PAGE + script) == "22:34"
    assert epreuve.heure_client_exterieur(script) is None


@pytest.mark.parametrize("script", ["validate-sono.sh", "validate-audio.sh"])
def test_page_scene_ouverte_invalide_jamais_rouge_ni_rejouee(tmp_path, utc, script):
    ep_id = next(e.id for e in PLAN if e.script == script)
    sy = FauxPageOuverte(comptes={script: [(PAGE_OUVERTE, 2)]})
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, [ep_id]))
    assert r[-1]["id"] == ep_id and r[-1]["statut"] == "invalide"
    assert r[-1]["detail"] == ("invalide : une page scène est ouverte (client web extérieur connecté à 22:34) "
                               "— fermer l'onglet et rejouer")
    assert sy.lances == [script]   # rejouer n'y changerait rien : la page se reconnecte seule
    assert f.notes.count("client web extérieur connecté au pont web à 22:34 avant toute épreuve (page scène "
                         "ouverte ?) : sono et audio seront invalides — fermer l'onglet") == 1
    assert rapport.verdict(r)[0] == "invalide"


def test_les_deux_scripts_portent_la_marque_de_la_page_ouverte():
    for script in ("validate-sono.sh", "validate-audio.sh"):
        assert epreuve.MARQUE_CLIENT_EXTERIEUR in (SIM / script).read_text(encoding="utf-8")


def test_un_rejeu_ecrit_ses_captures_dans_son_propre_dossier(tmp_path):
    """30/11 : le rejeu écrivait dans le dossier du passage avorté et comptait ses mesures (chantiers
    19/21 : 21 consignes pour 11 lubies). Un dossier de captures par ESSAI, jamais par épreuve."""
    sy = Faux(chaud=_chaud_pendant("validate-jeu-a1.sh", 2))
    f = contexte(tmp_path, sy)
    epreuve.derouler(f, plans.choisir(PLAN, ["a1"]))
    caps = [c for c in sy.captures if c]
    assert len(caps) == 3 and len(set(caps)) == 3   # trois essais, trois dossiers
    assert caps[0].endswith("-a1") and caps[1].endswith("-a1-essai2") and caps[2].endswith("-a1-essai3")


def test_deux_rejeux_au_plus_puis_invalide(tmp_path):
    sy = Faux(chaud=_chaud_pendant("validate-jeu-a1.sh", 99))
    r = epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["a1"]))
    assert sy.lances == ["validate-jeu-a1.sh"] * 3
    assert r[-1]["statut"] == "invalide"
    assert r[-1]["detail"] == "invalide : chaleur : paquet CPU à 86 °C pendant l'épreuve — après 2 rejeu(x)"


def test_un_rouge_banc_sain_n_est_jamais_rejoue(tmp_path):
    sy = Faux(chaud=lambda sy: 60.0, comptes={"validate-jeu-a1.sh": [(ligne("a1", 13, 1), 1)]})
    r = epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["a1"]))
    assert sy.lances == ["validate-jeu-a1.sh"]
    assert (r[-1]["statut"], r[-1]["ok"], r[-1]["ko"]) == ("rouge", 13, 1)


def test_88_degres_arrete_toute_la_fumee(tmp_path):
    sy = Faux(chaud=lambda sy: 88.5 if sy.en_cours == "validate-jeu-a1.sh" else 60.0)
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, ["a1", "objets"]))
    assert statuts(r)["a1"] == "invalide" and statuts(r)["objets"] == "non_lance"
    assert "validate-objets.sh" not in sy.lances
    assert "chaleur : paquet CPU ≥ 88 °C, fumée arrêtée (jamais au-delà de 90 °C)" in f.notes


def test_temps_reel_trop_bas_deux_fois_invalide_et_bloque(tmp_path):
    sy = Faux()
    reponse = sy.sortie
    sy.sortie = lambda cmd, **k: (0, "RTF=0.700 messages=300\n") if "python3 - rtf" in " ".join(cmd) else reponse(cmd, **k)
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, ["namespace"]))
    assert statuts(r) == {"image": "vert", "demarrage": "vert", "rtf": "invalide", "namespace": "non_lance"}
    assert r[2]["detail"] == "invalide : temps réel 0.700 < 0.8 deux fois, à 2 min d'écart (PC trop occupé)"
    assert sy.lances == []
    assert rapport.verdict(r) == ("invalide", None)


# --- 6. Bloquants ------------------------------------------------------------------------------

def _deux_rouges():
    """corps_sur rouge au 1er lancement ET au rejeu (T11 : une bloquante rouge est rejouée une fois)."""
    return {"validate-corps-sur.sh": [(ligne("corps_sur", 24, 1), 1), (ligne("corps_sur", 23, 2), 1)]}


def test_rouge_de_corps_sur_bloque_les_suivantes(tmp_path, secrets):
    sy = Faux(comptes=_deux_rouges())
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, PLAN)
    s = statuts(r)
    assert s["corps_sur"] == "rouge"
    assert [s[i] for i in ("pannes", "chantiers", "a1", "objets", "conversation")] == ["non_lance"] * 5
    assert r[-1]["detail"] == "non lancée : « corps_sur » n'est pas verte"
    assert sy.lances[-2:] == ["validate-corps-sur.sh"] * 2   # rejouée UNE fois, seule ; rien derrière
    assert (r[10]["ok"], r[10]["ko"]) == (23, 2) and r[10]["detail"] == "rouge aussi au rejeu"
    assert "corps_sur rouge (compteur faux) : bloquante, rejouée une fois seule" in f.notes


def test_bloquante_rouge_puis_verte_au_rejeu_la_fumee_continue_et_le_dit(tmp_path, secrets):
    sy = Faux(comptes={"validate-corps-sur.sh": [(ligne("corps_sur", 24, 1), 1)]})   # 2e lancement : vert
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, PLAN)
    assert set(statuts(r).values()) == {"vert"}
    assert r[10]["id"] == "corps_sur" and r[10]["detail"] == "rouge puis verte au rejeu (instable)"
    assert sy.lances.count("validate-corps-sur.sh") == 2 and "validate-conversation.sh" in sy.lances
    assert "corps_sur : rouge puis verte au rejeu — à voir comme instable" in f.notes
    assert rapport.verdict(r) == ("vert", None)


def test_rejeu_d_une_bloquante_rouge_attend_le_paquet_sous_80_degres(tmp_path, secrets, monkeypatch):
    # mêmes gardes qu'un rejeu d'invalide : refroidir() est appelé avant le rejeu, jamais avant le 1er essai à froid.
    appels = []
    monkeypatch.setattr(epreuve, "refroidir", lambda f: appels.append(f.sy.lances.count("validate-corps-sur.sh")) or True)
    sy = Faux(comptes={"validate-corps-sur.sh": [(ligne("corps_sur", 24, 1), 1)]})
    epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["corps_sur"]))
    assert sy.lances.count("validate-corps-sur.sh") == 2
    assert appels == [1]   # une seule fois, quand le 1er lancement a eu lieu et pas le rejeu
    assert len(sy.ups()) == 2   # sim du démarrage (partagée), puis une sim NEUVE pour le rejeu (corps sûr verrouillé)


def test_une_rouge_non_bloquante_n_est_pas_rejouee_meme_en_tout(tmp_path):
    sy = Faux(comptes={"validate-jeu-a1.sh": [(ligne("a1", 12, 2), 1)]})
    r = epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["a1"]), tout=True)
    assert sy.lances == ["validate-jeu-a1.sh"] and statuts(r)["a1"] == "rouge"


def test_tout_lance_les_bloquees_non_probantes_jamais_vertes(tmp_path, secrets):
    sy = Faux(comptes=_deux_rouges())
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, PLAN, tout=True)
    s = statuts(r)
    assert s["corps_sur"] == "rouge"
    assert [s[i] for i in IDS[11:]] == ["non_probante"] * 7   # pannes, chantiers, a1, bugs, telecommande, objets, conversation
    assert sy.lances[-7:] == ["validate-rehearsal-faults.sh", "validate-rehearsal-chantiers.sh", "validate-jeu-a1.sh",
                              "validate-bugs.sh", "validate-telecommande.sh", "validate-objets.sh", "validate-conversation.sh"]
    a1 = next(e for e in r if e["id"] == "a1")
    assert (a1["constat"], a1["bloquee_par"], a1["ok"], a1["attendu"]) == ("vert", "corps_sur", 18, 18)
    assert a1["detail"] == "non probante (bloquée par corps_sur) — constat : vert 18/18"
    assert "vert" not in [e["statut"] for e in r[11:]]
    assert rapport.verdict(r) == ("rouge", "corps_sur")


def test_tout_non_probante_une_rouge_reste_non_probante_et_ne_bloque_pas_davantage(tmp_path, secrets):
    comptes = {**_deux_rouges(), "validate-jeu-a1.sh": [(ligne("a1", 12, 2), 1)]}
    r = epreuve.derouler(contexte(tmp_path, Faux(comptes=comptes)), PLAN, tout=True)
    a1 = next(e for e in r if e["id"] == "a1")
    assert (a1["statut"], a1["constat"]) == ("non_probante", "rouge")
    assert next(e for e in r if e["id"] == "objets")["statut"] == "non_probante"


def test_tout_ne_force_ni_le_socle_ni_l_arret_a_88_degres(tmp_path):
    # rtf invalide (temps réel) : la sim ne sert à rien, rien n'est lancé même en --tout
    sy = Faux()
    reponse = sy.sortie
    sy.sortie = lambda cmd, **k: (0, "RTF=0.700 messages=300\n") if "python3 - rtf" in " ".join(cmd) else reponse(cmd, **k)
    r = epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["namespace"]), tout=True)
    assert statuts(r)["namespace"] == "non_lance" and sy.lances == []
    # 88 °C : arrêt de TOUT, même en --tout
    sy = Faux(chaud=lambda sy: 88.5 if sy.en_cours == "validate-jeu-a1.sh" else 60.0)
    r = epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["a1", "objets"]), tout=True)
    assert statuts(r)["objets"] == "non_lance" and "validate-objets.sh" not in sy.lances


def test_tout_88_degres_pendant_une_non_probante_arrete_les_suivantes(tmp_path, secrets):
    sy = Faux(chaud=lambda sy: 88.5 if sy.en_cours == "validate-rehearsal-faults.sh" else 60.0, comptes=_deux_rouges())
    r = epreuve.derouler(contexte(tmp_path, sy), PLAN, tout=True)
    s = statuts(r)
    assert s["pannes"] == "invalide" and [s[i] for i in IDS[12:]] == ["non_lance"] * 6
    assert "validate-rehearsal-chantiers.sh" not in sy.lances


def test_tout_une_bloquante_du_socle_rouge_ne_lance_rien_derriere(tmp_path):
    sy = Faux()
    reponse = sy.sortie
    sy.sortie = lambda cmd, **k: (0, "RTF=0.0 messages=0\n") if "python3 - rtf" in " ".join(cmd) else reponse(cmd, **k)
    r = epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["namespace"]), tout=True)
    assert statuts(r)["rtf"] == "rouge" and statuts(r)["namespace"] == "non_lance" and sy.lances == []


def test_une_non_probante_sans_rouge_ne_rend_jamais_la_fumee_verte():
    ep = _fumee()[:-1] + [{"id": "conversation", "statut": "non_probante"}]
    assert rapport.verdict(ep) == ("rouge", None)


def test_page_et_historique_d_une_fumee_avec_non_probantes():
    ep = _fumee(corps_sur="rouge", a1="non_probante")
    res = {"id": "2026-11-30-0022", "debut": "2026-11-30T00:22:00+01:00", "verdict": "rouge", "bloquant": "corps_sur",
           "epreuves": ep}
    page = fp.rendre_page(res)
    assert '<span class="verdict non_probante">non probante</span>' in page
    assert "les suivantes ont été lancées quand même (--tout), à titre d&#x27;information seulement : NON PROBANTES" in page
    assert "n&#x27;ont pas été lancées" not in page
    assert fp.score({"statut": "non_probante", "ok": 18, "attendu": 18}) == "non_probante 18/18"
    assert statut.resume({"verdict": "rouge", "epreuves": [{"statut": "rouge"}, {"statut": "non_probante"}],
                          "duree_s": 600}, 17) == \
        "rouge : 0 vertes, 1 rouges, 0 invalides, 0 non lancées, 1 non probantes (2 sur 17 du plan), 10 min"


def test_rouge_de_a1_n_empeche_pas_objets(tmp_path, secrets):
    sy = Faux(comptes={"validate-jeu-a1.sh": [(ligne("a1", 12, 2), 1)]})
    r = epreuve.derouler(contexte(tmp_path, sy), PLAN)
    s = statuts(r)
    assert (s["a1"], s["objets"], s["conversation"]) == ("rouge", "vert", "vert")
    assert sy.lances[-2:] == ["validate-objets.sh", "validate-conversation.sh"]
    assert rapport.verdict(r) == ("rouge", "a1")


# --- 7. Regroupement des sims ---------------------------------------------------------------

def test_le_plan_actuel_donne_les_demarrages_de_sim_graves(tmp_path, secrets):
    # Le compte de sims gravé ci-dessous est celui d'aujourd'hui (9 depuis B2 bis).
    sy = Faux()
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, PLAN)
    assert set(statuts(r).values()) == {"vert"}
    # F2 (28/11) : 7 depuis V-R2 (pannes), qui a sa sim (scénario « demo ») entre corps_sur et chantiers ;
    # L4a-2 : 8, la télécommande (sim neuve, GO lance la séance) entre a1 et objets.
    # B2 bis : 9, les bugs (sim neuve : B7 veut un sélecteur qui n'a vu aucun bug) après a1.
    assert len(sy.ups()) == 9 and f.sim.demarrages == 9
    # Seule la dernière (conversation) porte la surcouche de la tête.
    assert ["docker-compose.tete.yml" in c for c in sy.ups()] == [False] * 8 + [True]
    assert sy.lances == SCRIPTS                          # dans l'ordre du plan (parc_sim, D6)
    # L5-3 : chaque régie part du launch du sélecteur (régisseur + jeu_node), jamais du régisseur seul.
    assert not [c for c in sy.cmds if "rehearsal.launch.py" in " ".join(c)]
    regies = [c[-1] for c in sy.cmds if "jeu.launch.py" in " ".join(c)]
    assert all(re.search(r"&& ros2 launch didier_jeu jeu\.launch\.py route:=chantiers scenario:=\S+$", x) for x in regies)
    assert [re.search(r"scenario:=\S+$", x).group(0) for x in regies] == [
        "scenario:=demo", "scenario:=chantiers", "scenario:=jeu-a1", "scenario:=jeu-a1",
        "scenario:=jeu-a1", "scenario:=jeu-a1", "scenario:=jeu-a1"]
    # Et la régie n'est prête qu'avec jeu_node vivant (relecture L5-3) : sondé après chaque lancement.
    sondes = [c[-1] for c in sy.cmds if c[-3:-1] == ["pgrep", "-f"]]
    assert sondes.count("lib/didier_jeu/jeu_node") == len(regies) == 7


# --- 8. Empreinte d'image -----------------------------------------------------------------------

def _arbre(tmp_path):
    a = tmp_path / "arbre"
    (a / "machines/sim/monde").mkdir(parents=True)
    (a / "machines/sim/docker-compose.yml").write_text("services: {}\n")
    (a / "machines/sim/monde/Dockerfile").write_text("FROM ros:jazzy\n")
    return a


def test_empreinte_stable_et_gravee(tmp_path):
    a = _arbre(tmp_path)
    assert images.empreinte(a, ("machines/sim",)) == \
        "8447a24c02f1bf041677b623d2327edb1913dbebbd5532e8356c41583ab6b6a7"
    (a / "machines/sim/__pycache__").mkdir()
    (a / "machines/sim/__pycache__/x.pyc").write_bytes(b"\0")
    (a / "packages").mkdir()
    (a / "packages/hors-liste.txt").write_text("rien\n")
    assert images.empreinte(a, ("machines/sim",)) == \
        "8447a24c02f1bf041677b623d2327edb1913dbebbd5532e8356c41583ab6b6a7"


def test_empreinte_change_si_un_fichier_change(tmp_path):
    a = _arbre(tmp_path)
    avant = images.empreinte(a, ("machines/sim",))
    (a / "machines/sim/monde/Dockerfile").write_text("FROM ros:jazzy-ros-base\n")
    assert images.empreinte(a, ("machines/sim",)) != avant
    (a / "machines/sim/monde/Dockerfile").write_text("FROM ros:jazzy\n")
    assert images.empreinte(a, ("machines/sim",)) == avant


def test_image_a_jour_reutilisee_sinon_seule_reconstruite_avec_etiquette(tmp_path):
    sy = Faux()
    f = contexte(tmp_path, sy)
    voulues = {s: images.empreinte(f.arbre, images.COMMUN + c) for s, c in images.PAR_IMAGE.items()}
    sy.etiquettes = {"didier-sim/{}:local".format(s): e for s, e in voulues.items() if s != "robot"}
    r = images.phase(f)
    assert (r["statut"], r["detail"]) == ("vert", "reconstruite(s) : robot")
    assert sy.builds()[0][-2:] == ["build", "robot"]
    assert '  robot:\n    build:\n      labels:\n        didier.empreinte: "' in (f.tmp / "docker-compose.empreinte.yml").read_text()
    sy.etiquettes["didier-sim/robot:local"] = voulues["robot"]
    assert images.phase(f)["detail"] == (f"les {len(SERVICES_SIM)} images portent l'empreinte de cette révision : "
                                         "réutilisées")
    assert len(sy.builds()) == 1


# --- 9. Hors ligne -------------------------------------------------------------------------------

def test_hors_ligne_aucun_build_et_conversation_non_lancee(tmp_path, secrets):
    sy = Faux(en_ligne=False)
    f = contexte(tmp_path, sy, hors_ligne=True)
    sy.etiquettes = {"didier-sim/{}:local".format(s): images.empreinte(f.arbre, images.COMMUN + c)
                     for s, c in images.PAR_IMAGE.items()}
    r = epreuve.derouler(f, PLAN)
    assert sy.builds() == []
    assert r[-1] == {"id": "conversation", "statut": "non_lance", "facultative": True,
                     "detail": "non lancée (hors ligne)", "duree_s": 0}
    assert "validate-conversation.sh" not in sy.lances
    assert rapport.verdict(r) == ("vert", None)
    assert len(sy.ups()) == 8   # 9 démarrages du plan, moins celui de la conversation (F2 : + pannes ; L4a-2 : + telecommande ; B2 bis : + bugs)


# --- --reprendre (ajout du 25/11, demandé par David) --------------------------------------------

PETIT_PLAN = "".join('[[epreuve]]\nid = "{}"\ntype = "interne"\n{}\n'.format(i, "" if i == "image" else
                     'sim = { monde = "chantiers" }\n') for i in ("image", "demarrage", "rtf")) + "".join(
    '[[epreuve]]\nid = "{}"\nscript = "{}"\nattendu = {}\nmotif = "{}"\ndelai_s = 60\nsim = {{ monde = "chantiers" }}\n'
    .format(e.id, e.script, e.attendu, e.motif) for e in PLAN if e.id in ("namespace", "catalogue", "edition", "machines", "audio"))


@pytest.fixture
def banc(tmp_path, monkeypatch):
    """main() de bout en bout sur des chemins à nous ; plan réduit à 5 épreuves script."""
    (tmp_path / "plan.toml").write_text(PETIT_PLAN)
    monkeypatch.setattr(plans, "PLAN", tmp_path / "plan.toml")
    (tmp_path / "arbre").mkdir()
    (tmp_path / "arbre" / ".git").write_text("gitdir: ailleurs\n")
    (tmp_path / "xauth").write_text("")
    sy = Faux()
    sy.env.update(FUMEE_DEPOT=str(tmp_path / "depot"), FUMEE_SORTIE=str(tmp_path / "pages"),
                  FUMEE_ETAT=str(tmp_path / "etat"), FUMEE_BRUT=str(tmp_path / "brut"),
                  FUMEE_ARBRE=str(tmp_path / "arbre"), FUMEE_SIM_OCCUPEE=str(tmp_path / "sim-occupee"),
                  DIDIER_SIM_JOURNAUX=str(tmp_path / "sim"), FUMEE_COMMIT="0", XAUTHORITY=str(tmp_path / "xauth"))
    return sy, tmp_path


def _ancienne(tmp_path, sha):
    d = tmp_path / "brut" / "2026-11-25-0100"
    d.mkdir(parents=True)
    ep = [{"id": i, "statut": "vert", "detail": "gardée"} for i in ("image", "demarrage", "rtf")] + [
        {"id": "namespace", "statut": "vert", "ok": 5, "attendu": 5, "ko": 0, "detail": "gardée"},
        {"id": "catalogue", "statut": "rouge", "ok": 3, "attendu": 4, "ko": 1},
        {"id": "edition", "statut": "vert", "ok": 13, "attendu": 13, "ko": 0, "detail": "gardée"},
        {"id": "machines", "statut": "invalide", "detail": "invalide : chaleur"},
        {"id": "audio", "statut": "vert", "ok": 10, "attendu": 10, "ko": 0, "detail": "gardée"}]
    (d / "resultat.json").write_text(json.dumps({"id": "2026-11-25-0100", "sha_complet": sha,
                                                 "fin": "2026-11-25T02:00:00+01:00", "epreuves": ep}))


def test_reprendre_garde_les_vertes_et_ne_rejoue_que_le_reste(banc):
    sy, tmp_path = banc
    _ancienne(tmp_path, sy.sha)
    assert programme.main(["--reprendre"], sy=sy) == 0
    assert sy.lances == ["validate-catalogue.sh", "validate-machines.sh"]
    nouveaux = [p for p in (tmp_path / "brut").glob("*/resultat.json") if p.parent.name != "2026-11-25-0100"]
    assert len(nouveaux) == 1
    res = json.loads(nouveaux[0].read_text())
    assert [e["id"] for e in res["epreuves"]] == ["image", "demarrage", "rtf", "namespace", "catalogue",
                                                  "edition", "machines", "audio"]
    assert [e.get("detail") == "gardée" for e in res["epreuves"]] == [False, False, False, True, False, True, False, True]
    assert res["verdict"] == "vert" and res["reprise_de"] == "2026-11-25-0100"
    assert res["essai"] is False                         # la fusion couvre tout le plan
    assert "reprise de la fumée 2026-11-25-0100 : 3 épreuves gardées" in res["notes"]


def test_reprendre_une_autre_revision_est_refuse(banc, capsys):
    sy, tmp_path = banc
    _ancienne(tmp_path, "f" * 40)
    assert programme.main(["--reprendre"], sy=sy) == 2
    assert "rien à reprendre pour ce sha (c0ffee0)" in capsys.readouterr().err
    assert sy.lances == [] and sy.ups() == []


def test_epreuve_inconnue_refusee_avant_toute_commande(banc, capsys):
    sy, _ = banc
    assert programme.main(["--epreuves", "namespace,zz"], sy=sy) == 2
    assert capsys.readouterr().err.strip() == ("fumée : épreuve(s) inconnue(s) : zz ; ids valides : image, "
                                               "demarrage, rtf, namespace, catalogue, edition, machines, audio")
    assert sy.cmds == []


def test_fumee_complete_de_bout_en_bout_ecrit_la_page_et_rend_le_verrou(banc):
    sy, tmp_path = banc
    assert programme.main(["--epreuves", "edition"], sy=sy) == 0
    assert sy.lances == ["validate-data-edit.sh"]
    ligne_h = json.loads((tmp_path / "pages" / "historique.jsonl").read_text().splitlines()[-1])
    assert list(ligne_h) == list(fp.CHAMPS_HISTORIQUE)
    assert ligne_h["epreuves"]["edition"] == "vert 13/13" and ligne_h["verdict"] == "vert"
    # Bilan L3d : les dossiers de journaux du compose, créés avant `up` (sinon Docker les crée root).
    assert sorted(p.name for p in (tmp_path / "sim").iterdir()) == sorted(
        ["log"] + [f"log-{s}" for s in JOURNAUX_PROPRES])
    assert ligne_h["essai"] is True                      # partielle : jamais la « dernière verte »
    assert fp.dernier_vert(fp.lire_resultats(tmp_path / "pages")) is None
    assert not (tmp_path / "sim-occupee").exists()      # notre « fumee HH:MM », retiré à la fin
    assert sy.sim_up is False                            # sim arrêtée


def test_un_essai_n_ecrit_jamais_dans_docs_fumee_du_depot(banc, monkeypatch):
    # 26/11 : la 1re vraie fumée F1 (--essai) avait écrit page et historique dans le checkout de
    # David. Sans FUMEE_SORTIE, un essai écrit sous ~/tmp/didier/fumee-essais, jamais dans le dépôt.
    sy, tmp_path = banc
    del sy.env["FUMEE_SORTIE"]
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    programme.main(["--essai"], sy=sy)
    assert not (tmp_path / "depot" / "docs" / "fumee").exists()
    assert list((tmp_path / "maison" / "tmp" / "didier" / "fumee-essais").glob("*.html"))


def test_le_plan_vient_de_la_revision_testee(banc):
    # 26/11 : la fumée de la branche S1 lisait le plan du checkout du programme (main) : A1 rendue
    # « rouge 17/14 » alors que la branche attendait 17. Le plan de l'arbre testé fait foi.
    sy, tmp_path = banc
    d = tmp_path / "arbre" / "machines" / "sim" / "fumee"
    d.mkdir(parents=True)
    (d / "plan.toml").write_text(PETIT_PLAN.replace('id = "audio"\nscript = "validate-audio.sh"\nattendu = 10',
                                                     'id = "audio"\nscript = "validate-audio.sh"\nattendu = 99'))
    assert 'attendu = 99' in (d / "plan.toml").read_text()
    programme.main(["--essai"], sy=sy)
    res = json.loads(next((tmp_path / "brut").glob("*/resultat.json")).read_text())
    audio = next(e for e in res["epreuves"] if e["id"] == "audio")
    assert audio["attendu"] == 99 and audio["statut"] == "rouge"


def test_sigterm_arrete_la_sim_sans_recolte():
    # 26/11 : systemctl stop tuait la récolte avant le `down` ; la sim et le verrou restaient.
    from fumee.sim import Sim
    appels = []

    class S:
        vivante = True
        compose = lambda self, *a: appels.append(("compose",) + a)
        recolter = lambda self, nom: appels.append(("recolter", nom))
        sy = type("Sy", (), {"sortie": lambda self, cmd: appels.append(tuple(cmd)) or (0, "")})()
    s = S()
    Sim.arreter_sans_recolte(s)
    assert appels[0] == ("compose", "down", "-t", "5") and ("recolter", "fin") not in appels
    assert s.vivante is False


# 29/11 : preparer(ep) arrêtait la sim PRÉCÉDENTE sous le nom de la NOUVELLE épreuve. À la fumée de
# main de 03:51, le journal du nœud chat de « conversation » (la cause du rouge D1) était dans
# conteneur-fin.tar.gz, et conteneur-conversation.tar.gz portait celui de « objets ».

class _SimFausse:
    """Juste ce que preparer/arreter/recolter lisent ; `appels` note compose et recolter."""

    def __init__(self, tmp_path, servies=()):
        from fumee.sim import CONTENEURS
        self.appels, self.vivante, self.cle, self.servie, self.sondee = [], True, ("m", "r", True, True), True, True
        self.servies = list(servies)
        self.f = type("F", (), {"rtf_exige": False, "tmp": tmp_path, "jdir": tmp_path, "notes": []})()
        self.sy = type("Sy", (), {"sortie": lambda _s, cmd, **k: (0, "\n".join(CONTENEURS))})()

    def compose(self, *a):
        self.appels.append(("compose",) + a)

    def recolter(self, nom):
        self.appels.append(("recolter", nom))


def test_l_archive_porte_les_epreuves_que_la_sim_a_servies(tmp_path):
    from fumee.sim import Sim
    s = _SimFausse(tmp_path)
    for ident in ("rtf", "conversation", "conversation"):
        ep = type("Ep", (), {"id": ident, "sim": {}, "cle_sim": s.cle})()
        assert Sim.preparer(s, ep) is None
    assert s.servies == ["rtf", "conversation"]
    Sim.arreter(s, "objets")                   # l'épreuve SUIVANTE demande une autre sim
    assert ("recolter", "rtf+conversation") in s.appels
    assert ("recolter", "objets") not in s.appels


def test_sim_qui_n_a_rien_servi_garde_le_nom_donne(tmp_path):
    from fumee.sim import Sim
    s = _SimFausse(tmp_path)
    Sim.arreter(s, "conversation")             # démarrage raté : aucune épreuve servie
    assert ("recolter", "conversation") in s.appels


def test_la_recolte_garde_le_journal_vision_et_n_ecrase_rien(tmp_path):
    import tarfile
    from fumee.sim import Sim
    s = _SimFausse(tmp_path)
    Sim.recolter(s, "conversation")
    Sim.recolter(s, "conversation")            # rejeu de la même épreuve sur une sim neuve
    archives = sorted(x.name for x in tmp_path.glob("conteneur-*.tar.gz"))
    assert archives == ["conteneur-conversation-2.tar.gz", "conteneur-conversation.tar.gz"]
    with tarfile.open(tmp_path / "conteneur-conversation.tar.gz") as tar:
        assert "./vision-docker.log" in tar.getnames(), "le journal du nœud chat est dans le brut"


# --- 10. Régime sobre : profil fixe et courbe forte des ventilateurs (06/12) --------------------
# Décision de David du 06/12 : plus de bascule vers `performance` à chaud (réglage « auto » du 28/11
# supprimé), `balanced` fixe toute la fumée, courbe forte des ventilateurs posée au départ et rendue
# à l'identique sur CHAQUE chemin de sortie. Le faux powerprofilesctl est SEUL dans le PATH (le vrai,
# dans /usr/bin, y est introuvable) : il note ses appels et garde « son » profil dans un fichier ;
# FAUX_PPC_ECHEC="<arguments>" fait échouer cet appel-là. N'utilise que des commandes internes de bash.
FAUX_PPC = ('#!/bin/bash\necho "$*" >>"$FAUX_PPC_APPELS"\n[ "${FAUX_PPC_ECHEC:-}" = "$*" ] && exit 1\n'
            'case "$1" in get) echo "$(<"$FAUX_PPC_ETAT")" ;; set) echo "$2" >"$FAUX_PPC_ETAT" ;; esac\nexit 0\n')

# Le faux asusctl (même principe, en Python : la conversion % → 0-255 d'asusctl) : état des trois
# courbes du profil balanced dans un JSON, appels notés SANS « fan-curve --mod-profile balanced »,
# FAUX_ASUS_ECHEC="<arguments>" fait échouer cet appel-là, FAUX_ASUS_ACTIVE=1 imite un micrologiciel
# qui active une courbe dès qu'on l'écrit. Sortie au format réel d'asusctl 6 (relevé le 06/12).
FAUX_ASUS = r"""import json, os, sys
a = sys.argv[1:]
reste = " ".join(a[3:]) if a[:3] == ["fan-curve", "--mod-profile", "balanced"] else " ".join(a)
open(os.environ["FAUX_ASUS_APPELS"], "a").write(reste + "\n")
if os.environ.get("FAUX_ASUS_ECHEC") == reste or a[:3] != ["fan-curve", "--mod-profile", "balanced"]:
    sys.exit(1)
etat = json.load(open(os.environ["FAUX_ASUS_ETAT"]))
o = dict(zip(a[3::2], a[4::2]))
if not o:
    print("\nFan curves for Balanced\n\n[")
    for v, c in etat.items():
        print("    (\n        fan: {},\n        pwm: ({}),\n        temp: ({}),\n        enabled: {},\n    ),".format(
            v.upper(), ", ".join(map(str, c["pwm"])), ", ".join(map(str, c["temp"])), str(c["on"]).lower()))
    print("]")
    sys.exit(0)
c = etat[o["--fan"]]
if "--data" in o:
    points = [x.split("c:") for x in o["--data"].split(",")]
    c["temp"] = [int(t) for t, _ in points]
    c["pwm"] = [round(int(v[:-1]) * 255 / 100) if v.endswith("%") else int(v) for _, v in points]
    c["on"] = c["on"] or os.environ.get("FAUX_ASUS_ACTIVE") == "1"
if "--enable-fan-curve" in o:
    c["on"] = o["--enable-fan-curve"] == "true"
json.dump(etat, open(os.environ["FAUX_ASUS_ETAT"], "w"))
"""
# Les courbes balanced du portable de David relevées le 06/12 (asusctl fan-curve --mod-profile balanced).
ORIGINE_ASUS = {"cpu": {"pwm": [2, 22, 28, 38, 48, 63, 79, 99], "temp": [50, 62, 66, 70, 74, 78, 82, 86], "on": False},
                "gpu": {"pwm": [2, 33, 43, 51, 61, 76, 91, 112], "temp": [50, 62, 66, 70, 74, 78, 82, 86], "on": False},
                "mid": {"pwm": [2, 15, 33, 51, 51, 51, 71, 96], "temp": [50, 62, 66, 70, 74, 78, 82, 86], "on": False}}
FORTE = "30c:20%,50c:30%,60c:45%,70c:70%,75c:90%,80c:100%,85c:100%,90c:100%"
# La trace de l'origine au journal, AVANT toute écriture (seul recours après un SIGKILL).
ORIGINE_JOURNAL = ("ventilateurs : origine relevée (balanced) : cpu 50c:2,62c:22,66c:28,70c:38,74c:48,78c:63,82c:79,86c:99 "
                   "désactivée, gpu 50c:2,62c:33,66c:43,70c:51,74c:61,78c:76,82c:91,86c:112 désactivée")
# Appels d'une fumée qui pose puis rend : relevé, pose (valeurs puis activation, cpu puis gpu), rendu
# (valeurs d'origine BRUTES puis activation d'origine), relecture de contrôle.
APPELS_POSE = ["", "--fan cpu --data " + FORTE, "--fan cpu --enable-fan-curve true",
               "--fan gpu --data " + FORTE, "--fan gpu --enable-fan-curve true"]
APPELS_RENDU = ["--fan cpu --data 50c:2,62c:22,66c:28,70c:38,74c:48,78c:63,82c:79,86c:99",
                "--fan cpu --enable-fan-curve false",
                "--fan gpu --data 50c:2,62c:33,66c:43,70c:51,74c:61,78c:76,82c:91,86c:112",
                "--fan gpu --enable-fan-curve false", ""]


@pytest.fixture
def ppc(tmp_path):
    bin_ = tmp_path / "faux-bin"
    bin_.mkdir(exist_ok=True)
    (bin_ / "powerprofilesctl").write_text(FAUX_PPC)
    (bin_ / "powerprofilesctl").chmod(0o755)
    (tmp_path / "ppc-etat").write_text("power-saver\n")
    (tmp_path / "ppc-appels").write_text("")
    (tmp_path / "secteur").write_text("1\n")
    (tmp_path / "etat").mkdir(exist_ok=True)
    env = {"PATH": str(bin_), "FAUX_PPC_ETAT": str(tmp_path / "ppc-etat"),
           "FAUX_PPC_APPELS": str(tmp_path / "ppc-appels"), "FUMEE_SECTEUR": str(tmp_path / "secteur")}
    return env, tmp_path


@pytest.fixture
def asus(tmp_path):
    bin_ = tmp_path / "faux-bin"
    bin_.mkdir(exist_ok=True)
    (bin_ / "asusctl").write_text("#!{}\n{}".format(sys.executable, FAUX_ASUS))
    (bin_ / "asusctl").chmod(0o755)
    (tmp_path / "asus-etat.json").write_text(json.dumps(ORIGINE_ASUS))
    (tmp_path / "asus-appels").write_text("")
    (tmp_path / "etat").mkdir(exist_ok=True)
    env = {"PATH": str(bin_), "FAUX_ASUS_ETAT": str(tmp_path / "asus-etat.json"),
           "FAUX_ASUS_APPELS": str(tmp_path / "asus-appels")}
    return env, tmp_path


def _appels(tmp):
    return (tmp / "ppc-appels").read_text().splitlines()


def _profil_ppc(tmp):
    return (tmp / "ppc-etat").read_text().strip()


def _appels_asus(tmp):
    return (tmp / "asus-appels").read_text().splitlines()


def _courbes(tmp):
    return json.loads((tmp / "asus-etat.json").read_text())


def _journal_profil(tmp):
    return [l.split(" ", 1)[1] for l in (tmp / "etat" / "journal.log").read_text().splitlines()]


def _journal_ventilos(tmp):
    return [l for l in _journal_profil(tmp) if "ventilateurs" in l]


def _sans_heure(lignes):
    return [re.sub(r"[0-9]{2}:[0-9]{2}:[0-9]{2}", "HH:MM:SS", l) for l in lignes]


def _regulateur(env, tmp, mode="balanced", **autres):
    return ProfilEnergie(Systeme({**env, **autres}), tmp / "etat", mode, [])


def test_modes_du_profil_sans_auto():
    assert bancs.MODES_PROFIL == ("balanced", "performance", "aucun")
    assert not hasattr(ProfilEnergie, "sonder")   # plus aucune régulation pendant la fumée


def test_profil_balanced_fixe_puis_origine_rendue(ppc):
    env, tmp = ppc
    p = _regulateur(env, tmp)
    p.demarrer()
    p.restaurer()
    p.restaurer()   # idempotent : finally après un SIGTERM déjà traité
    assert _appels(tmp) == ["get", "set balanced", "set power-saver"]
    assert _profil_ppc(tmp) == "power-saver"
    assert _sans_heure(p.notes) == ["profil d'énergie HH:MM:SS : power-saver -> balanced (départ, profil fixe)"]
    assert _sans_heure(_journal_profil(tmp)) == [
        "profil d'énergie HH:MM:SS : power-saver -> balanced (départ, profil fixe)",
        "profil d'énergie rendu : balanced -> power-saver"]


def test_profil_origine_performance_rendue_telle_quelle(ppc):
    # 06/12 : la fumée ne pose plus jamais performance d'elle-même ; un performance trouvé au départ
    # est un choix de David, rendu à l'identique (le PC reste exactement comme avant).
    env, tmp = ppc
    (tmp / "ppc-etat").write_text("performance\n")
    p = _regulateur(env, tmp)
    p.demarrer()
    p.restaurer()
    assert _appels(tmp) == ["get", "set balanced", "set performance"]
    assert _profil_ppc(tmp) == "performance"


def test_profil_deja_balanced_rien_n_est_change(ppc):
    env, tmp = ppc
    (tmp / "ppc-etat").write_text("balanced\n")
    p = _regulateur(env, tmp)
    p.demarrer()
    p.restaurer()
    assert _appels(tmp) == ["get"]
    assert p.notes == [] and _journal_profil(tmp) == ["profil d'énergie : déjà balanced"]


def test_profil_absent_desactive_sans_jamais_echouer(ppc):
    env, tmp = ppc
    (tmp / "vide").mkdir()
    p = _regulateur(env, tmp, PATH=str(tmp / "vide"))
    p.demarrer()
    p.restaurer()
    assert p.origine is None and p.notes == []
    (ligne_j,) = _journal_profil(tmp)
    assert ligne_j.startswith("profil d'énergie : « powerprofilesctl get » a échoué (")
    assert ligne_j.endswith(") : réglage désactivé, profil inchangé")


def test_profil_get_en_echec_desactive(ppc):
    env, tmp = ppc
    p = _regulateur(env, tmp, FAUX_PPC_ECHEC="get")
    p.demarrer()
    p.restaurer()
    assert _appels(tmp) == ["get"]
    assert _journal_profil(tmp) == ["profil d'énergie : « powerprofilesctl get » a échoué (rien lu) : "
                                    "réglage désactivé, profil inchangé"]


def test_profil_set_en_echec_au_depart_laisse_l_origine(ppc):
    env, tmp = ppc
    p = _regulateur(env, tmp, FAUX_PPC_ECHEC="set balanced")
    p.demarrer()
    p.restaurer()
    assert _appels(tmp) == ["get", "set balanced"]
    assert _profil_ppc(tmp) == "power-saver"
    assert _journal_profil(tmp) == [
        "profil d'énergie : « powerprofilesctl set balanced » a échoué () : réglage désactivé, profil laissé à power-saver",
        "profil d'énergie : power-saver (celui d'origine), rien à rendre"]


def test_profil_sur_batterie_jamais_touche(ppc):
    env, tmp = ppc
    (tmp / "secteur").write_text("0\n")
    p = _regulateur(env, tmp)
    p.demarrer()
    p.restaurer()
    assert _appels(tmp) == []
    assert _journal_profil(tmp) == ["profil d'énergie : pas sur secteur ('0'), profil inchangé"]


def test_profil_aucun_ne_touche_rien(ppc):
    env, tmp = ppc
    p = _regulateur(env, tmp, mode="aucun")
    p.demarrer()
    p.restaurer()
    assert _appels(tmp) == []
    assert _journal_profil(tmp) == ["profil d'énergie : réglage coupé (--profil aucun ou FUMEE_PROFIL=0)"]


def test_option_profil_auto_refusee():
    with pytest.raises(SystemExit) as sortie:
        programme.options(["--profil", "auto"])
    assert sortie.value.code == 2


# Ventilateurs, seuls

def test_lire_courbes_sortie_reelle_d_asusctl():
    texte = ("\nFan curves for Balanced\n\n[\n    (\n        fan: CPU,\n        pwm: (2, 22, 28, 38, 48, 63, 79, 99),\n"
             "        temp: (50, 62, 66, 70, 74, 78, 82, 86),\n        enabled: false,\n    ),\n    (\n        fan: GPU,\n"
             "        pwm: (255, 255),\n        temp: (30, 40),\n        enabled: true,\n    ),\n]\n")
    assert bancs.lire_courbes(texte) == {"cpu": ("50c:2,62c:22,66c:28,70c:38,74c:48,78c:63,82c:79,86c:99", False),
                                         "gpu": ("30c:255,40c:255", True)}
    assert bancs.lire_courbes("asusctl: command not found") == {}


def test_courbe_forte_gravee():
    assert bancs.COURBE_FORTE == FORTE and bancs.COURBE_PROFIL == "balanced"
    assert bancs.COURBE_VENTILOS == ("cpu", "gpu")


def _ventilos(env, tmp, **autres):
    return Ventilateurs(Systeme({**env, **autres}), tmp / "etat")


def test_ventilateurs_poses_puis_rendus_a_l_identique(asus):
    env, tmp = asus
    v = _ventilos(env, tmp)
    v.demarrer("balanced")
    assert v.posee is True
    pendant = _courbes(tmp)
    assert (pendant["cpu"]["on"], pendant["gpu"]["on"], pendant["cpu"]["pwm"][-1]) == (True, True, 255)
    v.restaurer()
    v.restaurer()   # idempotent
    assert _appels_asus(tmp) == APPELS_POSE + APPELS_RENDU
    assert _courbes(tmp) == ORIGINE_ASUS and v.posee is False
    assert _journal_ventilos(tmp) == [ORIGINE_JOURNAL,
                                      "ventilateurs : courbe forte posée (balanced, cpu+gpu : " + FORTE + ")",
                                      "ventilateurs : courbes d'origine rendues (cpu désactivée, gpu désactivée)"]


def test_ventilateurs_mid_jamais_touche(asus):
    env, tmp = asus
    v = _ventilos(env, tmp)
    v.demarrer("balanced")
    assert _courbes(tmp)["mid"] == ORIGINE_ASUS["mid"]
    v.restaurer()
    assert not [a for a in _appels_asus(tmp) if "mid" in a]


def test_ventilateurs_micrologiciel_qui_active_a_l_ecriture(asus):
    # Écrire une courbe peut l'activer : les valeurs d'abord, l'activation d'origine en dernier.
    env, tmp = asus
    v = _ventilos(env, tmp, FAUX_ASUS_ACTIVE="1")
    v.demarrer("balanced")
    v.restaurer()
    assert _courbes(tmp) == ORIGINE_ASUS


def test_ventilateurs_origine_activee_rendue_activee(asus):
    env, tmp = asus
    origine = json.loads(json.dumps(ORIGINE_ASUS))
    origine["cpu"].update(on=True, pwm=[10, 20, 30, 40, 50, 60, 70, 80])
    (tmp / "asus-etat.json").write_text(json.dumps(origine))
    v = _ventilos(env, tmp)
    v.demarrer("balanced")
    v.restaurer()
    assert _courbes(tmp) == origine
    assert _journal_ventilos(tmp)[-1] == "ventilateurs : courbes d'origine rendues (cpu activée, gpu désactivée)"


def test_ventilateurs_asusctl_absent_la_fumee_continue(asus):
    env, tmp = asus
    (tmp / "vide").mkdir()
    v = _ventilos(env, tmp, PATH=str(tmp / "vide"))
    v.demarrer("balanced")
    v.restaurer()
    assert v.posee is False and v.origine is None
    (ligne_j,) = _journal_ventilos(tmp)
    assert ligne_j.startswith("ventilateurs : courbes illisibles (") and ligne_j.endswith(
        ") : courbe forte non posée, la fumée continue")


def test_ventilateurs_lecture_en_echec_rien_ecrit(asus):
    env, tmp = asus
    v = _ventilos(env, tmp, FAUX_ASUS_ECHEC="")
    v.demarrer("balanced")
    v.restaurer()
    assert _appels_asus(tmp) == [""] and _courbes(tmp) == ORIGINE_ASUS


def test_ventilateurs_echec_a_la_pose_rend_tout_de_suite(asus):
    env, tmp = asus
    v = _ventilos(env, tmp, FAUX_ASUS_ECHEC="--fan gpu --enable-fan-curve true")
    v.demarrer("balanced")
    assert v.posee is False and v.origine is None
    assert _courbes(tmp) == ORIGINE_ASUS
    assert _appels_asus(tmp) == APPELS_POSE + APPELS_RENDU
    assert _journal_ventilos(tmp) == [
        ORIGINE_JOURNAL,
        "ventilateurs : « --fan gpu --enable-fan-curve true » a échoué () : courbe d'origine rendue, la fumée continue",
        "ventilateurs : courbes d'origine rendues (cpu désactivée, gpu désactivée)"]
    v.restaurer()   # le finally de main : plus rien à rendre
    assert _appels_asus(tmp) == APPELS_POSE + APPELS_RENDU


def test_ventilateurs_rendu_en_echec_dit_la_commande_a_taper(asus):
    env, tmp = asus
    v = _ventilos(env, tmp)
    v.demarrer("balanced")
    v.sy.env["FAUX_ASUS_ECHEC"] = "--fan cpu --data 50c:2,62c:22,66c:28,70c:38,74c:48,78c:63,82c:79,86c:99"
    v.restaurer()
    assert _journal_ventilos(tmp)[-1] == (
        "ÉCHEC : courbes des ventilateurs NON rendues — à remettre à la main : "
        "asusctl fan-curve --mod-profile balanced --fan cpu --data 50c:2,62c:22,66c:28,70c:38,74c:48,78c:63,82c:79,86c:99"
        " && asusctl fan-curve --mod-profile balanced --fan cpu --enable-fan-curve false ; "
        "asusctl fan-curve --mod-profile balanced --fan gpu --data 50c:2,62c:33,66c:43,70c:51,74c:61,78c:76,82c:91,86c:112"
        " && asusctl fan-curve --mod-profile balanced --fan gpu --enable-fan-curve false")


def test_ventilateurs_aucun_ne_touche_rien(asus):
    env, tmp = asus
    v = _ventilos(env, tmp)
    v.demarrer("aucun")
    v.restaurer()
    assert _appels_asus(tmp) == []
    assert _journal_ventilos(tmp) == ["ventilateurs : rien touché (--profil aucun ou FUMEE_PROFIL=0)"]



# T88 (06/12) : fumée tuée net (SIGKILL, PC arrêté) = ni restaurer() ni finally ; la fumée suivante
# rend d'abord l'origine relevée par la tuée (ventilateurs.json), jamais la courbe forte prise pour origine.
REPRISE_JOURNAL = "ventilateurs : courbes laissées par une fumée tuée, origine relue dans {}"


def test_ventilateurs_fumee_tuee_rendus_au_depart_suivant(asus):
    env, tmp = asus
    _ventilos(env, tmp).demarrer("balanced")            # la fumée tuée : jamais rendue
    assert json.loads((tmp / "etat" / "ventilateurs.json").read_text()) == {
        "cpu": ["50c:2,62c:22,66c:28,70c:38,74c:48,78c:63,82c:79,86c:99", False],
        "gpu": ["50c:2,62c:33,66c:43,70c:51,74c:61,78c:76,82c:91,86c:112", False]}
    v = _ventilos(env, tmp)                             # la suivante
    v.demarrer("balanced")
    assert v.posee is True
    v.restaurer()
    assert _courbes(tmp) == ORIGINE_ASUS
    assert _appels_asus(tmp) == APPELS_POSE + APPELS_RENDU + APPELS_POSE + APPELS_RENDU
    assert not (tmp / "etat" / "ventilateurs.json").exists()   # fin normale : effacé
    assert _journal_ventilos(tmp)[2:5] == [
        REPRISE_JOURNAL.format(tmp / "etat" / "ventilateurs.json"),
        "ventilateurs : courbes d'origine rendues (cpu désactivée, gpu désactivée)", ORIGINE_JOURNAL]


def test_ventilateurs_fumee_tuee_rendus_meme_en_profil_aucun(asus):
    env, tmp = asus
    _ventilos(env, tmp).demarrer("balanced")
    v = _ventilos(env, tmp)
    v.demarrer("aucun")
    assert _courbes(tmp) == ORIGINE_ASUS and v.posee is False
    assert _appels_asus(tmp) == APPELS_POSE + APPELS_RENDU
    assert not (tmp / "etat" / "ventilateurs.json").exists()


def test_ventilateurs_fumee_tuee_asusctl_absent_la_fumee_continue(asus):
    env, tmp = asus
    _ventilos(env, tmp).demarrer("balanced")
    (tmp / "vide").mkdir()
    v = _ventilos(env, tmp, PATH=str(tmp / "vide"))
    v.demarrer("balanced")                              # ne lève pas
    assert v.posee is False and v.origine is None
    assert (tmp / "etat" / "ventilateurs.json").exists()   # gardé : rendu à la fumée d'après
    assert _journal_ventilos(tmp)[-1] == ("ventilateurs : courbes de la fumée tuée NON rendues : courbe forte "
                                          "non posée, la fumée continue")
    _ventilos(env, tmp).demarrer("aucun")               # asusctl revenu : la suivante rend l'origine
    assert _courbes(tmp) == ORIGINE_ASUS

# La fumée entière : profil et courbe rendus sur CHAQUE chemin de sortie

def _banc_ppc(banc, ppc, chaud, asus=None):
    sy, tmp_path = banc
    env, _ = ppc
    sy.env.update(env, FUMEE_PROFIL="1")
    if asus:
        sy.env.update({k: v for k, v in asus[0].items() if k != "PATH"})
    sy.chaud = chaud
    return sy, tmp_path


def _rendu(tmp_path):
    """Profil d'énergie ET courbes des ventilateurs exactement comme avant la fumée."""
    assert _profil_ppc(tmp_path) == "power-saver"
    assert _appels(tmp_path) == ["get", "set balanced", "set power-saver"]
    assert _courbes(tmp_path) == ORIGINE_ASUS
    assert _appels_asus(tmp_path) == APPELS_POSE + APPELS_RENDU
    return True


def _notes_profil(tmp_path):
    res = json.loads(next((tmp_path / "brut").glob("*/resultat.json")).read_text())
    return res, _sans_heure([n for n in res["notes"] if n.startswith("profil d'énergie")])


@pytest.mark.parametrize("compte, code, verdict", [(None, 0, "vert"), ((ligne("edition", 12, 1), 1), 1, "rouge")])
def test_fumee_verte_ou_rouge_reste_en_balanced_a_chaud_et_rend_tout(banc, ppc, asus, compte, code, verdict):
    # 84 °C pendant l'épreuve : l'ancien réglage « auto » serait passé en performance (≥ 78 °C).
    sy, tmp_path = _banc_ppc(banc, ppc, lambda sy: 84.0 if sy.en_cours == "validate-data-edit.sh" else 60.0, asus)
    if compte:
        sy.comptes = {"validate-data-edit.sh": [compte]}
    assert programme.main(["--epreuves", "edition"], sy=sy) == code
    assert _rendu(tmp_path)
    res, notes = _notes_profil(tmp_path)
    assert res["verdict"] == verdict
    assert notes == ["profil d'énergie HH:MM:SS : power-saver -> balanced (départ, profil fixe)"]
    assert res["thermique"]["regime"] == {"profil": "balanced", "courbe": True, "coeurs": "aucun"}


def test_fumee_invalide_par_la_chaleur_rend_tout(banc, ppc, asus):
    sy, tmp_path = _banc_ppc(banc, ppc, lambda sy: 86.0 if sy.en_cours else 60.0, asus)
    assert programme.main(["--epreuves", "edition"], sy=sy) == 3
    assert _rendu(tmp_path)


def test_arret_88_rend_tout(banc, ppc, asus):
    sy, tmp_path = _banc_ppc(banc, ppc, lambda sy: 88.0 if sy.en_cours else 60.0, asus)
    programme.main(["--epreuves", "edition"], sy=sy)
    assert "88" in " ".join(_journal_profil(tmp_path)) and _rendu(tmp_path)


@pytest.mark.parametrize("erreur", [RuntimeError("panne du banc"), KeyboardInterrupt()])
def test_exception_ou_ctrl_c_pendant_l_epreuve_rend_tout(banc, ppc, asus, erreur):
    sy, tmp_path = _banc_ppc(banc, ppc, lambda sy: 60.0, asus)

    def lancer_casse(cmd, journal):
        raise erreur
    sy.lancer = lancer_casse
    with pytest.raises(type(erreur)):
        programme.main(["--epreuves", "edition"], sy=sy)
    assert _rendu(tmp_path)


def test_arret_de_la_sim_qui_casse_dans_finally_rend_quand_meme_tout(banc, ppc, asus, monkeypatch):
    sy, tmp_path = _banc_ppc(banc, ppc, lambda sy: 60.0, asus)

    def arreter_casse(self, nom):
        raise RuntimeError("docker compose down a planté")
    monkeypatch.setattr(epreuve.Sim, "arreter", arreter_casse)
    with pytest.raises(RuntimeError):
        programme.main(["--epreuves", "edition"], sy=sy)
    assert _rendu(tmp_path)


@pytest.mark.parametrize("option, appels, appels_asus", [
    (["--profil", "aucun"], [], []),
    (["--profil", "performance"], ["get", "set performance", "set power-saver"], APPELS_POSE + APPELS_RENDU),
    (["--profil", "balanced"], ["get", "set balanced", "set power-saver"], APPELS_POSE + APPELS_RENDU),
])
def test_option_profil_fixe_ou_coupe(banc, ppc, asus, option, appels, appels_asus):
    # 06/12 : la fumée ne part plus au-dessus de 70 °C ; 84 °C pendant l'épreuve seulement.
    sy, tmp_path = _banc_ppc(banc, ppc, lambda sy: 84.0 if sy.en_cours == "validate-data-edit.sh" else 60.0, asus)
    assert programme.main(["--epreuves", "edition"] + option, sy=sy) == 0
    assert _appels(tmp_path) == appels and _appels_asus(tmp_path) == appels_asus
    assert _profil_ppc(tmp_path) == "power-saver" and _courbes(tmp_path) == ORIGINE_ASUS


def test_fumee_profil_0_sans_option_ne_touche_rien(banc, ppc, asus):
    sy, tmp_path = _banc_ppc(banc, ppc, lambda sy: 84.0 if sy.en_cours == "validate-data-edit.sh" else 60.0, asus)
    sy.env["FUMEE_PROFIL"] = "0"
    assert programme.main(["--epreuves", "edition"], sy=sy) == 0
    assert _appels(tmp_path) == [] and _appels_asus(tmp_path) == []


def test_sigterm_pendant_l_epreuve_rend_tout(banc, ppc, asus):
    import os
    import signal as signaux
    sy, tmp_path = _banc_ppc(banc, ppc, lambda sy: 80.0 if sy.en_cours else 60.0, asus)
    lancer = sy.lancer

    def lancer_puis_sigterm(cmd, journal):
        proc = lancer(cmd, journal)
        os.kill(os.getpid(), signaux.SIGTERM)   # comme `systemctl stop` : le gestionnaire de main()
        return proc
    sy.lancer = lancer_puis_sigterm
    avant = signaux.getsignal(signaux.SIGTERM)
    try:
        with pytest.raises(SystemExit) as sortie:
            programme.main(["--epreuves", "edition"], sy=sy)
    finally:
        signaux.signal(signaux.SIGTERM, avant)
    assert sortie.value.code == 143
    assert _rendu(tmp_path)


# --- 11. Famille « logique » sans porte rtf (F2, 28/11) -----------------------------------------
# Runner GitHub : RTF 0,68-0,76, sous le seuil de 0,8 ; la sonde arrêtait tout. `--famille logique`
# joue les épreuves qui ne dépendent ni de l'horloge simulée ni de la conduite, SANS sonde rtf.
# Contrôle de mutation (28/11) : retirer `self.f.rtf_exige` de Sim.preparer rougit les deux tests
# « porte_famille » ; le test « porte_rtf_intacte » rougit si la sonde saute hors famille.

def _rtf_bas(sy):
    """Sonde à 0,700 (runner GitHub), commande notée comme les autres."""
    reponse = sy.sortie

    def sortie(cmd, **k):
        if "python3 - rtf" in " ".join(cmd):
            sy.cmds.append(list(cmd))
            return 0, "RTF=0.700 messages=300\n"
        return reponse(cmd, **k)
    sy.sortie = sortie


def _sondes_rtf(sy):
    return [c for c in sy.cmds if "python3 - rtf" in " ".join(c)]


def test_choisir_famille_logique_sans_rtf_ni_edition():
    choisis = plans.choisir_famille(PLAN, "logique")
    assert [e.id for e in choisis] == ["image", "demarrage", "namespace", "catalogue", "parle", "machines", "audio"]
    assert choisis[1].sim == {"monde": "chantiers"}


def test_choisir_famille_inconnue_ou_vide_refusee(tmp_path):
    with pytest.raises(plans.PlanInvalide, match="^famille inconnue : roues ; familles : logique$"):
        plans.choisir_famille(PLAN, "roues")
    f = tmp_path / "plan.toml"
    f.write_text(PETIT_PLAN)
    with pytest.raises(plans.PlanInvalide, match="^famille logique : aucune épreuve du plan n'en porte le champ$"):
        plans.choisir_famille(plans.lire(f), "logique")


def test_porte_famille_logique_rtf_bas_jamais_sonde_tout_vert(tmp_path):
    sy = Faux()
    _rtf_bas(sy)
    f = contexte(tmp_path, sy)
    f.rtf_exige = False
    r = epreuve.derouler(f, plans.choisir_famille(PLAN, "logique"))
    assert statuts(r) == {"image": "vert", "demarrage": "vert", "namespace": "vert", "catalogue": "vert",
                          "parle": "vert", "machines": "vert", "audio": "vert"}
    assert _sondes_rtf(sy) == [] and f.rtf is None
    assert sy.lances == ["validate-namespace.sh", "validate-catalogue.sh", "validate-machines.sh", "validate-audio.sh"]
    assert len(sy.ups()) == 1
    assert rapport.verdict(r) == ("vert", None)         # le programme, sur les épreuves jouées


def test_porte_rtf_intacte_hors_famille_memes_epreuves(tmp_path):
    # Les MÊMES épreuves choisies par --epreuves : la sonde est jouée et bloque tout (gravé).
    sy = Faux()
    _rtf_bas(sy)
    r = epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["namespace", "parle"]))
    assert statuts(r) == {"image": "vert", "demarrage": "vert", "rtf": "invalide", "namespace": "non_lance",
                          "parle": "non_lance"}
    assert len(_sondes_rtf(sy)) == 2 and sy.lances == []


PLAN_FAMILLE = PETIT_PLAN.replace('motif = "validate-catalogue"\n', 'motif = "validate-catalogue"\nfamille = "logique"\n') \
    .replace('motif = "=== AUDIO"\n', 'motif = "=== AUDIO"\nfamille = "logique"\n')


def test_porte_famille_main_runner_sans_sensors_ni_ppc_ni_coeurs(banc, capsys):
    # Variables du runner (fumee.yml) : FUMEE_COEURS vide, FUMEE_PROFIL=0, pas de thermomètre,
    # sorties hors du dépôt. RTF bas : la fumée est quand même VERTE, marquée essai, rien commité.
    sy, tmp_path = banc
    (tmp_path / "plan.toml").write_text(PLAN_FAMILLE)
    _rtf_bas(sy)
    assert programme.main(["--famille", "logique", "--rev", sy.sha], sy=sy) == 0
    assert sy.lances == ["validate-catalogue.sh", "validate-audio.sh"]
    assert _sondes_rtf(sy) == []
    assert not [c for c in sy.cmds if c[:2] == ["docker", "update"] or "coeurs_reserves.py" in " ".join(c)]
    assert not [c for c in sy.cmds if c[0] in ("sensors", "powerprofilesctl")]
    res = json.loads(next((tmp_path / "brut").glob("*/resultat.json")).read_text())
    assert [e["id"] for e in res["epreuves"]] == ["image", "demarrage", "catalogue", "audio"]
    assert (res["verdict"], res["famille"], res["rtf"], res["essai"]) == ("vert", "logique", None, True)
    assert ("famille logique : temps réel ni mesuré ni exigé (épreuves sans horloge simulée ni conduite) ; "
            "le comportement se juge sur le PC") in res["notes"]
    assert "page non commitée" in capsys.readouterr().out


def test_famille_exclusive_des_autres_choix(banc, capsys):
    sy, _ = banc
    with pytest.raises(SystemExit) as sortie:
        programme.main(["--famille", "logique", "--epreuves", "audio"], sy=sy)
    assert sortie.value.code == 2 and sy.cmds == []
    with pytest.raises(SystemExit):
        programme.main(["--famille", "roues"], sy=sy)
    assert "invalid choice: 'roues'" in capsys.readouterr().err


def test_systeme_sans_sensors_rend_un_thermometre_absent(tmp_path):
    # Runner GitHub : ni lm-sensors ni powerprofilesctl. Absent = banc sain, jamais une exception.
    assert Systeme({"PATH": str(tmp_path)}).temperature() is None


# --- 12. La fumée de nuit (F2, 28/11) : la minuterie lance le programme --------------------------

def _minuterie(banc, rc, ligne):
    """main() en minuterie, la décision « due ? » jouée ; rend (sy, tmp_path)."""
    sy, tmp_path = banc
    sy.env.update(FUMEE_CHARGE_MAX="1000", FUMEE_PLAGES=str(tmp_path / "plages"))
    reponse = sy.sortie

    def sortie(cmd, **k):
        if "fumee_page.py due" not in " ".join(cmd):
            return reponse(cmd, **k)
        sy.cmds.append(list(cmd))
        return rc, ligne
    sy.sortie = sortie
    return sy, tmp_path


def _notifs(sy):
    return [c[1:] for c in sy.cmds if c[0] == "notify-send"]


def _journal(tmp_path):
    return (tmp_path / "etat" / "journal.log").read_text(encoding="utf-8")


def test_minuterie_pas_due_ne_lance_rien_et_decide_sur_origin_main(banc):
    sy, tmp_path = _minuterie(banc, 1, "pas_due\tdernière fumée verte c0ffee0 = code de main\t\tnon\n")
    assert programme.main(["--minuterie"], sy=sy) == 0
    gits = [c for c in sy.cmds if c[0] == "git"]
    assert gits == [["git", "-C", str(tmp_path / "depot"), "fetch", "-q", "origin"]]   # AVANT la décision
    due = next(c for c in sy.cmds if "fumee_page.py" in " ".join(c))
    assert due[-2:] == ["--ref", "origin/main"]
    assert sy.ups() == [] and _notifs(sy) == []
    os.close(bancs.prendre_flock(tmp_path / "etat", 0))   # verrou rendu


def test_minuterie_due_fume_tout_le_plan_et_notifie_le_verdict(banc):
    sy, tmp_path = _minuterie(banc, 0, "due\taucune fumée verte connue\t2026-11-28T21:00:00+01:00\tnon\n")
    assert programme.main(["--minuterie"], sy=sy) == 0
    assert sy.lances == ["validate-namespace.sh", "validate-catalogue.sh", "validate-data-edit.sh",
                         "validate-machines.sh", "validate-audio.sh"]
    res = json.loads(next((tmp_path / "brut").glob("*/resultat.json")).read_text())
    assert (res["mode"], res["raison"], res["essai"], res["verdict"]) == (
        "minuterie", "due : aucune fumée verte connue", False, "vert")
    assert _notifs(sy) == [["Didier : fumée vert", "Page docs/fumee/{} (sha c0ffee0)".format(res["page"])]]


def test_minuterie_reporte_dans_une_plage_sans_commit(banc):
    sy, tmp_path = _minuterie(banc, 0, "due\taucune fumée verte connue\t2026-11-28T21:00:00+01:00\tnon\n")
    (tmp_path / "plages").write_text("# jours début fin\n6 22 24\n")
    sy.env["FUMEE_MAINTENANT"] = "6 21"                  # samedi 21 h : l'heure qui précède la plage
    assert programme.main(["--minuterie"], sy=sy) == 0
    assert sy.ups() == [] and sy.lances == []
    assert "reporté : plage sans commit ({})".format(tmp_path / "plages") in _journal(tmp_path)
    assert not list((tmp_path / "brut").glob("*/resultat.json"))


@pytest.mark.parametrize("texte, jour, heure, dedans", [
    ("1-5 9 18", 3, 8, True),       # l'heure qui précède
    ("1-5 9 18", 3, 17, True),
    ("1-5 9 18", 3, 18, False),     # FIN exclue
    ("1-5 9 18", 6, 10, False),     # samedi hors jours
    ("6 22 24", 6, 23, True),
    ("# 1-7 0 24", 4, 12, False),   # plage commentée (11/11 levée le 25/11)
    ("1-7 x 24", 4, 12, False),     # illisible : ignorée
    ("", 4, 12, False),
])
def test_plages_sans_commit(texte, jour, heure, dedans):
    assert minuterie.dans_plage(texte, jour, heure) is dedans


def test_verrou_pose_par_un_autre_au_meme_instant_refuse(tmp_path, monkeypatch):
    """Continuer sans le verrou, c'était supprimer les conteneurs de sa sim."""
    verrou = tmp_path / "sim-occupee"

    def ouvrir(*args, **kw):
        verrou.write_text("séance 20:00\n")
        return open(*args, **kw)
    monkeypatch.setattr(bancs, "open", ouvrir, raising=False)
    with pytest.raises(bancs.Refus, match="réservée"):
        bancs.verrou_sim(verrou, False, [])
    assert verrou.read_text() == "séance 20:00\n"


def test_minuterie_rappel_quand_reportee_au_plus_toutes_les_12_h(banc):
    sy, tmp_path = _minuterie(banc, 0, "due\t3 commit(s) de code\t2026-11-25T10:00:00+01:00\toui\n")
    (tmp_path / "sim-occupee").write_text("agent 20:00\n")
    assert programme.main(["--minuterie"], sy=sy) == 0
    assert programme.main(["--minuterie"], sy=sy) == 0   # 30 min plus tard : pas de second rappel
    assert _notifs(sy) == [["Didier : fumée en retard", "Due depuis plus de 2 jours, toujours reportée. "
                                                         "Lance la fumée (python3 -m fumee --tout) quand le PC est libre."]]
    assert _journal(tmp_path).count("RAPPEL : une fumée est due depuis 2026-11-25T10:00:00+01:00 et reste "
                                    "reportée (la sim est réservée par « agent 20:00 »") == 1
    assert sy.ups() == []


def test_minuterie_bloquee_rappelle_le_rouge_confirme(banc):
    sy, tmp_path = _minuterie(banc, 1, "bloquee\tbloquée : 2 fumées rouges sur le code c0ffee0\t"
                                       "2026-11-25T10:00:00+01:00\toui\n")
    assert programme.main(["--minuterie"], sy=sy) == 0
    assert _notifs(sy) == [["Didier : fumée rouge confirmée", "Plus de relance automatique sur ce code tant "
                                                               "qu'aucun commit de code n'arrive. Voir docs/fumee/."]]
    assert "RAPPEL : une fumée est due depuis 2026-11-25T10:00:00+01:00 et reste bloquée : 2 fumées rouges" \
        in _journal(tmp_path)
    assert sy.ups() == []


@pytest.mark.parametrize("options", [["--rev", "f2-nuit"], ["--rev", "#42"], ["--epreuves", "a1"],
                                     ["--famille", "logique"], ["--reprendre"]])
def test_minuterie_ne_fume_que_tout_origin_main(options):
    with pytest.raises(SystemExit):
        programme.options(["--minuterie"] + options)


def test_unite_de_nuit_installee_lance_le_programme_et_n_eteint_jamais(tmp_path):
    """F2 (28/11) : didier-fumee.service lance `python3 -u -m fumee --minuterie` depuis machines/sim,
    plus fumee.sh ; aucune extinction. L'installeur est joué avec un FAUX systemctl en tête du PATH."""
    faux = tmp_path / "bin"
    faux.mkdir()
    (faux / "systemctl").write_text('#!/bin/sh\necho "$@" >>"$FAUX_SYSTEMCTL"\n')
    (faux / "systemctl").chmod(0o755)
    env = {"PATH": "{}:/usr/bin:/bin".format(faux), "HOME": str(tmp_path), "XDG_CONFIG_HOME": str(tmp_path / "conf"),
           "FAUX_SYSTEMCTL": str(tmp_path / "appels")}
    r = subprocess.run(["bash", str(SIM / "installer-fumee.sh")], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    unite = (tmp_path / "conf" / "systemd" / "user" / "didier-fumee.service").read_text(encoding="utf-8")
    actives = [l for l in unite.splitlines() if l and not l.startswith("#")]
    assert "ExecStart=/usr/bin/python3 -u -m fumee --minuterie" in actives
    assert "WorkingDirectory={}".format(SIM) in actives
    assert {"KillMode=mixed", "SuccessExitStatus=1 3", "Type=oneshot"} <= set(actives)
    assert not [l for l in actives if re.search(r"fumee\.sh|poweroff|suspend|dodo|@SIM@", l)]
    assert (tmp_path / "appels").read_text().splitlines()[:2] == [
        "--user daemon-reload", "--user enable --now didier-fumee.timer"]


# --- 13. Fin de F2 (29/11) : choix par chemins, référence, page, statut, file d'attente ----------
# Décision : une fumée partielle est TOUJOURS un essai ; seule une fumée COMPLÈTE de origin/main fait
# référence (spec F1 §2). Le statut `fumee-locale` est public : verdict, comptes, durée, rien d'autre.

def test_choix_par_chemins_du_plan_actuel_grave():
    neutres, tout = plans.selection()
    cas = [
        (["docs/chantiers.md", "README.md"], []),                                # neutres : aucune épreuve
        # L5-3 : jeu_node tourne dans toute régie -> pannes, chantiers, telecommande, conversation aussi.
        (["packages/didier_jeu/lubie.py", "docs/a.md"],
         ["pannes", "chantiers", "a1", "bugs", "telecommande", "objets", "conversation"]),
        (["machines/sim/validate-objets.sh"], ["objets"]),                       # le script, pas « machines/ »
        (["packages/didier_web/app.py"], ["edition", "sono", "audio", "telecommande"]),   # L4c
        (["machines/sim/fumee/plan.py"], None),                                  # le banc : tout le plan
        (["machines/sim/docker-compose.yml", "docs/a.md"], None),
        (["deploy/hosts"], None),                                                # hors du plan : tout
        (["packages/didier_jeu/a.py", "packages/nouveau/b.py"], None),
        ([], None),                                                              # rien touché : tout
    ]
    for fichiers, attendu in cas:
        assert plans.par_chemins(PLAN, fichiers, neutres, tout)[0] == attendu, fichiers


def test_choix_par_chemins_notes_gravees():
    neutres, tout = plans.selection()
    assert plans.par_chemins(PLAN, ["deploy/hosts"], neutres, tout)[1] == "chemin hors du plan (deploy/hosts) : tout le plan"
    assert plans.par_chemins(PLAN, ["machines/sim/fumee/plan.py"], neutres, tout)[1] == \
        "banc touché (machines/sim/fumee/plan.py) : tout le plan"
    assert plans.par_chemins(PLAN, ["packages/didier_jeu/a.py"], neutres, tout)[1] == \
        "choix par chemins (1 fichier(s) touché(s) depuis origin/main) : pannes, chantiers, a1, bugs, telecommande, objets, conversation"


def test_selection_sans_table_ni_neutres_ni_tout_et_table_invalide_refusee(tmp_path):
    (tmp_path / "ancien.toml").write_text(PETIT_PLAN)
    assert plans.selection(tmp_path / "ancien.toml") == ((), ())
    assert plans.par_chemins(PLAN, ["docs/a.md"], *plans.selection(tmp_path / "ancien.toml"))[0] is None
    (tmp_path / "faux.toml").write_text(PETIT_PLAN + '\n[selection]\nneutres = "docs/"\n')
    with pytest.raises(plans.PlanInvalide, match=r"\[selection\] : neutres et tout"):
        plans.selection(tmp_path / "faux.toml")


CHEMINS_PETIT = {"namespace": '["packages/didier_bringup/", "packages/didier_core/", "machines/robot/"]',
                 "catalogue": '["packages/theatre_contrats/", "data/"]',
                 "edition": '["packages/didier_web/", "packages/didier_core/", "data/"]',
                 "machines": '["machines/"]', "audio": '["packages/didier_web/"]'}


@pytest.fixture
def branche(banc):
    """main() sur une BRANCHE (sha ≠ origin/main), plan réduit avec chemins et [selection]."""
    sy, tmp_path = banc
    texte = PETIT_PLAN
    for i, chemins in CHEMINS_PETIT.items():
        texte = texte.replace('id = "{}"\n'.format(i), 'id = "{}"\nchemins = {}\n'.format(i, chemins))
    (tmp_path / "plan.toml").write_text(texte + '[selection]\nneutres = ["docs/"]\ntout = ["machines/sim/"]\n')
    sy.sha_main = "a" * 40
    return sy, tmp_path


def _resultat(tmp_path):
    return json.loads(next((tmp_path / "brut").glob("*/resultat.json")).read_text())


def test_branche_ne_joue_que_ses_chemins_et_reste_un_essai(branche):
    sy, tmp_path = branche
    sy.touches = ["packages/didier_web/app.py", "docs/chantiers.md"]
    assert programme.main(["--rev", "f2-fin"], sy=sy) == 0
    assert sy.lances == ["validate-data-edit.sh", "validate-audio.sh"]
    diff = next(c for c in sy.cmds if "diff" in c)
    assert diff == ["git", "-C", str(tmp_path / "depot"), "diff", "--name-only", "--no-renames", "origin/main..." + sy.sha]
    res = _resultat(tmp_path)
    assert res["essai"] is True
    assert "choix par chemins (2 fichier(s) touché(s) depuis origin/main) : edition, audio" in res["notes"]
    assert fp.dernier_vert(fp.lire_resultats(tmp_path / "pages")) is None


@pytest.mark.parametrize("touches, note", [
    (["deploy/hosts"], "chemin hors du plan (deploy/hosts) : tout le plan"),
    (["machines/sim/docker-compose.yml"], "banc touché (machines/sim/docker-compose.yml) : tout le plan"),
])
def test_branche_chemin_inconnu_ou_banc_touche_joue_tout_le_plan(branche, touches, note):
    sy, tmp_path = branche
    sy.touches = touches
    assert programme.main(["--rev", "f2-fin"], sy=sy) == 0
    assert sy.lances == ["validate-namespace.sh", "validate-catalogue.sh", "validate-data-edit.sh",
                         "validate-machines.sh", "validate-audio.sh"]
    res = _resultat(tmp_path)
    assert note in res["notes"]
    assert res["essai"] is True                          # complète, mais pas origin/main
    assert "révision hors origin/main : marquée essai, jamais référence" in res["notes"]


def test_branche_qui_ne_touche_que_des_neutres_refusee_sans_sim(branche, capsys):
    sy, _ = branche
    sy.touches = ["docs/chantiers.md"]
    assert programme.main(["--rev", "f2-fin"], sy=sy) == 2
    assert "aucune épreuve concernée : la branche ne touche que des chemins neutres ; --tout pour tout jouer" \
        in capsys.readouterr().err
    assert sy.ups() == [] and sy.lances == []


def test_branche_tout_joue_tout_sans_diff_et_reste_un_essai(branche):
    sy, tmp_path = branche
    sy.touches = ["docs/chantiers.md"]
    assert programme.main(["--rev", "f2-fin", "--tout"], sy=sy) == 0
    assert len(sy.lances) == 5 and not [c for c in sy.cmds if "diff" in c]
    assert _resultat(tmp_path)["essai"] is True


def test_fumee_complete_de_origin_main_fait_reference(banc):
    sy, tmp_path = banc
    assert programme.main([], sy=sy) == 0
    assert not [c for c in sy.cmds if "diff" in c]       # origin/main : jamais de choix par chemins
    assert _resultat(tmp_path)["essai"] is False
    assert fp.dernier_vert(fp.lire_resultats(tmp_path / "pages"))["sha"] == "c0ffee0"
    assert list((tmp_path / "etat" / "file").iterdir()) == []   # son ticket de file retiré, verrou rendu


@pytest.mark.parametrize("branche_depot, dans_le_depot", [("etude-visage", False), ("HEAD", False), ("main", True)])
def test_page_jamais_dans_docs_fumee_d_un_checkout_hors_main(banc, monkeypatch, branche_depot, dans_le_depot):
    # 28/11 : la fumée de nuit avait écrit ses pages dans docs/fumee du checkout de David, sur
    # etude-visage. Une référence n'écrit dans docs/fumee que si ce checkout est sur la branche main.
    sy, tmp_path = banc
    del sy.env["FUMEE_SORTIE"]
    sy.branche = branche_depot
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    assert programme.main([], sy=sy) == 0
    assert (tmp_path / "depot" / "docs" / "fumee").exists() is dans_le_depot
    assert bool(list((tmp_path / "maison" / "tmp" / "didier" / "fumee-essais").glob("*.html"))) is not dans_le_depot


def _plan_bloquant(tmp_path):
    """Le petit plan, `namespace` bloquante (comme corps_sur dans le vrai plan)."""
    (tmp_path / "plan.toml").write_text(PETIT_PLAN.replace('id = "namespace"\n', 'id = "namespace"\nbloque = ["*"]\n'))


def _deux_rouges_namespace():
    ns = next(e for e in PLAN if e.id == "namespace")
    return {ns.script: [(ligne("namespace", ns.attendu - 1, 1), 1)] * 2}


def test_main_tout_lance_les_bloquees_non_probantes_verdict_rouge(banc):
    sy, tmp_path = banc
    _plan_bloquant(tmp_path)
    sy.comptes = _deux_rouges_namespace()
    assert programme.main(["--tout"], sy=sy) == 1
    r = _resultat(tmp_path)
    assert {e["id"]: e["statut"] for e in r["epreuves"]} == {
        "image": "vert", "demarrage": "vert", "rtf": "vert", "namespace": "rouge", "catalogue": "non_probante",
        "edition": "non_probante", "machines": "non_probante", "audio": "non_probante"}
    assert (r["verdict"], r["bloquant"]) == ("rouge", "namespace")
    ligne_h = json.loads((tmp_path / "pages" / "historique.jsonl").read_text().splitlines()[-1])
    assert ligne_h["epreuves"]["audio"] == "non_probante 10/10" and ligne_h["verdict"] == "rouge"
    assert fp.dernier_vert(fp.lire_resultats(tmp_path / "pages")) is None


def test_main_sans_tout_le_blocage_reste_inchange(banc):
    sy, tmp_path = banc
    _plan_bloquant(tmp_path)
    sy.comptes = _deux_rouges_namespace()
    assert programme.main(["--rev", "origin/main"], sy=sy) == 1   # sur origin/main : tout le plan, sans --tout
    r = _resultat(tmp_path)
    assert [e["statut"] for e in r["epreuves"][3:]] == ["rouge", "non_lance", "non_lance", "non_lance", "non_lance"]


def test_checkout_detache_dit_pourquoi_la_page_n_est_pas_dans_docs_fumee(banc, monkeypatch):
    # T12 (30/11) : `dodo` fait `git checkout --detach origin/main` ; HEAD détaché n'est pas la branche
    # main. La fumée n'est PAS un essai ; la page va sous fumee-essais, et la note et le journal le disent
    # (avant : « essai … ou checkout hors main », pour toutes les causes).
    sy, tmp_path = banc
    del sy.env["FUMEE_SORTIE"]
    sy.branche = "HEAD"
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    assert programme.main([], sy=sy) == 0
    r = _resultat(tmp_path)
    assert r["essai"] is False and r["branche"] == "main"
    cause = "le checkout {} n'est pas sur la branche main (HEAD détaché)".format(tmp_path / "depot")
    assert "page écrite hors de docs/fumee : " + cause in r["notes"]
    journal = (tmp_path / "etat" / "journal.log").read_text()
    assert "page non commitée ({})".format(cause) in journal and "essai" not in journal.split("fin fumée")[1]


# Le faux gh : en tête du PATH, il note ses arguments (un par ligne, appel séparé par « -- ») et
# rend le code lu dans FAUX_GH_RC (0 par défaut). Jamais le vrai gh.
@pytest.fixture
def gh(branche):
    sy, tmp_path = branche
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "gh").write_text('#!/bin/sh\nfor a in "$@"; do echo "$a"; done >>"$FAUX_GH_APPELS"\n'
                             'echo -- >>"$FAUX_GH_APPELS"\nexit "$(cat "$FAUX_GH_RC" 2>/dev/null || echo 0)"\n')
    (bin_ / "gh").chmod(0o755)
    sy.env.update(PATH="{}:/usr/bin:/bin".format(bin_), FAUX_GH_APPELS=str(tmp_path / "gh-appels"),
                  FAUX_GH_RC=str(tmp_path / "gh-rc"))
    sy.touches = ["packages/didier_web/app.py"]
    return sy, tmp_path


def _appels_gh(tmp_path):
    f = tmp_path / "gh-appels"
    return [a.strip("\n").split("\n") for a in f.read_text().split("--\n") if a] if f.exists() else []


def test_statut_pose_sur_le_sha_de_la_branche_verdict_comptes_duree_seulement(gh):
    sy, tmp_path = gh
    assert programme.main(["--rev", "f2-fin"], sy=sy) == 0
    assert _appels_gh(tmp_path) == [[
        "api", "--silent", "-X", "POST", "repos/proprio/theatre-robot/statuses/" + sy.sha,
        "-f", "state=success", "-f", "context=fumee-locale",
        "-f", "description=vert : 5 vertes, 0 rouges, 0 invalides, 0 non lancées (5 sur 8 du plan), 0 min"]]
    assert not (tmp_path / "etat" / "statuts").exists()


def test_statut_hors_ligne_mis_en_file_puis_envoye_au_passage_en_ligne(gh):
    sy, tmp_path = gh
    sy.en_ligne = False
    programme.main(["--rev", "f2-fin"], sy=sy)
    assert _appels_gh(tmp_path) == []
    enfile = json.loads((tmp_path / "etat" / "statuts" / (sy.sha + ".json")).read_text())
    assert set(enfile) == {"depot", "sha", "state", "context", "description", "essais"}
    assert (enfile["state"], enfile["context"], enfile["essais"]) == ("error", "fumee-locale", 0)  # image absente hors ligne
    assert str(tmp_path) not in json.dumps(enfile) and "/home" not in json.dumps(enfile)
    sy.en_ligne, sy.sha_main = True, None                # passage suivant, en ligne, sur origin/main
    assert programme.main([], sy=sy) == 0
    assert [a[4] for a in _appels_gh(tmp_path)] == ["repos/proprio/theatre-robot/statuses/" + sy.sha]
    assert not list((tmp_path / "etat" / "statuts").glob("*.json"))
    assert "statut fumee-locale en file envoyé sur c0ffee0 (error)" in _journal(tmp_path)


def test_statut_en_echec_en_ligne_garde_puis_abandonne_au_dixieme(gh):
    sy, tmp_path = gh
    (tmp_path / "gh-rc").write_text("1\n")
    programme.main(["--rev", "f2-fin"], sy=sy)
    f = tmp_path / "etat" / "statuts" / (sy.sha + ".json")
    assert json.loads(f.read_text())["essais"] == 1
    f.write_text(json.dumps({**json.loads(f.read_text()), "essais": 9}))
    assert statut.envoyer_file(sy, tmp_path / "etat", bancs.journal) == 0
    assert not f.exists()
    assert "statut fumee-locale sur c0ffee0 abandonné après 10 envois en échec" in _journal(tmp_path)


@pytest.mark.parametrize("options, env", [([], {}),                                 # origin/main
                                          (["--rev", "f2-fin"], {"GITHUB_ACTIONS": "true"}),
                                          (["--rev", "f2-fin"], {"FUMEE_STATUT": "0"})])
def test_aucun_statut_sur_origin_main_ni_sur_github_ni_coupe(gh, options, env):
    sy, tmp_path = gh
    if not options:
        sy.sha_main = None
    sy.env.update(env)
    programme.main(options, sy=sy)
    assert _appels_gh(tmp_path) == [] and not (tmp_path / "etat" / "statuts").exists()


@pytest.mark.parametrize("url, attendu", [("git@github.com:proprio/theatre-robot.git", "proprio/theatre-robot"),
                                          ("https://github.com/proprio/theatre-robot", "proprio/theatre-robot"),
                                          ("https://github.com/proprio/theatre-robot.git/", "proprio/theatre-robot"),
                                          ("https://gitlab.com/proprio/theatre-robot.git", None)])
def test_depot_github_lu_dans_origin(url, attendu):
    sy = Faux()
    sy.origine = url
    assert statut.depot_github(sy, Path("/x")) == attendu


@pytest.mark.parametrize("secondes, texte", [(None, "0 min"), (59, "0 min"), (1380, "23 min"), (3900, "1 h 05")])
def test_duree_du_statut(secondes, texte):
    assert statut.duree(secondes) == texte


def test_file_attend_son_tour_puis_prend_le_verrou(tmp_path):
    tenu = bancs.prendre_flock(tmp_path, 0)
    dits, tours = [], []

    def dormir(s):
        tours.append(s)
        if len(tours) == 3:
            os.close(tenu)                               # la fumée en cours finit
    fd = bancs.prendre_flock(tmp_path, 60, dormir=dormir, dire=dits.append)
    os.close(fd)
    assert len(tours) == 3
    assert dits == ["en attente de son tour : une autre fumée tourne ; jusqu'à 1 min"]   # dit une fois
    assert list((tmp_path / "file").iterdir()) == []     # ticket retiré


def test_file_premier_arrive_premier_servi(tmp_path):
    (tmp_path / "file").mkdir()
    devant = tmp_path / "file" / "{:020d}-{}".format(1, os.getpid())   # plus ancien, vivant
    devant.touch()
    tours = []

    def dormir(s):
        tours.append(s)
        if len(tours) == 2:
            devant.unlink()                              # son tour est passé
    os.close(bancs.prendre_flock(tmp_path, 60, dormir=dormir))   # flock LIBRE : il attend quand même
    assert len(tours) == 2


def test_minuterie_ne_passe_pas_devant_une_fumee_qui_attend(tmp_path):
    (tmp_path / "file").mkdir()
    (tmp_path / "file" / "{:020d}-{}".format(1, os.getpid())).touch()
    with pytest.raises(bancs.Refus, match=r"tient le verrou \(.*/verrou\), 1 attendent leur tour"):
        bancs.prendre_flock(tmp_path, 0)


def test_ticket_d_une_fumee_morte_ignore_et_retire(tmp_path):
    mort = subprocess.Popen(["true"])
    mort.wait()
    (tmp_path / "file").mkdir()
    (tmp_path / "file" / "{:020d}-{}".format(1, mort.pid)).touch()
    os.close(bancs.prendre_flock(tmp_path, 0))
    assert list((tmp_path / "file").iterdir()) == []


def test_file_refus_au_bout_de_l_attente(tmp_path):
    tenu = bancs.prendre_flock(tmp_path, 0)
    import time as _t
    with pytest.raises(bancs.Refus, match=r"^une autre fumée tient le verrou \(.*/verrou\)$"):
        bancs.prendre_flock(tmp_path, 0.05, dormir=lambda s: _t.sleep(0.01))
    os.close(tenu)
    assert list((tmp_path / "file").iterdir()) == []


def test_main_attend_six_heures_par_defaut_la_minuterie_jamais(banc, monkeypatch):
    sy, _ = banc
    vus, vrai = [], bancs.prendre_flock
    monkeypatch.setattr(bancs, "prendre_flock", lambda etat, attente, **k: vus.append(attente) or vrai(etat, 0))
    programme.main(["--epreuves", "edition"], sy=sy)
    assert vus == [21600]


def test_les_coeurs_reserves_sont_rendus_meme_sur_une_fumee_rouge(banc, monkeypatch):
    # F3 (29/11) : protection portée de l'ancien test bash « terminer() rend les cœurs » — le
    # programme les rend dans le `finally` de main(), y compris quand une épreuve rougit.
    # Mutation : retirer f.liberer_coeurs() du finally -> ce test rougit.
    sy, _ = banc
    sy.comptes["validate-data-edit.sh"] = [(ligne("edition", 12, 1), 1)]
    rendus = []
    monkeypatch.setattr(epreuve.Contexte, "liberer_coeurs", lambda self: rendus.append(True))
    assert programme.main(["--epreuves", "edition"], sy=sy) != 0
    assert rendus == [True, True]   # au départ (reliquat d'une fumée tuée, T88) puis dans le finally


def test_la_fumee_a_son_propre_port_web(banc):
    """Une page scène oubliée ouverte sur 8765 ne rejoint pas la sim de la fumée (29/12) ; `monde` reçoit
    le même port, ses épreuves appellent le pont web."""
    sy, _ = banc
    envs, vraie = [], sy.sortie
    def sortie(cmd, *a, **k):
        if cmd[:2] == ["docker", "compose"] and "up" in cmd:
            envs.append(k["env"]["WEB_PORT"])
        return vraie(cmd, *a, **k)
    sy.sortie = sortie
    programme.main(["--epreuves", "edition"], sy=sy)
    assert envs == ["8764"]
    import yaml
    services = yaml.safe_load((SIM / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    env = dict(v.split("=", 1) for v in services["monde"]["environment"])
    assert env["WEB_PORT"] == "${WEB_PORT:-8765}"


def test_coeurs_d_une_fumee_tuee_rendus_au_depart_avant_la_sim(banc):
    # T88 (06/12) : coeurs.json laissé par une fumée tuée (ses conteneurs bridés et leur cpuset
    # d'origine) ; la fumée suivante le rend AVANT de démarrer la sim, même sans cœurs réservés.
    sy, tmp_path = banc
    (tmp_path / "etat").mkdir()
    (tmp_path / "etat" / "coeurs.json").write_text('{"reserves": "8-15", "processus": {}, "conteneurs": {"x": ""}}')
    programme.main(["--epreuves", "edition"], sy=sy)
    liberer = ["python3", str(SIM / "coeurs_reserves.py"), "liberer", "--etat", str(tmp_path / "etat" / "coeurs.json")]
    up = next(i for i, c in enumerate(sy.cmds) if c[:2] == ["docker", "compose"] and "up" in c)
    assert liberer in sy.cmds[:up]

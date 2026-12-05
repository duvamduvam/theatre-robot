"""Aides de test des appareils (spec L3 décisions 2 et 6) : pilote enregistreur, `verifier_appareil`.

`verifier_appareil(dossier)` rend la LISTE DES GESTES qui restent pour que l'appareil soit complet
(liste vide = complet). Le `test_gabarit.py` de chaque appareil fait `assert verifier_appareil(PKG)
== []` : tant qu'un geste manque, le test est rouge et son diff EST la liste des gestes — le
générateur (tools/nouvel_appareil.py) n'édite donc aucun fichier partagé. Numéros de gestes :
README du gabarit (packages/theatre_gabarit/README.md), G1 à G11.

Les 11 causes, dans cet ordre (L3a : 1-9 ; bilan L3d du 28/11 : 10, 11, et les compléments de
5, 7 et 8 — six gestes de la sono sur dix n'étaient dits nulle part) :
1. un titre du README-contrat manque (8 titres, dans l'ordre de TITRES_README) ;
2. le mot APPAREIL du squelette subsiste (un trou à remplir) ;
3. un topic de `contrat.TOPICS` est absolu, absent de theatre_contrats.topics, ou hors du
   préfixe `<nom>/` (seul `diagnostics` y échappe) ; un topic de `contrat.PUBLIES` (ce que
   l'appareil écrit chez les autres) est hors du préfixe sans être dans PUBLIES_HORS_PREFIXE (D28) ; le nom de l'appareil est réservé
   (theatre_contrats.appareils.nom_reserve : espace de topics existant, préfixe de mouvement) ;
4. l'appareil n'est pas au registre (theatre_contrats.appareils.REGISTRE) ;
5. machines/<m>/machine.yml manque, ou n'a pas packages, launch_cmd, noeuds_attendus,
   sentinelle_build ; le compose ARM (docker/arm/docker-compose-arm.yml) manque, n'a pas
   `stop_signal: SIGINT`, ou a un `pid:`, `command:`, `entrypoint:` ou `extends:` ; l'ENTRYPOINT de
   docker/Dockerfile ne fait pas que sourcer le script d'entrée ; la dernière commande du script
   d'entrée (scripts/launch-ros-in-docker.sh) n'est pas `exec ros2 launch` seul (ni tube, ni `&`,
   ni `||`), ou un `exit` la précède (T3 et T19, spec L4 décision 31 : sur un Pi, le launch est le
   PID 1 du conteneur ; tué, il emporte tout, aucun nœud orphelin armé) ;
6. le package n'est pas dans la matrice de .github/workflows/tests.yml ;
7. le service <m> manque dans machines/sim/docker-compose.yml, ou n'a pas `stop_signal: SIGINT`
   (`ros2 launch` en PID 1 ignore SIGTERM : docker stop tuerait à 10 s, pilotes jamais au repos) ;
8. aucune épreuve de machines/sim/fumee/plan.toml ne porte son id, ou son script n'est pas monté
   dans `monde` (`./<script>:/home/ros2_ws/<script>:ro`, un montage par script) ;
9. le nœud contient une règle : un `if` de noeud.py autre que SI_PERMIS_NOEUD ;
10. le package n'importe pas les 4 modules de theatre_gabarit (règle d'émergence, spec L3
    décision 2 : rien dans la bibliothèque qu'un appareil n'utilise) ;
11. l'appareil manque dans une liste GRAVÉE d'un test partagé (LISTES_A_ETENDRE) :
    ces listes restent écrites en dur — elles rougissent si un appareil apparaît ou disparaît
    sans qu'on l'ait voulu —, mais chacune est désormais un geste dit ici.

Hôte seulement (PyYAML, tomllib) : jamais importé par un nœud.
"""
import ast
import importlib.util
import json
import pathlib
import re
import shlex
import tomllib
from typing import Any

import yaml

from theatre_contrats import appareils, topics

TITRES_README = ("Rôle", "Machine", "Topics", "Comportement", "Pilotes", "Simuler", "Tester",
                 "Déployer")
TROU = re.compile(r"\bAPPAREIL\b")
CLES_MACHINE = ("packages", "launch_cmd", "noeuds_attendus", "sentinelle_build")
SI_PERMIS_NOEUD = ["__name__ == '__main__'"]
SUFFIXE = "_core"
HORS_PREFIXE = ("diagnostics",)
# D28 (reste de D1) : ce qu'un appareil ÉCRIT chez les autres (`contrat.PUBLIES`, facultatif) doit
# être sous son préfixe, SAUF ici, nom exact par appareil, avec la raison. Toute autre écriture hors
# préfixe est un geste : un appareil ne publie pas chez le robot sans qu'on l'ait voulu.
PUBLIES_HORS_PREFIXE = {
    "telecommande": {    # la télécommande n'a aucun ordre : elle pilote le robot (spec L4)
        topics.AUDIO: "lancer un son du robot (décision 10)",
        topics.ANIMATION: "lancer une animation du robot (décision 11)",
        topics.JEU_CONSOLE: "parler à la console de jeu (décision 12)",
        topics.REHEARSAL_CMD: "piloter la répétition (décision 13)",
        topics.DESIGNATE: "désigner l'acteur au regard, touche du gant (L4a-2)",
        topics.CMD_VEL_REMOTE: "Twist sur l'entrée remote de twist_mux, priorité 100, délai 0,5 s "
                               "(décision 17) : la SEULE voie roues de la télécommande",
        topics.TICKET: "« Noter un problème » (L4c)",
        topics.ROBOT_LIGHTS: "luminosité du ruban du robot (T8)",
    },
}
MODULES = ("noeud", "pilotes", "lancement", "essais")
SIGNAL_ARRET = "SIGINT"
COMPOSE_ARM = "docker/arm/docker-compose-arm.yml"
ENTREE = "scripts/launch-ros-in-docker.sh"
LANCEMENT_PID_1 = "exec ros2 launch "
# T19 : ce qui, dans le compose ARM, remplace l'entrée de l'image ou vient d'un fichier non lu.
CLES_HORS_PID_1 = ("pid", "command", "entrypoint", "extends")
# T19 : la dernière commande enchaînée, en tâche de fond ou dans un tube n'est plus le PID 1.
OPERATEURS = {"|", "||", "&", "&&", ";"}
DOCKERFILE = "docker/Dockerfile"
SOCLE = ("image", "demarrage", "rtf")      # les épreuves du plan qui précèdent toutes les autres
T = "packages/didier_core/test/unit/"
W = "packages/didier_web/test/"          # les tests du pont web ont quitté le cœur (L5-4a)
# Marque d'une ligne de LISTES_A_ETENDRE qui ne parle que des ORDRES de l'appareil (STOP, whitelist
# d'écriture) : un appareil inscrit au registre SANS ordre (la télécommande, L4a) n'a rien à y mettre.
ORDRES = "ordres"
# (geste, fichier, cible, motif) : `cible` = la constante ou le test (Python) dont le texte doit
# porter `motif` ({nom} = l'appareil, {NOM} en capitales ; pour un COMPTE gravé : {services} = les
# services du compose de la sim, {apres_socle} = les épreuves du plan après image, demarrage et rtf) ;
# cible None = le fichier entier (shell) ; un 5e élément `ORDRES` : ligne sans objet pour un appareil
# inscrit au registre sans aucun ordre.
# Relevé sur la sono le 28/11 (bilan L3d) ; une cible introuvable est elle-même un geste (table à
# revoir), si bien qu'un test renommé ne fait pas taire la règle.
LISTES_A_ETENDRE = (
    ("G2", "packages/theatre_contrats/test/test_inventaire.py", "TOPICS_APPAREILS", '"{nom}/etat"'),
    ("G2", "packages/theatre_contrats/test/test_appareils.py", "test_registre_grave", '"{nom}/etat"'),
    ("G2", W + "test_web_protocol.py", "test_whitelist_est_l_union_spectacle_technique", '"{nom}/', ORDRES),
    ("G2", W + "test_web_protocol.py", "test_stop_all_commands_liste_et_ordre_exacts", '("{nom}/', ORDRES),
    # Rejeu à blanc L3d (28/11) : un 2e appareil au registre fait rougir ces listes aussi (en L3b,
    # L3a avait déjà posé la sono au registre : G2 n'avait pas été mesuré pour un 2e appareil).
    ("G2", "packages/theatre_contrats/test/test_appareils.py", "test_listes_derivees_du_registre", '"{nom}'),
    ("G2", W + "test_web_protocol.py", "test_topics_lecture_jamais_publiables", '"{nom}'),
    ("G2", W + "test_web_protocol.py", "test_stop_all_commands_repetition_route_console_seance_avant_animation",
     '"{nom}', ORDRES),
    ("G2", W + "test_web_protocol.py", "WHITELIST_BASE_GRAVEE", '"{nom}', ORDRES),
    ("G2", W + "test_web_protocol.py", "STOP_REPETITION", '"{nom}', ORDRES),
    ("G2", W + "test_web_protocol.py", "test_stop_appareils_seulement_types_connus_et_whitelistes", '"{nom}', ORDRES),
    ("G2", W + "test_web_protocol.py", "test_ordres_hors_stop_complement_du_stop", '"{nom}', ORDRES),
    ("G2", W + "test_web_protocol.py", "test_pont_stop_all_arrete_la_sono_en_dernier_apres_les_roues", '"{nom}', ORDRES),
    ("G2", W + "test_panneau_appareils.py", "test_ligne_sim_gravee", '"{nom}'),
    ("G2", W + "test_panneau_appareils.py", "test_ligne_materiel_sante_refus_version", '"{nom}'),
    ("G2", W + "test_panneau_appareils.py", "test_fraicheur_a_cinq_secondes", '"{nom}'),
    ("G2", W + "test_panneau_appareils.py", "test_jamais_vue_et_illisible", '"{nom}'),
    ("G2", W + "test_panneau_appareils.py", "test_etat_hostile_ou_d_un_autre_appareil_illisible_sans_exception",
     '"{nom}'),
    ("G6", T + "test_namespace_contract.py", "test_les_neuf_launch_sont_inventories",
     '"packages/{nom}_core/launch/{nom}.launch.py"'),
    ("G8", T + "test_arborescence.py", "CONTEXTES_DOCKERFILE", '"{nom}":'),
    ("G8", T + "test_arborescence.py", "COPIES_EN_PLUS", '"{nom}":'),
    ("G8", T + "test_arborescence.py", "COMPOSES_DOCKERFILE", '"{nom}/docker/arm/docker-compose-arm.yml"'),
    ("G8", T + "test_arborescence.py", "HOTES_MACHINES", ': "{nom}"'),
    ("G8", T + "test_ci_workflow.py", "test_les_huit_suites_documentees_sont_dans_la_ci", '"{nom}_core"'),
    ("G9", T + "test_compose_sim.py", "SERVICES", '"didier-sim-{nom}"'),
    ("G9", T + "test_compose_sim.py", "test_espace_de_processus_partage_avec_monde_en_sim_seulement", '"{nom}"'),
    ("G9", T + "test_compose_sim.py", "test_journaux_partages_par_monde_et_robot_et_colcon_par_service",
     '"/log-{nom}"'),
    ("G9", T + "test_fumee_programme.py", "test_conteneurs_deduits_du_compose_dans_l_ordre_du_fichier",
     '"didier-sim-{nom}"'),
    ("G9", T + "test_fumee_programme.py", "test_services_et_machines_a_noeuds_attendus_deduits", '"{nom}"'),
    ("G9", T + "test_fumee_programme.py", "test_chemins_images_graves", '"machines/{nom}/docker"'),
    ("G9", T + "test_fumee_programme.py", "test_image_absente_hors_ligne_invalide_sans_aucun_build", " {nom}"),
    ("G9", T + "test_fumee_programme.py", "test_journaux_et_recolte_deduits_du_compose", '"log-{nom}"'),
    ("G9", T + "test_fumee_programme.py", "test_images_deduites_du_compose", '"machines/{nom}/docker"'),
    ("G9", T + "test_fumee_programme.py", "test_fumee_complete_de_bout_en_bout_ecrit_la_page_et_rend_le_verrou",
     '"log-{nom}"'),
    ("G9", T + "test_fumee_programme.py", "test_image_a_jour_reutilisee_sinon_seule_reconstruite_avec_etiquette",
     "les {services} images"),
    ("G9", T + "test_coeurs_reserves.py", "test_les_conteneurs_de_la_sim_ne_sont_jamais_pousses_ailleurs",
     '"didier-sim-{nom}"'),
    ("G9", T + "test_coeurs_reserves.py", "test_sim_repetable_en_ligne_de_commande", '"didier-sim-{nom}"'),
    ("G9", T + "test_fumee.py", "test_les_conteneurs_de_la_fumee_sont_ceux_du_compose", "didier-sim-{nom}"),
    ("G10", T + "test_fumee_programme.py", "IDS", '"{nom}"'),
    ("G10", T + "test_fumee_programme.py", "test_valeurs_attendues_du_plan_gravees", '"{nom}": '),
    ("G10", T + "test_fumee_programme.py", "test_valeurs_attendues_du_plan_gravees",
     '("{nom}", "validate-{nom}.sh"'),
    ("G10", T + "test_fumee_programme.py", "test_choisir_refuse_un_id_inconnu_avec_la_liste_des_valides", " {nom},"),
    ("G10", T + "test_fumee_programme.py", "test_le_plan_actuel_donne_les_demarrages_de_sim_graves", '"validate-{nom}.sh"'),
    ("G10", T + "test_fumee.py", "test_ordre_canonique_des_epreuves", '"{nom}"'),
    ("G10", T + "test_fumee.py", "test_completer_marque_non_lancees_les_suivantes", '("{nom}", "non_lance")'),
    ("G10", T + "test_fumee.py", "test_page_verte_porte_sha_rtf_et_verifications", '{{"id": "{nom}"'),
    ("G10", T + "test_fumee.py", "test_ligne_historique_format_grave", '"{nom}": "non_lance"'),
    ("G10", T + "test_fumee.py", "test_page_rouge_dit_ou_et_ce_qui_n_a_pas_ete_lance",
     'page.count("non lancée") == {apres_socle}'),
    ("G10", T + "test_fumee.py", "test_les_compteurs_gravees_sont_ceux_des_scripts_de_verification",
     '"validate-{nom}.sh"'),
    ("G10", T + "test_compose_sim.py", "EPREUVES", '"validate-{nom}.sh"'),
    ("G10", T + "test_arborescence.py", "SIM_A_PLAT", '"validate-{nom}.sh"'),
    ("G10", "machines/sim/fumee_page.py", "EPREUVES", '("{nom}", "validate-{nom}.sh'),
)


class Enregistreur:
    """Faux pilote : tout appel de méthode est noté dans `journal` (nom, arguments) et rend
    `rendus[nom]` (None par défaut). Sert aux tests de la logique d'un appareil."""

    def __init__(self, **rendus: Any) -> None:
        self.journal: list = []
        self.rendus = rendus

    def __getattr__(self, nom: str) -> Any:
        if nom.startswith("_"):
            raise AttributeError(nom)

        def appel(*args: Any) -> Any:
            self.journal.append((nom, args))
            return self.rendus.get(nom)
        return appel


def _lire(chemin: pathlib.Path) -> str | None:
    try:
        return chemin.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):      # un fichier binaire (police, PNG) ne porte pas de trou
        return None


def _titres_manquants(readme: str | None) -> list[str]:
    if readme is None:
        return ["G7 README-contrat : README.md absent"]
    titres = [l[3:].strip() for l in readme.splitlines() if l.startswith("## ")]
    if [t for t in titres if t in TITRES_README] == list(TITRES_README):
        return []
    manquants = [t for t in TITRES_README if t not in titres]
    detail = ", ".join(manquants) if manquants else "ordre faux"
    return [f"G7 README-contrat : titres « ## » attendus dans l'ordre {' · '.join(TITRES_README)} ({detail})"]


def _trous(dossiers: list[pathlib.Path], racine: pathlib.Path) -> list[str]:
    restes = []
    for d in dossiers:
        for f in sorted(p for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            texte = _lire(f)
            if texte is not None and TROU.search(texte):
                restes.append(f"trou APPAREIL à remplir : {f.relative_to(racine)}")
    return restes


def _contrat(fichier: pathlib.Path, nom: str) -> list[str]:
    spec = importlib.util.spec_from_file_location("_contrat_verifie", fichier)
    try:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        noms = tuple(module.TOPICS)
        publies = tuple(getattr(module, "PUBLIES", ()))
    except Exception as erreur:  # noqa: BLE001 — tout défaut du contrat devient un geste
        return [f"G2 contrat : {fichier.name} illisible ou sans TOPICS ({erreur!r})"]
    connus = {v for k, v in vars(topics).items() if k.isupper() and isinstance(v, str)}
    gestes = []
    for n in noms:
        if n in HORS_PREFIXE:
            continue
        if not isinstance(n, str) or n.startswith("/") or n not in connus:
            gestes.append(f"G2 contrat : topic {n!r} absolu ou absent de theatre_contrats.topics")
        elif not n.startswith(nom + "/"):
            gestes.append(f"G2 contrat : topic {n!r} hors du préfixe « {nom}/ »")
    permis = PUBLIES_HORS_PREFIXE.get(nom, {})
    for n in publies:
        if not isinstance(n, str) or n.startswith("/") or n not in connus:
            gestes.append(f"G2 contrat : publication {n!r} absolue ou absente de theatre_contrats.topics")
        elif not n.startswith(nom + "/") and n not in permis:
            gestes.append(f"G2 contrat : publication {n!r} hors du préfixe « {nom}/ » "
                          "et absente de PUBLIES_HORS_PREFIXE (theatre_gabarit/essais.py, D28)")
    return gestes


def _yaml(fichier: pathlib.Path) -> Any:
    try:
        return yaml.safe_load(_lire(fichier) or "")
    except yaml.YAMLError:
        return None


def _machine(fichier: pathlib.Path) -> list[str]:
    texte = _lire(fichier)
    if texte is None:
        return [f"G8 machine : {fichier.parent.name}/machine.yml absent"]
    d = _yaml(fichier) or {}
    manquantes = [c for c in CLES_MACHINE if not isinstance(d, dict) or c not in d]
    gestes = [f"G8 machine : machine.yml sans {', '.join(manquantes)}"] if manquantes else []
    arm = _yaml(fichier.parent / COMPOSE_ARM)
    services = arm.get("services") if isinstance(arm, dict) else None
    if not isinstance(services, dict) or not services:
        gestes.append(f"G8 machine : {COMPOSE_ARM} absent ou sans service")
    elif not any(isinstance(s, dict) and s.get("stop_signal") == SIGNAL_ARRET for s in services.values()):
        gestes.append(f"G8 machine : {COMPOSE_ARM} sans « stop_signal: {SIGNAL_ARRET} » "
                      "(ros2 launch en PID 1 ignore SIGTERM)")
    for cle in CLES_HORS_PID_1:
        if isinstance(services, dict) and any(isinstance(s, dict) and cle in s for s in services.values()):
            gestes.append(f"G8 machine : {COMPOSE_ARM} avec « {cle}: » (le launch doit être le PID 1 du "
                          "conteneur : sa mort emporte tout, T3)")
    attendue = ["/bin/bash", "-c", f"source /home/ros2_ws/src/{fichier.parent.name}/conf/{ENTREE}"]
    if _entrypoint(fichier.parent / DOCKERFILE) != attendue:
        gestes.append(f"G8 machine : l'ENTRYPOINT de {DOCKERFILE} n'est pas {attendue} "
                      "(le launch doit être le PID 1 du conteneur, T19)")
    mots = [_mots(l.strip()) for l in (_lire(fichier.parent / ENTREE) or "").splitlines()
            if l.strip() and not l.strip().startswith("#")]
    if not mots or not mots[-1] or mots[-1][:3] != LANCEMENT_PID_1.split() or OPERATEURS & set(mots[-1]):
        gestes.append(f"G8 machine : la dernière commande de {ENTREE} n'est pas « {LANCEMENT_PID_1.strip()} » "
                      "(le launch doit être le PID 1 du conteneur, T3)")
    elif any(m and "exit" in m for m in mots[:-1]):
        gestes.append(f"G8 machine : un « exit » précède « {LANCEMENT_PID_1.strip()} » dans {ENTREE} "
                      "(le launch pourrait ne jamais partir, T19)")
    return gestes


def _mots(ligne: str) -> list[str] | None:
    """Les mots shell d'une ligne, opérateurs (`|`, `&`, `||`…) à part ; None si illisible."""
    lex = shlex.shlex(ligne, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    try:
        return list(lex)
    except ValueError:
        return None


def _entrypoint(fichier: pathlib.Path) -> Any:
    """Le dernier ENTRYPOINT du Dockerfile (le seul qui compte), forme JSON ; None sinon."""
    lignes = [l.strip()[len("ENTRYPOINT"):] for l in (_lire(fichier) or "").splitlines()
              if l.strip().upper().startswith("ENTRYPOINT")]
    try:
        return json.loads(lignes[-1]) if lignes else None
    except json.JSONDecodeError:
        return None


def _ci(fichier: pathlib.Path, paquet: str) -> list[str]:
    try:
        lignes = yaml.safe_load(_lire(fichier) or "")["jobs"]["unit"]["strategy"]["matrix"]["include"]
    except (TypeError, KeyError, yaml.YAMLError):
        lignes = []
    if any(isinstance(l, dict) and l.get("dir") == f"packages/{paquet}" for l in lignes):
        return []
    return [f"G8 CI : ligne « suite: {paquet} » absente de .github/workflows/tests.yml"]


def _services_sim(fichier: pathlib.Path) -> dict:
    d = _yaml(fichier)
    services = d.get("services") if isinstance(d, dict) else None
    return services if isinstance(services, dict) else {}


def _service_sim(fichier: pathlib.Path, nom: str) -> list[str]:
    services = _services_sim(fichier)
    if nom not in services:
        return [f"G9 sim : service « {nom} » absent de machines/sim/docker-compose.yml"]
    if (services[nom] or {}).get("stop_signal") != SIGNAL_ARRET:
        return [f"G9 sim : service « {nom} » sans « stop_signal: {SIGNAL_ARRET} » (ros2 launch en PID 1 "
                "ignore SIGTERM)"]
    return []


def _epreuve(fichier: pathlib.Path, compose: pathlib.Path, nom: str) -> list[str]:
    try:
        epreuves = [e for e in tomllib.loads(_lire(fichier) or "").get("epreuve", []) if e.get("id") == nom]
    except tomllib.TOMLDecodeError:
        epreuves = []
    if not epreuves:
        return [f"G10 fumée : aucune épreuve id = « {nom} » dans machines/sim/fumee/plan.toml"]
    script = epreuves[0].get("script", "")
    montage = f"./{script}:/home/ros2_ws/{script}:ro"
    volumes = (_services_sim(compose).get("monde") or {}).get("volumes") or []
    return [] if montage in volumes else [
        f"G10 fumée : « {montage} » absent des volumes de monde (machines/sim/docker-compose.yml)"]


def _regles_du_noeud(fichier: pathlib.Path) -> list[str]:
    texte = _lire(fichier)
    if texte is None:
        return ["G6 nœud : noeud.py absent"]
    tests = sorted(ast.unparse(n.test) for n in ast.walk(ast.parse(texte))
                   if isinstance(n, (ast.If, ast.IfExp)))
    autres = [t for t in tests if t not in SI_PERMIS_NOEUD]
    return [f"G6 nœud : règle dans noeud.py (`if {t}`) — elle va dans logique.py" for t in autres]


def _modules_importes(paquet_dir: pathlib.Path) -> list[str]:
    sources = "\n".join(_lire(p) or "" for p in sorted(paquet_dir.rglob("*.py")) if "__pycache__" not in p.parts)
    manquants = [m for m in MODULES
                 if f"theatre_gabarit.{m} import" not in sources and f"from theatre_gabarit import {m}" not in sources]
    return [f"G6 gabarit : theatre_gabarit.{m} jamais importé par le package (règle d'émergence : "
            "chaque appareil utilise les 4 modules)" for m in manquants]


def _segment(texte: str, cible: str | None) -> str | None:
    """Le texte de la constante ou de la fonction `cible` (niveau module) ; None si introuvable."""
    if cible is None:
        return texte
    try:
        arbre = ast.parse(texte)
    except SyntaxError:
        return None
    for n in arbre.body:
        noms = [n.name] if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else \
            [t.id for t in getattr(n, "targets", [getattr(n, "target", None)]) if isinstance(t, ast.Name)]
        if cible in noms:
            return ast.get_source_segment(texte, n)
    return None


def _listes_gravees(racine: pathlib.Path, nom: str) -> list[str]:
    gestes = []
    services = len(_services_sim(racine / "machines" / "sim" / "docker-compose.yml"))
    try:
        epreuves = tomllib.loads(_lire(racine / "machines" / "sim" / "fumee" / "plan.toml") or "").get("epreuve", [])
    except tomllib.TOMLDecodeError:
        epreuves = []
    comptes = {"services": services, "apres_socle": len(epreuves) - len(SOCLE)}
    sans_ordre = nom in appareils.REGISTRE and not appareils.REGISTRE[nom]["ordres"]
    for geste, fichier, cible, motif, *marques in LISTES_A_ETENDRE:
        if sans_ordre and ORDRES in marques:
            continue
        attendu = motif.format(nom=nom, NOM=nom.upper(), **comptes)
        segment = _segment(_lire(racine / fichier) or "", cible)
        ou = f"{cible} de {fichier}" if cible else fichier
        if segment is None:
            gestes.append(f"{geste} liste gravée : {cible} introuvable dans {fichier} "
                          "(LISTES_A_ETENDRE de theatre_gabarit/essais.py à revoir)")
        elif attendu not in segment:
            gestes.append(f"{geste} liste gravée : « {attendu.strip()} » à ajouter à {ou}")
    return gestes


def verifier_appareil(dossier: Any) -> list[str]:
    """Les gestes qui restent pour l'appareil du package `dossier` (packages/<nom>_core)."""
    paquet_dir = pathlib.Path(dossier).resolve()
    racine = paquet_dir.parents[1]
    paquet = paquet_dir.name
    nom = paquet[:-len(SUFFIXE)] if paquet.endswith(SUFFIXE) else paquet
    module = paquet_dir / paquet
    gestes = _titres_manquants(_lire(paquet_dir / "README.md"))
    gestes += _trous([paquet_dir, racine / "machines" / nom, racine / "machines" / "sim" / nom], racine)
    if appareils.nom_reserve(nom):
        gestes.append(f"G1 nom : « {nom} » est réservé (espace de topics existant ou préfixe de mouvement)")
    gestes += _contrat(module / "contrat.py", nom)
    if nom not in appareils.REGISTRE:
        gestes.append(f"G2 contrat : « {nom} » absent de theatre_contrats.appareils.REGISTRE")
    gestes += _machine(racine / "machines" / nom / "machine.yml")
    gestes += _ci(racine / ".github" / "workflows" / "tests.yml", paquet)
    compose = racine / "machines" / "sim" / "docker-compose.yml"
    gestes += _service_sim(compose, nom)
    gestes += _epreuve(racine / "machines" / "sim" / "fumee" / "plan.toml", compose, nom)
    gestes += _regles_du_noeud(module / "noeud.py")
    gestes += _modules_importes(paquet_dir)
    gestes += _listes_gravees(racine, nom)
    return gestes

"""Mutation automatique du code de sécurité (T60, étape 1, 06/12).

QUOI : pour chaque module de securite.toml (liste fermée), mutmut casse le code une ligne à la fois
       et rejoue ses tests ; un mutant que rien ne fait rougir SURVIT. Le rapport Markdown (par
       module : mutants, tués, survivants avec fichier:ligne et diff) va dans
       ~/tmp/didier/mutation/<date_heure>/rapport.md, jamais dans le dépôt.
POURQUOI : les mutants ne se faisaient qu'à la main, une fois, à l'écriture d'un lot ; un test
       affaibli plus tard ne se voyait plus (T60).
COMMENT : mutmut 2 (épinglé dans requirements.txt, ici) mute EN PLACE ; on travaille donc dans une
       copie du dépôt (`git archive <rev>`), et le fichier muté est remis d'origine après chaque
       module. `nice -n 15`, plafond par module et global, arrêt si le paquet CPU atteint 85 °C.

Lancer avec le venv de test (mutmut + pytest + dépendances des suites) :
    nice -n 15 .venv/bin/python tests/mutation/mutation_securite.py [--rev REV] [--module NOM]
Codes : 0 aucun survivant et tout joué ; 1 au moins un survivant ; 2 incomplet sans survivant
(plafond, chaleur, suite rouge sans mutant, mutmut en erreur).
"""
import argparse
import ast
import datetime
import difflib
import importlib.metadata
import os
import pathlib
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import tomllib

ICI = pathlib.Path(__file__).resolve().parent
RACINE = ICI.parents[1]
SORTIE = pathlib.Path.home() / "tmp" / "didier" / "mutation"
CHAUD_C = 85.0              # même seuil que le gardien de chaleur de la fumée
SONDE_S = 10                # intervalle de surveillance (plafond, chaleur)


def temperature():
    """Paquet CPU en °C (`sensors`), ou None sans thermomètre (CI, autre machine)."""
    try:
        sortie = subprocess.run(["sensors"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"Package id 0:\s*\+?([\d.]+)", sortie)
    return float(m.group(1)) if m else None


def lignes_des_fonctions(source, noms):
    """Numéros de ligne (1-indexés) des fonctions/méthodes nommées, décorateurs compris."""
    lignes, vus = set(), set()
    for noeud in ast.walk(ast.parse(source)):
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)) and noeud.name in noms:
            debut = min([noeud.lineno] + [d.lineno for d in noeud.decorator_list])
            lignes.update(range(debut, noeud.end_lineno + 1))
            vus.add(noeud.name)
    absents = set(noms) - vus
    if absents:
        raise SystemExit(f"securite.toml : fonction(s) introuvable(s) : {sorted(absents)}")
    return lignes


def patch_des_lignes(fichier, source, lignes):
    """Un diff unifié où seules `lignes` sont « ajoutées » : mutmut --use-patch-file ne mute qu'elles."""
    nouvelles = source.splitlines(keepends=True)
    anciennes = [t for i, t in enumerate(nouvelles, 1) if i not in lignes]
    return "".join(difflib.unified_diff(anciennes, nouvelles, fromfile=fichier, tofile=fichier))


def lire_cache(dossier):
    """[(id, ligne 1-indexée, statut)] depuis la base de mutmut 2 (.mutmut-cache, SQLite)."""
    base = dossier / ".mutmut-cache"
    if not base.exists():
        return []
    with sqlite3.connect(base) as c:
        return c.execute('SELECT m.id, l.line_number + 1, m.status FROM "Mutant" m '
                         'JOIN "Line" l ON m.line = l.id ORDER BY m.id').fetchall()


def diff_du_mutant(dossier, ident):
    r = subprocess.run([sys.executable, "-m", "mutmut", "show", str(ident)], cwd=dossier,
                       capture_output=True, text=True)
    return r.stdout.strip()


def jouer(module, copie, delai_s, journal):
    """Lance mutmut sur un module ; rend (statut, mutants, durée_s, °C max relevés)."""
    dossier = copie / module["paquet"]
    fichier = module["fichier"]
    (dossier / ".mutmut-cache").unlink(missing_ok=True)
    commande = ["nice", "-n", "15", sys.executable, "-m", "mutmut", "run",
                "--paths-to-mutate", fichier, "--tests-dir", "test",
                "--runner", module["tests"].format(python=sys.executable),
                "--no-progress", "--simple-output"]
    if module["fonctions"]:
        source = (dossier / fichier).read_text()
        patch = dossier / ".mutation-lignes.patch"
        patch.write_text(patch_des_lignes(fichier, source, lignes_des_fonctions(source, module["fonctions"])))
        commande += ["--use-patch-file", str(patch)]
    debut = time.monotonic()
    with open(journal, "a") as j:
        j.write(f"\n=== {module['nom']} ===\n$ {' '.join(commande)}\n")
        j.flush()
        proc = subprocess.Popen(commande, cwd=dossier, stdout=j, stderr=subprocess.STDOUT,
                                start_new_session=True)
        statut, chaud_max = None, None
        while True:
            try:
                proc.wait(SONDE_S)
                break
            except subprocess.TimeoutExpired:
                pass
            chaud = temperature()
            chaud_max = max(filter(None, (chaud_max, chaud)), default=None)
            if time.monotonic() - debut > delai_s:
                statut = "plafond"
            elif chaud is not None and chaud >= CHAUD_C:
                statut = f"chaleur ({chaud:.0f} °C)"
            if statut:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(30)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                break
    mutants = lire_cache(dossier)
    if statut is None:
        # Codes de mutmut 2 : 0 tous tués, sinon OU binaire de 2 survivants, 4 délai, 8 suspects ;
        # 1 = erreur fatale (la suite rouge SANS mutant en est une).
        statut = "erreur mutmut (voir journal)" if proc.returncode & 1 else "complet"
    return statut, mutants, time.monotonic() - debut, chaud_max


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--rev", default="HEAD", help="révision mutée (défaut HEAD ; l'arbre de travail est ignoré)")
    parser.add_argument("--module", action="append", help="seulement ce(s) module(s) (nom exact)")
    parser.add_argument("--config", default=str(ICI / "securite.toml"))
    args = parser.parse_args()

    conf = tomllib.loads(pathlib.Path(args.config).read_text())
    modules = [m for m in conf["module"] if not args.module or m["nom"] in args.module]
    inconnus = set(args.module or ()) - {m["nom"] for m in conf["module"]}
    if inconnus:
        parser.error(f"module(s) absent(s) de {args.config} : {sorted(inconnus)}")
    sha = subprocess.run(["git", "-C", str(RACINE), "rev-parse", args.rev],
                         capture_output=True, text=True, check=True).stdout.strip()
    instant = datetime.datetime.now()
    dossier = SORTIE / instant.strftime("%Y-%m-%d_%H%M%S")
    copie = dossier / "copie"
    copie.mkdir(parents=True)
    # Toute la révision (≈ 160 Mo) : des tests lisent ailleurs que dans leur paquet (machines/,
    # atelier/outils/, .github/ pour le gabarit) ; la copie est effacée à la fin.
    archive = subprocess.Popen(["git", "-C", str(RACINE), "archive", sha], stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(copie)], stdin=archive.stdout, check=True)
    archive.wait()
    journal = dossier / "mutmut.log"

    debut, budget = time.monotonic(), conf["plafond_global_min"] * 60
    resultats, chaud_max = [], temperature()
    for module in modules:
        reste = budget - (time.monotonic() - debut)
        if reste <= 0:
            resultats.append((module, "non joué (plafond global)", [], 0.0, []))
            continue
        statut, mutants, duree, chaud = jouer(module, copie, min(module["plafond_min"] * 60, reste), journal)
        chaud_max = max(filter(None, (chaud_max, chaud)), default=None)
        # mutmut mute en place : un arrêt en cours de route laisse le fichier muté dans la copie ;
        # remis d'origine depuis la révision, la copie reste saine pour le module suivant.
        origine = subprocess.run(["git", "-C", str(RACINE), "show", f"{sha}:{module['paquet']}/{module['fichier']}"],
                                 capture_output=True, check=True).stdout
        (copie / module["paquet"] / module["fichier"]).write_bytes(origine)
        survivants = [(i, ligne, diff_du_mutant(copie / module["paquet"], i))
                      for i, ligne, s in mutants if s == "bad_survived"]
        resultats.append((module, statut, mutants, duree, survivants))
        if statut.startswith("chaleur"):
            for m in modules[modules.index(module) + 1:]:
                resultats.append((m, "non joué (chaleur)", [], 0.0, []))
            break

    shutil.rmtree(copie)
    rapport = ecrire_rapport(dossier, sha, args.rev, instant, time.monotonic() - debut, chaud_max, resultats)
    print(rapport.read_text())
    print(f"Rapport : {rapport}")
    if any(r[4] for r in resultats):
        return 1
    return 0 if all(r[1] == "complet" for r in resultats) else 2


def ecrire_rapport(dossier, sha, rev, instant, duree_s, chaud_max, resultats):
    def compte(mutants, statut):
        return sum(1 for _, _, s in mutants if s == statut)

    l = [f"# Mutation du code de sécurité — {instant:%d/%m/%Y %H:%M}", "",
         f"- Révision : `{rev}` = `{sha[:10]}` (copie `git archive`, l'arbre de travail n'est pas lu)",
         f"- mutmut {importlib.metadata.version('mutmut')}, Python {sys.version.split()[0]} (`{sys.executable}`)",
         f"- Durée : {duree_s / 60:.1f} min ; paquet CPU max relevé (toutes les 10 s) : "
         + (f"{chaud_max:.0f} °C" if chaud_max is not None else "pas de thermomètre"),
         f"- Journal brut : `{dossier / 'mutmut.log'}`", "",
         "| Module | Fichier | Mutants | Tués | **Survivants** | Délai | Suspects | Non joués | Statut | Durée |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for module, statut, mutants, duree, survivants in resultats:
        l.append(f"| {module['nom']} | `{module['paquet']}/{module['fichier']}` | {len(mutants)} "
                 f"| {compte(mutants, 'ok_killed')} | **{len(survivants)}** | {compte(mutants, 'bad_timeout')} "
                 f"| {compte(mutants, 'ok_suspicious')} | {compte(mutants, 'untested')} | {statut} | {duree / 60:.1f} min |")
    l += ["", "« Délai » : la suite a dépassé 10 × sa durée sans mutant (mutant tué par mutmut : une boucle",
          "infinie compte comme détectée). « Non joués » : arrêtés par un plafond ou la chaleur.", ""]
    for module, statut, mutants, duree, survivants in resultats:
        if not survivants:
            continue
        l += [f"## {module['nom']} — {len(survivants)} survivant(s)", ""]
        for ident, ligne, diff in survivants:
            l += [f"### `{module['paquet']}/{module['fichier']}:{ligne}` (mutant {ident})", "",
                  "```diff", diff, "```", ""]
    rapport = dossier / "rapport.md"
    rapport.write_text("\n".join(l) + "\n")
    return rapport


if __name__ == "__main__":
    sys.exit(main())

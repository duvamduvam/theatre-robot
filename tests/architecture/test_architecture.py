"""Vue d'architecture vérifiée (décision de David du 29/11) — lit architecture.toml.

1. Cliquet de taille : un fichier de code (.py, .js, .sh de packages/ et machines/) qui dépasse le
   seuil ne grossit plus sans le dire, et son plafond REDESCEND avec lui (D17, 30/11).
2. Dépendances entre paquets : imports, lancements (launch d'un nœud ou share d'un voisin),
   chemins vers le dossier d'un voisin et types cités par leur nom (« pkg/msg/Type ») ; les tests à
   part ; machines/ à part (D7, 30/11). Le Python sans extension (shebang) est lu aussi (D35).
3. Cycles : seuls ceux déclarés (dette nommée) ; tout nouveau rougit.
4. La figure de docs/architecture.md est celle que ce fichier calcule (elle ne peut pas mentir).
5. Les package.xml disent la carte (D35) : écart = rouge, sauf dette nommée au TOML.
6. Comparaisons de texte de source dans les tests (D25) : un compteur qui ne fait que baisser.
La carte est EXACTE dans les deux sens : une arête déclarée qui n'existe plus rougit aussi.
7. Aucun nom jamais défini (import oublié) : les nœuds ROS ne s'importent pas dans les tests
   unitaires, un oubli n'y paraît qu'au lancement (chat_node, fumée du 26/12).
Stdlib seule : tourne partout, sans venv ROS.
"""
import ast
import builtins
import pathlib
import re
import tomllib
import xml.etree.ElementTree as ET

RACINE = pathlib.Path(__file__).resolve().parents[2]
PAQUETS = RACINE / "packages"
MACHINES = RACINE / "machines"
DOC = RACINE / "docs" / "architecture.md"
CONF = tomllib.loads((pathlib.Path(__file__).with_name("architecture.toml")).read_text())
EXCLUS = {"build", "install", ".venv"}
TESTS = {"test", "tests"}
# Appels qui désignent un paquet par son nom (launch, share) : leur 1er argument texte.
APPELS_LANCEMENT = {"get_package_share_directory", "FindPackageShare"}
# Un type ROS cité par son nom (« theatre_interfaces/msg/StringTime ») : résolu à l'exécution.
NOM_DE_TYPE = re.compile(r"(\w+)/(?:msg|srv|action)/\w+")


def _python_sans_extension(f: pathlib.Path) -> bool:
    """Exécutable Python sans extension (scripts/ de didier_sim) : D35, la carte les ignorait."""
    if f.suffix or not f.is_file():
        return False
    with f.open("rb") as h:
        tete = h.readline()
    return tete.startswith(b"#!") and b"python" in tete


def _fichiers(base: pathlib.Path, motifs=("*.py",)):
    """(fichier, est_un_test) sous base, hors build/install/venv ; "*.py" emmène le Python sans
    extension (D35, motif "" : tout fichier, gardé s'il porte un shebang python)."""
    for motif in motifs + (("",) if "*.py" in motifs else ()):
        for f in sorted(base.rglob(motif or "*")):
            parts = set(f.relative_to(base).parts)
            if not parts & EXCLUS and (motif or _python_sans_extension(f)):
                yield f, bool(parts & TESTS)


def _paquets():
    return sorted(p for p in PAQUETS.iterdir() if p.is_dir() and not p.name.startswith("."))


NOMS = {p.name for p in _paquets()}


# ------------------------------------------------------------------ cliquet de taille

def test_cliquet_de_taille():
    seuil, plafonds = CONF["taille"]["seuil"], CONF["taille"]["plafonds"]
    fautes = []
    for base in (PAQUETS, MACHINES):
        for f, test in _fichiers(base, ("*.py", "*.js", "*.sh")):
            if test:
                continue
            rel = f.relative_to(RACINE).as_posix()
            n = sum(1 for _ in f.open(encoding="utf-8", errors="replace"))
            plafond = plafonds.get(rel)
            if plafond is None:
                if n > seuil:
                    fautes.append(f"{rel} : {n} lignes > seuil {seuil} (découper, ou le déclarer)")
            elif n > plafond:
                fautes.append(f"{rel} : {n} lignes > plafond {plafond}")
            elif n <= seuil:
                fautes.append(f"{rel} : {n} lignes, sous le seuil — retire son plafond")
            elif plafond > n:
                fautes.append(f"{rel} : {n} lignes — baisse le plafond à {n} (il est à {plafond})")
    assert not fautes, ("cliquet de taille (architecture.toml, à justifier dans la PR) :\n"
                        + "\n".join(fautes))


def test_les_plafonds_visent_des_fichiers_existants():
    absents = [rel for rel in CONF["taille"]["plafonds"] if not (RACINE / rel).is_file()]
    assert not absents, f"plafonds orphelins (fichier déplacé ou découpé ?) : {absents}"


# ------------------------------------------------------------------ dépendances

def _chemin(n: ast.AST):
    """Nom du paquet d'un chemin `… / "packages" / "<nom>"` ou `"packages/<nom>/…"`, sinon None."""
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and isinstance(n.right, ast.Constant):
        gauche = n.left.right if isinstance(n.left, ast.BinOp) else n.left
        if isinstance(gauche, ast.Constant) and gauche.value == "packages":
            return n.right.value
    if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith("packages/"):
        return n.value.split("/")[1]
    return None


def _references(f: pathlib.Path):
    """(nature, paquet) désignés par un fichier : "import" (y compris importlib.import_module),
    "lancement" (package=…, FindPackageShare, get_package_share_directory), "chemin"."""
    for n in ast.walk(ast.parse(f.read_text(encoding="utf-8", errors="replace"))):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield "import", a.name.split(".")[0]
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            yield "import", n.module.split(".")[0]
        elif isinstance(n, ast.Call):
            nom = getattr(n.func, "id", None) or getattr(n.func, "attr", None)
            premier = n.args[0].value if n.args and isinstance(n.args[0], ast.Constant) else None
            if nom in APPELS_LANCEMENT and isinstance(premier, str):
                yield "lancement", premier
            elif nom == "import_module" and isinstance(premier, str):
                yield "import", premier.split(".")[0]
            for k in n.keywords:
                if k.arg == "package" and isinstance(k.value, ast.Constant):
                    yield "lancement", k.value.value
        m = _chemin(n)
        if m:
            yield "chemin", m
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            t = NOM_DE_TYPE.fullmatch(n.value)
            if t:
                yield "import", t.group(1)


def _observe():
    """Graphe réel : {table: {source: {cible: [fichiers]}}} pour code, lancement, test, machines."""
    vu = {"dependances": {}, "lancement": {}, "dependances_test": {}, "machines": {}}

    def noter(table, source, cible, f):
        if cible in NOMS and cible != source:
            vu[table].setdefault(source, {}).setdefault(cible, []).append(
                f.relative_to(RACINE).as_posix())

    for paquet in _paquets():
        for f, test in _fichiers(paquet):
            for nature, cible in set(_references(f)):
                table = ("dependances_test" if test
                         else "lancement" if nature == "lancement" else "dependances")
                noter(table, paquet.name, cible, f)
    for f, _ in _fichiers(MACHINES):
        for _, cible in set(_references(f)):
            noter("machines", f.relative_to(MACHINES).parts[0], cible, f)
    # Un test a le droit de toucher ce que son paquet touche déjà : ne compter que le surplus.
    for source, cibles in vu["dependances_test"].items():
        permis = set(CONF["dependances"].get(source, [])) | set(CONF["lancement"].get(source, []))
        for cible in permis & cibles.keys():
            del cibles[cible]
    return vu


def _ecarts(table: str, explication: str):
    vu, declare = _observe()[table], CONF[table]
    fautes = []
    for source in sorted(vu.keys() | declare.keys()):
        reel, permis = vu.get(source, {}), set(declare.get(source, []))
        for cible in sorted(reel.keys() - permis):
            fautes.append(f"{source} → {cible} non déclaré ({', '.join(sorted(set(reel[cible])))})")
        for cible in sorted(permis - reel.keys()):
            fautes.append(f"{source} → {cible} déclaré mais absent du code — retire-le")
    assert not fautes, f"[{table}] : {explication}\n" + "\n".join(fautes)


def test_tout_paquet_est_declare():
    absents = sorted(NOMS - CONF["dependances"].keys())
    assert not absents, f"paquet(s) absent(s) de [dependances] (le déclarer) : {absents}"


def test_dependances_entre_paquets():
    _ecarts("dependances", "on parle par contrats ; une arête nouvelle se déclare dans la PR")


def test_dependances_de_lancement():
    _ecarts("lancement", "un launch qui démarre le nœud ou lit le share d'un voisin se déclare")


def test_dependances_de_test():
    _ecarts("dependances_test", "un test qui importe ou lit un voisin recrée la dépendance (D25)")


def test_dependances_de_machines():
    _ecarts("machines", "le code de machines/ qui touche un paquet se déclare")


def test_les_robots_ne_se_croisent_pas():
    """Didier et le robot triangle (28/12, David) : ni code, ni lancement, ni test, ni machine de l'un vers
    l'autre, même déclaré. Ce qui servirait aux deux va dans un paquet `theatre_*`."""
    def robot(nom):
        return nom.split("_")[0] if nom.startswith(("didier_", "triangle")) else None
    croisees = [f"{table} : {source} → {cible}" for table, arcs in _observe().items()
                for source, cibles in arcs.items() for cible in cibles
                if "triangle" in (robot(source), robot(cible)) and robot(source) != robot(cible)
                and not cible.startswith("theatre_")]
    assert not croisees, croisees


def test_les_scripts_sans_extension_sont_lus():
    """D35 : gravé ; un 4e script Python sans extension s'ajoute ici, en connaissance de cause."""
    scripts = sorted(f.relative_to(RACINE).as_posix()
                     for base in (PAQUETS, MACHINES) for f, _ in _fichiers(base)
                     if not f.suffix)
    assert scripts == ["machines/sim/tete/aplay",                         # 17/12 : faux haut-parleur (séance muette)
                       "machines/sim/tete/arecord",                       # T121 (16/12) : faux micro de la tête
                       "packages/didier_sim/scripts/leds_sim_node",
                       "packages/didier_sim/scripts/partenaire_sim_node",   # lot T101 (15/12)
                       "packages/didier_sim/scripts/passant_sim_node",
                       "packages/didier_sim/scripts/servos_sim_node"]


# ------------------------------------------------------------------ package.xml

# Ce que colcon et l'exécution lisent ; test_depend à part (les tests ont leur table).
BALISES_XML = ("depend", "build_depend", "build_export_depend", "exec_depend")


def test_les_package_xml_disent_la_carte():
    """package.xml (hors test_depend) == dependances + lancement de la carte, aux dettes nommées
    près ([package_xml].absents) ; celles-ci exactes aussi."""
    absents = CONF["package_xml"]["absents"]
    fautes = []
    for paquet in _paquets():
        racine = ET.parse(paquet / "package.xml").getroot()
        xml = {e.text.strip() for b in BALISES_XML for e in racine.iter(b)} & NOMS
        carte = set(CONF["dependances"].get(paquet.name, [])) | set(
            CONF["lancement"].get(paquet.name, []))
        dette = set(absents.get(paquet.name, []))
        for c in sorted(carte - xml - dette):
            fautes.append(f"{paquet.name} : {c} dans la carte, absent du package.xml")
        for c in sorted(xml - carte):
            fautes.append(f"{paquet.name} : {c} dans le package.xml, absent de la carte")
        for c in sorted(dette - (carte - xml)):
            fautes.append(f"{paquet.name} : dette {c} soldée ou fausse — retire-la de [package_xml]")
    assert not fautes, "package.xml ≠ carte (D35) :\n" + "\n".join(fautes)


# ------------------------------------------------------------------ comparaisons de texte (D25)

def _compare_du_texte(n: ast.AST) -> bool:
    """`"<texte d'au moins 25 caractères avec ( = . ou {>" in …` : un test qui grave une ligne de
    source (mesure de la revue n°3, grossière : elle prend aussi des textes de doc ou de compose)."""
    return (isinstance(n, ast.Compare) and any(isinstance(o, (ast.In, ast.NotIn)) for o in n.ops)
            and isinstance(n.left, ast.Constant) and isinstance(n.left.value, str)
            and len(n.left.value) >= 25 and any(c in n.left.value for c in "(=.{"))


def test_comparaisons_de_texte_au_cliquet():
    n = sum(_compare_du_texte(x)
            for f, test in _fichiers(PAQUETS) if test
            for x in ast.walk(ast.parse(f.read_text(encoding="utf-8", errors="replace"))))
    plafond = CONF["comparaisons_de_texte"]["plafond"]
    assert n <= plafond, (f"{n} comparaisons de texte de source dans les tests > plafond {plafond} "
                          "(D25 : importer le contrat plutôt que graver la ligne du voisin)")
    assert n == plafond, f"{n} comparaisons de texte : baisse le plafond à {n} (il est à {plafond})"


# ------------------------------------------------------------------ cycles

def _graphe():
    """Code + lancement (ce que colcon et le démarrage ordonnent) ; les tests n'y sont pas."""
    g = {}
    for table in ("dependances", "lancement"):
        for source, cibles in CONF[table].items():
            g.setdefault(source, set()).update(cibles)
    return g


def _atteint(g, depart):
    vus, pile = set(), [depart]
    while pile:
        for m in g.get(pile.pop(), ()):
            if m not in vus:
                vus.add(m)
                pile.append(m)
    return vus


def _cycles(g):
    """Composantes fortement connexes de plus d'un paquet, triées."""
    composantes = set()
    for n in g:
        c = frozenset(m for m in _atteint(g, n) if n in _atteint(g, m)) | {n}
        if len(c) > 1:
            composantes.add(c)
    return sorted(sorted(c) for c in composantes)


def test_cycles_declares_seulement():
    reels = _cycles(_graphe())
    declares = sorted(sorted(c) for c in CONF["cycles"]["autorises"])
    assert reels == declares, ("cycles entre paquets ≠ [cycles] de architecture.toml (un cycle "
                               f"nouveau ne se déclare pas, il se casse) :\nréels    {reels}\n"
                               f"déclarés {declares}")


# ------------------------------------------------------------------ figure de la doc

def _figure() -> str:
    """Le bloc que docs/architecture.md doit porter entre ses marqueurs, calculé depuis le TOML."""
    lignes = ["```mermaid", "graph LR"]
    for source, cibles in sorted(CONF["dependances"].items()):
        lignes += [f"  {source} --> {c}" for c in sorted(cibles)]
    for source, cibles in sorted(CONF["lancement"].items()):
        lignes += [f"  {source} -. lance .-> {c}" for c in sorted(cibles)]
    lignes.append("  classDef cycle stroke:#c00,stroke-width:3px")
    lignes += [f"  class {','.join(c)} cycle" for c in sorted(sorted(c) for c in CONF["cycles"]["autorises"])]
    lignes += ["```", "", "Dépendances de test (en plus de celles du paquet) :", ""]
    lignes += [f"- `{s}` → {', '.join(f'`{c}`' for c in sorted(cs))}"
               for s, cs in sorted(CONF["dependances_test"].items())]
    lignes += ["", "Code de `machines/` :", ""]
    lignes += [f"- `machines/{s}` → {', '.join(f'`{c}`' for c in sorted(cs))}"
               for s, cs in sorted(CONF["machines"].items())]
    return "\n".join(lignes)


def test_la_figure_de_la_doc_suit_le_toml():
    texte = DOC.read_text(encoding="utf-8")
    debut, fin = "<!-- vue-archi:debut -->\n", "\n<!-- vue-archi:fin -->"
    assert debut in texte and fin in texte, f"marqueurs de la vue absents de {DOC.name}"
    actuel = texte.split(debut, 1)[1].split(fin, 1)[0]
    assert actuel == _figure(), (f"{DOC.name} ne suit plus architecture.toml ; remplacer le bloc "
                                 "entre les marqueurs par :\n" + _figure())


# ------------------------------------------------------------------ noms jamais définis

def _noms_inconnus(source: str) -> list:
    """(ligne, nom) lus dans le fichier sans y être liés nulle part (toutes portées confondues)."""
    lies = set(dir(builtins)) | {"__file__", "__path__"}
    noeuds = list(ast.walk(ast.parse(source)))
    for n in noeuds:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            lies.add(n.name)
        elif isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            lies.add(n.id)
        elif isinstance(n, ast.arg):
            lies.add(n.arg)
        elif isinstance(n, ast.alias):
            lies.add((n.asname or n.name).split(".")[0])
        elif isinstance(n, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and n.name:
            lies.add(n.name)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            lies.add(n.rest)
    if "*" in lies:     # import * : on ne sait plus ce qui est lié
        return []
    return sorted({(n.lineno, n.id) for n in noeuds
                   if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in lies})


def test_aucun_nom_jamais_defini():
    assert _noms_inconnus("def f() -> Optional[str]:\n    return os.sep\n") == [(1, "Optional"), (2, "os")]
    fautes = [f"{f.relative_to(RACINE)}:{ligne} : {nom}" for base in (PAQUETS, MACHINES)
              for f, _ in _fichiers(base) for ligne, nom in _noms_inconnus(f.read_text(encoding="utf-8"))]
    assert not fautes, "nom jamais défini (import oublié ?) :\n" + "\n".join(fautes)

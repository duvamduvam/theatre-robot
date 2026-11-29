"""Vue d'architecture vérifiée (décision de David du 29/11) — lit architecture.toml.

1. Cliquet de taille : un fichier de code qui dépasse le seuil ne grossit plus sans le dire.
2. Dépendances : un paquet n'importe que les paquets permis (on parle par contrats).
Stdlib seule : tourne partout, sans venv ROS.
"""
import ast
import pathlib
import tomllib

RACINE = pathlib.Path(__file__).resolve().parents[2]
PAQUETS = RACINE / "packages"
CONF = tomllib.loads((pathlib.Path(__file__).with_name("architecture.toml")).read_text())


def _code(paquet: pathlib.Path):
    """Fichiers .py de code d'un paquet (ni tests, ni build)."""
    for f in sorted(paquet.rglob("*.py")):
        parts = set(f.relative_to(paquet).parts)
        if parts & {"test", "tests", "build", "install", ".venv"}:
            continue
        yield f


def _paquets():
    return sorted(p for p in PAQUETS.iterdir() if p.is_dir() and not p.name.startswith("."))


def test_cliquet_de_taille():
    seuil, plafonds = CONF["taille"]["seuil"], CONF["taille"]["plafonds"]
    fautes = []
    for paquet in _paquets():
        for f in _code(paquet):
            rel = f.relative_to(RACINE).as_posix()
            n = sum(1 for _ in f.open(encoding="utf-8", errors="replace"))
            plafond = plafonds.get(rel, seuil)
            if n > plafond:
                fautes.append(f"{rel} : {n} lignes > plafond {plafond}")
    assert not fautes, ("fichier(s) trop gros — découper, ou monter le plafond dans "
                        "architecture.toml en le disant dans la PR :\n" + "\n".join(fautes))


def test_les_plafonds_visent_des_fichiers_existants():
    absents = [rel for rel in CONF["taille"]["plafonds"] if not (RACINE / rel).is_file()]
    assert not absents, f"plafonds orphelins (fichier déplacé ou découpé ?) : {absents}"


def _imports(f: pathlib.Path):
    arbre = ast.parse(f.read_text(encoding="utf-8", errors="replace"))
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield a.name.split(".")[0]
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            yield n.module.split(".")[0]


def test_dependances_entre_paquets():
    permis = CONF["dependances"]
    noms = {p.name for p in _paquets()}
    fautes = []
    for paquet in _paquets():
        if paquet.name not in permis:
            fautes.append(f"{paquet.name} : paquet absent de [dependances] (le déclarer)")
            continue
        for f in _code(paquet):
            for m in set(_imports(f)):
                if m in noms and m != paquet.name and m not in permis[paquet.name]:
                    fautes.append(f"{f.relative_to(RACINE)} importe {m} (non permis)")
    assert not fautes, ("dépendance hors architecture — passer par un contrat, ou la déclarer "
                        "dans architecture.toml en le disant dans la PR :\n" + "\n".join(sorted(fautes)))

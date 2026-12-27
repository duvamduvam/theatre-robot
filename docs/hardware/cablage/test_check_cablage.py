#!/usr/bin/env python3
"""Cas gravés de check_cablage.py : chaque attendu est écrit en clair, jamais recalculé avec la
table testée (un test qui recalcule l'attendu ne fait rougir aucune mutation, vu le 14/09).

Usage : python3 test_check_cablage.py   (ou pytest sur ce fichier) ; code de retour 1 si un cas échoue.
"""
import csv
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI))
import check_cablage as cc                   # noqa: E402

CAHIER = ICI / "cahier-cablage.csv"


def _controle_mute(mutations: dict) -> list[str]:
    """Erreurs du vrai cahier après mutations {(repère, colonne): valeur}."""
    with CAHIER.open(encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f, delimiter=";")
        champs, lignes = lecteur.fieldnames, list(lecteur)
    for ligne in lignes:
        for (rep, col), val in mutations.items():
            if ligne["repere"] == rep:
                ligne[col] = val
    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / "cahier.csv"
        with chemin.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=champs, delimiter=";", lineterminator="\n")
            w.writeheader()
            w.writerows(lignes)
        return cc.controler(chemin)[1]


def test_cahier_vert():
    assert _controle_mute({}) == []


def test_g23_trop_fin_rougit():
    # G23 apparié à P26 (10 A) : 1,5 mm² exigés au moins
    assert _controle_mute({("G23", "section_mm2"): "1.0"}) == [
        "G23: section 1.0 mm² < 1.5 mm² exigés par le fusible de 10.0 A de P26 (paire)"]


def test_g25_ampli_trop_fin_rougit():
    assert _controle_mute({("G25", "section_mm2"): "2.5"}) == [
        "G25: section 2.5 mm² < 4.0 mm² exigés par le fusible de 25.0 A de P28 (paire)"]


def test_g32_klaxon_trop_fin_rougit():
    assert _controle_mute({("G32", "section_mm2"): "0.75"}) == [
        "G32: section 0.75 mm² < 1.5 mm² exigés par le fusible de 10.0 A de P44 (paire)"]


def test_g_sans_section_rougit():
    assert _controle_mute({("G05", "section_mm2"): ""}) == [
        "G05: section — mm² < 4.0 mm² exigés par le fusible de 25.0 A de P42 (paire)"]


def test_paire_absente_rougit():
    assert _controle_mute({("G28", "note"): "paire avec P99"}) == ["G28: paire avec P99, absent du cahier"]


def test_regle_des_p_toujours_la():
    # la règle 2 (section d'un « + » contre son propre fusible) n'est pas relâchée
    assert _controle_mute({("P43", "section_mm2"): "1.0"}) == [
        "P43: section 1.0 mm² < 1.5 mm² exigés par un fusible de 10.0 A"]


if __name__ == "__main__":
    echecs = 0
    for nom, cas in list(globals().items()):
        if nom.startswith("test_"):
            try:
                cas()
                print("ok    ", nom)
            except AssertionError as e:
                echecs += 1
                print("ÉCHEC ", nom, e)
    sys.exit(1 if echecs else 0)


def test_boitier_de_chaque_convertisseur_relie_a_son_entree():
    """Borne FG des Mean Well (27/12) : un pont vers le « − » d'ENTRÉE de chacun, jamais ailleurs."""
    import csv
    from pathlib import Path
    with Path(__file__).with_name("cahier-cablage.csv").open(encoding="utf-8") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    ponts = {(ligne["de"], ligne["a"]) for ligne in lignes if " FG" in ligne["de"] + ligne["a"]}
    assert ponts == {(f"{c} IN −", f"{c} FG (boîtier)") for c in (
        "SD-50B-5 n°2 (contrôle)", "SD-50B-5 n°1 (vision)", "SD-50B-12", "SD-150B-12 (audio)")}

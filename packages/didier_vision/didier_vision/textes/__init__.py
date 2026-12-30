"""Les textes donnés à l'IA : des fichiers `.md` en français dans ce dossier, jamais dans le code.

Un fichier = une présentation (pour les humains, jamais envoyée), puis des sections `## nom`. Les blancs autour d'une
section ne comptent pas. Lus au démarrage du nœud : modifier un texte = relancer la vision. Fichier ou section absents :
le nœud ne démarre pas et dit lequel manque.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

DOSSIER = Path(__file__).parent


@lru_cache(maxsize=None)
def sections(fichier: str) -> dict:
    """{nom: texte} des sections de `<fichier>.md` ; ValueError sur un nom en double."""
    morceaux = re.split(r"^## (.+)\n", (DOSSIER / f"{fichier}.md").read_text(encoding="utf-8"), flags=re.M)
    noms = [n.strip() for n in morceaux[1::2]]
    if len(set(noms)) != len(noms):
        raise ValueError(f"textes/{fichier}.md : une section est en double")
    return dict(zip(noms, (t.strip() for t in morceaux[2::2])))


def texte(fichier: str, section: str) -> str:
    """La section `section` de `textes/<fichier>.md`."""
    trouve = sections(fichier).get(section)
    if not trouve:
        raise ValueError(f"textes/{fichier}.md : section « {section} » absente ou vide")
    return trouve

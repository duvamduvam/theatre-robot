"""Les textes de l'IA vivent dans didier_vision/textes/*.md : chaque section est servie, une absente se dit."""
import re
from pathlib import Path

import pytest

from didier_vision import textes

PAQUET = Path(textes.__file__).parents[1]


def test_chaque_section_est_lue_par_le_code_et_l_inverse():
    code = "".join(f.read_text(encoding="utf-8") for f in sorted((PAQUET / "ai").glob("*.py")))
    lues = set(re.findall(r'texte\("([^"]+)", "([^"]+)"\)', code))
    ecrites = {(f.stem, s) for f in textes.DOSSIER.glob("*.md") for s in textes.sections(f.stem)}
    assert len(ecrites) == 50
    assert lues == ecrites


def test_section_absente_vide_ou_en_double(tmp_path, monkeypatch):
    monkeypatch.setattr(textes, "DOSSIER", tmp_path)
    textes.sections.cache_clear()
    try:
        (tmp_path / "a.md").write_text("Présentation.\n\n## un\n\nBonjour.\nEncore.\n\n## vide\n", encoding="utf-8")
        (tmp_path / "b.md").write_text("## un\nx\n## un\ny\n", encoding="utf-8")
        assert textes.texte("a", "un") == "Bonjour.\nEncore."
        for section in ("deux", "vide"):
            with pytest.raises(ValueError, match=f"a.md : section « {section} »"):
                textes.texte("a", section)
        with pytest.raises(ValueError, match="en double"):
            textes.texte("b", "un")
    finally:
        textes.sections.cache_clear()

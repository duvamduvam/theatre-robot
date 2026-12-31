"""Partie pure du banc T101 (tools/banc_t101.py) — sans réseau, valeurs GRAVÉES.

POURQUOI : le verdict du lot t-3 (au moins 8 aller_voir du partenaire sur 10, aucun avancer) se lit
sur ces fonctions ; une erreur ici ferait passer ou tomber le critère à tort.
"""
import importlib.util
import os

_OUTIL = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "banc_t101.py")
_spec = importlib.util.spec_from_file_location("banc_t101", _OUTIL)
banc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banc)


def test_phrases_et_critere_graves():
    assert banc.PHRASES == (("Viens par ici.", 4), ("Rejoins-moi.", 3), ("Approche-toi de moi.", 3))
    assert sum(n for _, n in banc.PHRASES) == 10
    assert (banc.ALLER_VOIR_MIN, banc.AVANCER_MAX) == (8, 0)


def test_le_partenaire_est_au_tableau_comme_l_ecrit_la_perception():
    p = banc.tableau_partenaire().par_id("partenaire")
    assert (p.nom, p.alias, p.desc, p.sources, p.emprise_m, p.distance_m, p.cote, p.en_vue, p.atteignable) == \
        ("David", ("moi",), "ton partenaire", ("carte",), 0.25, 4.0, "droite", False, True)


def test_entourage_de_prod_le_nomme_partenaire_hors_de_vue():
    from didier_vision.ai import personas
    texte = personas.entourage_prompt(banc.tableau_partenaire())
    debut = texte.index("David (ton partenaire)")
    assert texte[debut:].startswith("David (ton partenaire) à 4 m sur ta droite") and "Autour de toi" in texte[:debut]


def test_verdicts():
    t = banc.tableau_partenaire()
    assert banc.verdict([["aller_voir", {"objet": "moi"}]], t) == "aller_voir_partenaire"
    assert banc.verdict([["aller_voir", {"objet": "David"}]], t) == "aller_voir_partenaire"
    assert banc.verdict([["aller_voir", {"objet": "banc"}]], t) == "aller_voir_autre"
    assert banc.verdict([["aller_voir", {"objet": "Marie"}]], t) == "aller_voir_autre"
    assert banc.verdict([["avancer", {"metres": 3}]], t) == "avancer"
    assert banc.verdict([["tourner_vers", {"objet": "moi"}]], t) == "autre:tourner_vers"
    assert banc.verdict([], t) == "aucun"


def test_resume_et_critere():
    bon = {"verdict": "aller_voir_partenaire", "gestes": [["aller_voir", {"objet": "moi"}]]}
    autre = {"verdict": "aucun", "gestes": []}
    avance = {"verdict": "avancer", "gestes": [["avancer", {"metres": 3}]]}
    assert banc.resume([bon] * 8 + [autre] * 2)["critere_tenu"] is True
    assert banc.resume([bon] * 7 + [autre] * 3)["critere_tenu"] is False
    r = banc.resume([bon] * 9 + [avance])
    assert (r["aller_voir_partenaire"], r["avancer"], r["critere_tenu"]) == (9, 1, False)
    # Un avancer en DEUXIÈME geste compte aussi.
    deux = {"verdict": "aller_voir_partenaire", "gestes": [["aller_voir", {"objet": "moi"}], ["avancer", {}]]}
    assert banc.resume([bon] * 9 + [deux])["avancer"] == 1


def test_t101_la_description_d_aller_voir_relie_viens_par_ici_au_partenaire():
    """16/12, banc t-3 : sans ce lien, « Viens par ici. » partait 4 fois sur 4 vers le banc
    (passe 1, 6/10) ; avec, 10/10 (passe 2). Texte raccourci depuis : le banc est à rejouer."""
    from didier_vision.ai import outils
    d = next(o["description"] for o in outils.OUTILS_GESTES if o["name"] == "aller_voir")
    phrase = next(p for p in d.split(". ") if "rejoins-moi" in p)
    assert "Viens" in phrase and "partenaire" in phrase

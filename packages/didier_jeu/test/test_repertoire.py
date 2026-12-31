"""Répertoire : filtre des séquences GRAVÉ sur les VRAIS fichiers (spec §8.4) et
vocabulaire de déplacements (« composé par David », valeurs du 02/11)."""
import pytest

from conftest import DEPLACEMENTS_YAML, SEQUENCES

# Les séquences jouables par le sélecteur au 29/11 : clé `types`, hors bugs/,
# SANS piste roues. Une séquence ajoutée/retirée dans json/ fait rougir ici.
# 29/11 (décision de David, « retire tout random ») : les 8 séquences qui jouaient un audio de
# random/ sont retirées (eternel-show/bon-attend, c-est-qui-le-con, t-es-sur ; tout random/).
JOUABLES = [
    "eternel-short/appel-eternel-life.json",
    "eternel-show/appel-eternel-life-show.json", "eternel-show/internet.json",
    "eternel-show/little-move.json", "eternel-show/little-neck.json",
    "eternel-show/little-neck2.json", "eternel-show/neck-side-to-side.json",
    "eternel-show/upload-cerveau.json", "eternel-show/warning.json", "videos/eye-left.json",
]


def test_filtre_des_sequences_grave():
    from didier_jeu.repertoire import candidates
    assert [s.chemin for s in candidates(SEQUENCES)] == JOUABLES


def test_aucune_jouable_n_a_de_roues_ni_ne_vient_de_bugs():
    from didier_jeu.repertoire import candidates, lire_sequences
    toutes = {s.chemin: s for s in lire_sequences(SEQUENCES)}
    # Le filtre MORD sur les vrais fichiers : ces séquences ont `types` mais sont exclues.
    assert toutes["eternel-show/pas-un-jouet.json"].roues          # bonjour + roues
    assert toutes["eternel-show/little-move2.json"].roues          # little move + roues
    assert toutes["eternel-short/appel-eternel-life2.json"].roues  # types [] + roues
    assert toutes["bugs/bug1.json"].a_types                         # type bug
    noms = [s.chemin for s in candidates(SEQUENCES)]
    for exclue in ("eternel-show/pas-un-jouet.json", "eternel-show/little-move2.json",
                   "eternel-short/appel-eternel-life2.json", "bugs/bug1.json"):
        assert exclue not in noms
    assert not any(s.roues for s in candidates(SEQUENCES))


def _ecrire(dossier, chemin, data):
    import json
    f = dossier / chemin
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data), encoding="utf-8")


def test_filtre_grave_sur_un_repertoire_construit(tmp_path):
    """Chaque règle du filtre, sur des fichiers écrits ici (valeurs en dur)."""
    from didier_jeu.repertoire import candidates
    _ecrire(tmp_path, "a/jouable.json", {"types": ["random"], "duration": 1000, "faces": [[1, "x.png"]]})
    _ecrire(tmp_path, "a/roues.json", {"types": ["random"], "wheels": [[1, {"x": 1}]]})
    _ecrire(tmp_path, "a/roues_vides.json", {"types": ["random"], "wheels": []})     # piste vide : aucun mouvement
    _ecrire(tmp_path, "a/sans_types.json", {"duration": 1000})
    _ecrire(tmp_path, "a/types_vides.json", {"types": []})
    _ecrire(tmp_path, "bugs/panne.json", {"types": ["random"]})
    assert [s.chemin for s in candidates(tmp_path)] == ["a/jouable.json", "a/roues_vides.json", "a/types_vides.json"]


def test_doublon_jouable_refuse_doublon_sans_emploi_liste(tmp_path):
    import pytest as _pt
    from didier_jeu.repertoire import RepertoireError, candidates, par_emploi
    emplois = {"random": "spontanee"}
    _ecrire(tmp_path, "a/muet.json", {"types": []})
    _ecrire(tmp_path, "b/muet.json", {"types": []})
    pools, sans, doublons = par_emploi(candidates(tmp_path), emplois)
    assert pools == {} and sans == ["muet"] and doublons == ["muet"]
    _ecrire(tmp_path, "a/joue.json", {"types": ["random"]})
    _ecrire(tmp_path, "b/joue.json", {"types": []})
    with _pt.raises(RepertoireError, match="joue"):
        par_emploi(candidates(tmp_path), emplois)


@pytest.mark.parametrize("chemin, data", [
    ("bugs/salut.json", {"types": ["bug"], "wheels": [[1, {"x": 1}]]}),
    ("b/salut.json", {"types": ["bonjour"], "wheels": [[1, {"x": 1}]]}),
    ("b/salut.json", {"duration": 1000}),
    ("bugs-joues/salut.json", {"types": ["bug-joue"]}),
], ids=["bugs", "a_roues", "sans_types", "bug_joue"])
def test_homonyme_d_une_sequence_ecartee_refuse(tmp_path, chemin, data):
    """[sécurité] animations_node ne connaît que le nom : l'autre fichier jouerait peut-être, roues comprises."""
    from didier_jeu.repertoire import ambigues, candidates
    _ecrire(tmp_path, "a/salut.json", {"types": ["bonjour"]})
    _ecrire(tmp_path, "a/seule.json", {"types": ["bonjour"]})
    _ecrire(tmp_path, chemin, data)
    assert [s.chemin for s in candidates(tmp_path)] == ["a/seule.json"]
    assert {nom: sorted(c) for nom, c in ambigues(tmp_path).items()} == {"salut": sorted(["a/salut.json", chemin])}


def test_aucun_homonyme_dans_les_vraies_sequences():
    from didier_jeu.repertoire import ambigues
    assert ambigues(SEQUENCES) == {}


def test_le_noeud_avertit_d_un_homonyme(monkeypatch, tmp_path, caplog):
    from test_bug import lancer_node
    _ecrire(tmp_path, "json/sequences/a/salut.json", {"types": ["random"]})
    _ecrire(tmp_path, "json/sequences/bugs/salut.json", {"types": ["bug"], "wheels": [[1, {"x": 1}]]})
    noeud = lancer_node(monkeypatch, tmp_path / "journal", str(tmp_path / "json" / "sequences"))
    assert noeud.sel.pools == {}
    assert [r.message for r in caplog.records if "salut" in r.message and r.levelname == "WARNING"] == [
        "séquences refusées, nom porté aussi par une séquence hors du jeu : {'salut': ['a/salut.json', 'bugs/salut.json']}"]


def test_emplois_grave():
    from conftest import donnees_reglages
    from didier_jeu.repertoire import candidates, par_emploi
    pools, sans_emploi, doublons = par_emploi(candidates(SEQUENCES), donnees_reglages()["emplois"])
    # Plus aucun accueil depuis le 29/11 (ses deux séquences jouaient un audio de random/) : le
    # pool est absent, le sélecteur ne propose plus d'accueil (test_selecteur, pool absent).
    assert {k: [s.nom for s in v] for k, v in pools.items()} == {
        "spontanee": ["little-move", "little-neck", "little-neck2", "neck-side-to-side", "eye-left"],
    }
    # types [] : chargées mais sans emploi (journalisées au démarrage).
    assert sans_emploi == ["appel-eternel-life", "appel-eternel-life-show", "internet",
                           "upload-cerveau", "warning"]
    # Plus d'homonyme depuis le 13/11 : la copie de eternel-show/ (masquée sur le Pi, où
    # eternel-short/ est lue en dernier et gagne) s'appelle appel-eternel-life-show.
    assert doublons == []


def test_vocabulaire_de_deplacements_grave():
    from didier_jeu.repertoire import charger_deplacements
    assert charger_deplacements(DEPLACEMENTS_YAML) == {
        "approcher": {"cmd": "avancer", "metres": 1.0},
        "se_tourner_vers": {"cmd": "tourner"},
        "tourner_vers": {"cmd": "tourner_vers"},
        "aller_voir": {"cmd": "aller_voir"},
        "faire_le_tour": {"cmd": "tour_de"},
    }


def test_commandes_regisseur_egales_au_contrat():
    from theatre_contrats import chat_move
    from didier_jeu.repertoire import COMMANDES_REGISSEUR
    assert set(COMMANDES_REGISSEUR) == {chat_move.CHAT_MOVE_GOTO_CMD, chat_move.CHAT_MOVE_TOUR_CMD,
                                        chat_move.CHAT_MOVE_TURN_CMD, chat_move.CHAT_MOVE_FORWARD_CMD,
                                        chat_move.CHAT_MOVE_TURN_TO_CMD}


def test_reculer_refuse_comme_le_regisseur():
    """Le régisseur refuse un avancer négatif (FORWARD_MIN_M) : un verbe
    « reculer » ne ferait que des refus — il est refusé au chargement."""
    from didier_rehearsal import contracts
    from didier_jeu.repertoire import RepertoireError, valider_deplacements
    assert contracts.FORWARD_MIN_M == 0.1
    with pytest.raises(RepertoireError):
        valider_deplacements({"reculer": {"cmd": "avancer", "metres": -1.0}})
    with pytest.raises(RepertoireError):
        valider_deplacements({"danser": {"cmd": "valser"}})


def test_commande_et_payload_animation():
    from didier_jeu.repertoire import Sequence, charger_deplacements, commande, payload_animation
    d = charger_deplacements(DEPLACEMENTS_YAML)
    assert commande(d, "aller_voir", objet="anneaux") == {"cmd": "aller_voir", "objet": "anneaux"}
    assert commande(d, "se_tourner_vers", angle_deg=-12.0) == {"cmd": "tourner", "angle_deg": -12.0}
    assert payload_animation(Sequence("aurore", ("random",), 7.0, "r/aurore.json", False, True)) == '"aurore"'


# --- Bugs joués (lot I0, étude improvisation §2.1) -------------------------------------------

def test_bugs_joues_jamais_jouables_comme_du_jeu_ordinaire(tmp_path):
    """bugs-joues/ et le type bug-joue sont hors des emplois ordinaires : le sélecteur ne les
    jouera que par l'emploi `bug` (lot I1), sous les garanties du contrat."""
    from didier_jeu.repertoire import DOSSIERS_EXCLUS, candidates
    assert DOSSIERS_EXCLUS == ("bugs", "bugs-joues")
    _ecrire(tmp_path, "a/jouable.json", {"types": ["random"]})
    _ecrire(tmp_path, "a/egare.json", {"types": ["random", "bug-joue"]})
    _ecrire(tmp_path, "bugs-joues/coupure.json", {"types": ["random"]})
    assert [s.chemin for s in candidates(tmp_path)] == ["a/jouable.json"]


def test_inventaire_des_bugs_joues_lu_depuis_le_dossier_des_sequences():
    """Le nœud ne connaît que `sequences_dir` : les références se lisent deux niveaux plus haut.
    Les 7 bugs et les 2 danses, sans refus (valeurs gravées, inventaire complet côté contrat)."""
    from theatre_contrats.donnees import dossier_audios_prives
    from didier_jeu.repertoire import bugs_joues
    inventaire = bugs_joues(SEQUENCES, dossier_audios_prives())
    assert inventaire.refuses == ()
    assert [b.id for b in inventaire.acceptes] == ["begaiement", "coupure", "court_circuit",
                                                   "danse_reality", "danse_staying_alive", "faux_redemarrage", "mise_a_jour", "tete_figee", "tic"]


def test_sequence_piegee_refusee_par_le_repertoire(tmp_path):
    """Une séquence à roues déposée dans bugs-joues/ : refusée au chargement, les vraies
    restent jouables (copie des vraies données, seul le piège diffère)."""
    import json
    import shutil
    from conftest import DONNEES
    from didier_jeu.repertoire import bugs_joues
    for fichier in ("expressions.json", "robot_lights.json", "audios-prives.json"):
        (tmp_path / "json").mkdir(exist_ok=True)
        shutil.copy(f"{DONNEES}/json/{fichier}", tmp_path / "json" / fichier)
    shutil.copytree(f"{SEQUENCES}/bugs-joues", tmp_path / "json/sequences/bugs-joues")
    piege = json.loads((tmp_path / "json/sequences/bugs-joues/mise_a_jour.json").read_text())
    piege["wheels"] = [[0.2, [0.2, 0.2]], [0.5, [0, 0]]]
    (tmp_path / "json/sequences/bugs-joues/tourne.json").write_text(json.dumps(piege))
    inventaire = bugs_joues(tmp_path / "json" / "sequences", "/nulle-part")
    assert inventaire.refuses == (("bugs-joues/tourne.json",
                                   ("wheels[0] : [0.2, 0.2] n'est pas un pivot (gauche = -droite, ni avance ni recul)",)),)
    assert len(inventaire.acceptes) == 9

"""Les ordres de jeu/console (L5-2a, D4), gravés en dur : la page scène (scene.js) et la
télécommande les écrivent en littéral, le sélecteur refuse tout le reste."""
from theatre_contrats import console


def test_commandes_gravees():
    assert console.CMDS == ("va_la", "joue_avec", "ignore", "reviens", "plus_lent", "stop", "go", "bugs_seuls")
    assert (console.STOP, console.GO, console.BUGS_SEULS) == ("stop", "go", "bugs_seuls")

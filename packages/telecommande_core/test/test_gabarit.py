"""Le gabarit (spec L4 §5, précisé le 29/11) : `verifier_appareil` rend la liste des gestes qui restent.

Depuis L4d-1b (01/12, spec L4 décision 38), il n'en reste aucun : `machines/telecommande/machine.yml`
déclare la machine neuve (packages, launch, nœuds attendus, sentinelle) et ses packages sont dans les
trois listes gravées de test_arborescence.py. Tout geste qui réapparaît fait rougir ce test.
"""
from conftest import PKG
from theatre_gabarit.essais import verifier_appareil


def test_il_ne_reste_aucun_geste():
    assert not verifier_appareil(PKG)

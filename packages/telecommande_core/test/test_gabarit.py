"""Le gabarit (spec L4 §5, précisé le 29/11) : `verifier_appareil` rend la liste des gestes qui restent.

Depuis L4a-2 (la sim : service, épreuve, listes de la sim), il ne reste QUE ce qu'apporte L4d (la
machine : `machine.yml` déclaré, déploiement) ; la liste est gravée EN ENTIER. Tout autre geste qui
apparaît, ou un de ceux-là qui disparaît sans que le lot le dise, fait rougir ce test. L4d y mettra
`assert not gestes`.
"""
from conftest import PKG
from theatre_gabarit.essais import verifier_appareil

# L4d : machines/telecommande/machine.yml reste celui de l'ANCIENNE télécommande (le Pi `c` la garde
# jusqu'au premier roulage au sol de la neuve, spec L4 §1) ; la machine neuve (docker/, scripts/,
# compose ARM) est écrite depuis L4a-2 (l'image de la sim en vient), mais déclarée au déploiement par L4d :
# c'est alors seulement que ses packages entrent dans les trois listes gravées de test_arborescence.py.
GESTES_MACHINE_L4D = [
    'G8 machine : machine.yml sans packages, noeuds_attendus, sentinelle_build',
    'G8 liste gravée : « "telecommande": » à ajouter à CONTEXTES_DOCKERFILE de packages/didier_core/test/unit/test_arborescence.py',
    'G8 liste gravée : « "telecommande": » à ajouter à COPIES_EN_PLUS de packages/didier_core/test/unit/test_arborescence.py',
    'G8 liste gravée : « "telecommande/docker/arm/docker-compose-arm.yml" » à ajouter à COMPOSES_DOCKERFILE de packages/didier_core/test/unit/test_arborescence.py',
]


def test_les_gestes_restants_sont_ceux_de_l4d():
    assert verifier_appareil(PKG) == GESTES_MACHINE_L4D

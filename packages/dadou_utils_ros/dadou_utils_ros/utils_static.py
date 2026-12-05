"""SHIM de transition (lot L1a, 2026-11-02) — ce fichier DISPARAÎT au lot L5.

Le CONTRAT inter-machines (noms de topics, clés de payload, organes) vit
désormais dans le package `theatre_contrats` (packages/theatre_contrats du
mono-dépôt theatre-robot) ; il est ré-exporté ici pour que les 129 imports
existants `from dadou_utils_ros.utils_static import X` continuent de marcher
sans réécriture. Pour un code NEUF : importer theatre_contrats directement.

CONSÉQUENCE : tout environnement qui importe cette lib doit avoir
theatre_contrats sur son chemin — colcon (package dans src/ du workspace) dans
les conteneurs, conftest.py (sys.path) pour les tests hôte. Sans lui, TOUS les
nodes tombent à l'import, wheels_node compris.

Lot L5-5e : les constantes NON contrat ont quitté ce fichier — chemins, fichiers
JSON et logging vers didier_core/robot_static.py (seul lecteur), JSON_DIRECTORY et
les trois pins vers dadou_utils_ros/constantes.py (lues ici aussi) ; celles sans
lecteur (BUTTON, ERROR, EYE, EYE_VISUALS_PATH, LORA, MOUTH_VISUALS_PATH, MSG,
PAUSE, PLAY) et les copies déjà présentes dans robot_static (I2C_ENABLED,
DIGITAL_CHANNELS_ENABLED) sont supprimées. Plus personne n'importe ce fichier.
Supprimées au lot L1a car importées par personne (tools/inventaire.py) :
JSON_NOTES, NOTE, FILES. Supprimées au lot L5-5d avec le sous-paquet com/ (mort) :
IP, BAUD_RATE, DEVICE_MSG_SIZE.

Les tests de contrat des consommateurs (test_contrat_utils.py côté robot,
test_utils_static_contract.py côté control) figent les valeurs à travers ce
shim et rougissent à la moindre dérive.
"""

# ---------------------------------------------------------------- CONTRAT (ré-exporté de theatre_contrats)
from theatre_contrats.organs import *  # noqa: F401,F403
from theatre_contrats.topics import *  # noqa: F401,F403
from theatre_contrats.keys import *  # noqa: F401,F403

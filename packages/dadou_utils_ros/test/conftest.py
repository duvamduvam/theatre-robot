import os
import sys

# Le package s'importe depuis les sources (pas de colcon build sur l'hôte) :
# sa racine (packages/dadou_utils_ros) porte le module dadou_utils_ros/.
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PKG)

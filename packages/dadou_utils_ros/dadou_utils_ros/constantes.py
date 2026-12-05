"""Clés de config lues par dadou_utils_ros lui-même — PAS un contrat inter-machines.

Lot L5-5e (05/12) : le shim utils_static.py disparaît ; ces quatre clés y étaient définies et
sont lues ici (files/abstract_json_manager.py, utils/status.py) dans le dictionnaire de config
que le cœur remplit (didier_core/robot_config.py). Le cœur importe JSON_DIRECTORY d'ici ; les
trois pins ont aussi leur copie, de même valeur, dans didier_core/robot_static.py (antérieure
à L5-5e). Le contrat (organes, topics, clés de payload) vit dans theatre_contrats.
"""

JSON_DIRECTORY = 'json directory'

RESTART_PIN = 'restart pin'
SHUTDOWN_PIN = 'shutdown pin'
STATUS_LED_PIN = 'status pin'

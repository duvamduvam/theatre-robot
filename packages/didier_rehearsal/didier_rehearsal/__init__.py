"""didier_rehearsal — salle de répétition simulée (SIM-ONLY).

Package AUTONOME au sens de didier_drive : aucun import de dadou_utils_ros ni de didier_core
(robot_config/matériel) ; le journal JSONL (format boîte noire partagé) est
theatre_contrats.journal depuis L5-2b. Il n'est JAMAIS lancé par
didier_bringup (test anti-fuite : robot/tests/unit/test_rehearsal_contract.py).
Étude : docs/etude-repetition-simulee.md (§11 architecture, §12 variante retenue).
"""

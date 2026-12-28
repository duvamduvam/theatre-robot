"""Les ordres de la console de jeu, dans `jeu/console` (topics.JEU_CONSOLE) — lot L5-2a (D4).

StringTime, payload JSON `{"cmd": <CMDS>, "cible": <nom ou id>?}` ou battement `{"presence": true}`
(les deux peuvent voyager ensemble). Écrit par la page scène (scene.js), le pont web (arrêt
général et gros STOP : `{"cmd": STOP}`) et la télécommande ; lu par le sélecteur de jeu
(didier_jeu.selecteur.sur_console), qui refuse toute autre commande. Python PUR, stdlib seulement.

L'interrupteur de l'impro n'est PAS un ordre d'ici : il a son topic (`jeu/impro`, theatre_contrats.impro).
"""
VA_LA = "va_la"
JOUE_AVEC = "joue_avec"
IGNORE = "ignore"
REVIENS = "reviens"
PLUS_LENT = "plus_lent"
STOP = "stop"
GO = "go"
CMDS = (VA_LA, JOUE_AVEC, IGNORE, REVIENS, PLUS_LENT, STOP, GO)

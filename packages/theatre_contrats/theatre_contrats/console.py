"""Les ordres de la console de jeu, dans `jeu/console` (topics.JEU_CONSOLE) — lot L5-2a (D4).

StringTime, payload JSON `{"cmd": <CMDS>, "cible": <nom ou id>?}` ou battement `{"presence": true}`
(les deux peuvent voyager ensemble). Écrit par la page scène (scene.js), le pont web (arrêt
général et gros STOP : `{"cmd": STOP}`) et la télécommande ; lu par le sélecteur de jeu
(didier_jeu.selecteur.sur_console), qui refuse toute autre commande. Python PUR, stdlib seulement.

`{"cmd": BUGS_SEULS, "actif": true|false}` (25/12) : l'interrupteur « Bugs tout seuls », éteint au
démarrage. Ce n'est PAS un ordre : ni verrou, ni action coupée. `actif` est un booléen strict, sinon refusé.
L'état vrai est `bugs_seuls` dans `jeu/intention`.
"""
VA_LA = "va_la"
JOUE_AVEC = "joue_avec"
IGNORE = "ignore"
REVIENS = "reviens"
PLUS_LENT = "plus_lent"
STOP = "stop"
GO = "go"
BUGS_SEULS = "bugs_seuls"
CMDS = (VA_LA, JOUE_AVEC, IGNORE, REVIENS, PLUS_LENT, STOP, GO, BUGS_SEULS)

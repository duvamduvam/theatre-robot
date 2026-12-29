"""La table action -> touche du gant (spec L4 décision 79), partagée par le pilote série et celui de sim :
celle du YAML (`gant.touches`), ou celle que l'écran a changée, gardée dans `gant.memoire`.

Le fichier prime d'un seul bloc. Absent : la table du YAML. Illisible ou refusé par la règle du YAML
(`reglages.table_gant`, la même) : la table du YAML aussi ; `origine`, que le nœud
écrit au journal, dit pourquoi, et `refusee` le fait dire à l'écran. Écrit à côté puis renommé : une coupure de courant ne laisse jamais une moitié de table. Pas de fsync :
il se ferait dans le fil du tic, et une carte SD lente retiendrait un STOP. Jamais d'exception.
"""
import json
import os

from telecommande_core import reglages


class TableGant:
    def __init__(self):
        self.touches = {}       # action -> numéro de touche ; vide : pas de gant sur cette machine
        self.memoire = ""
        self.origine = "gant : table du YAML"       # dit au journal du nœud au démarrage
        self.refusee = False    # le fichier gardé est refusé : l'écran le dit (STOP a pu changer de bouton)

    def charger(self, gant):
        """`gant` : la section des réglages (reglages.valider)."""
        self.touches, self.memoire = dict(gant.get("touches") or {}), gant.get("memoire", "")
        if not self.touches or not self.memoire:
            return
        try:
            with open(self.memoire, encoding="utf-8") as f:
                self.touches = reglages.table_gant(json.load(f))
            self.origine = f"gant : table changée à l'écran, lue dans {self.memoire} : {self.touches}"
        except FileNotFoundError:
            pass
        except (OSError, ValueError, RecursionError) as erreur:      # JSON, UTF-8 et ReglagesError : ValueError
            self.origine = f"gant : {self.memoire} refusé, table du YAML ({erreur})"
            self.refusee = True

    def affecter(self, touches):
        """Met la table en service tout de suite ; vrai si elle est aussi gardée au redémarrage."""
        self.touches, self.refusee = dict(touches), False       # même pas gardée : plus celle du YAML
        if not self.memoire:
            return False
        provisoire = self.memoire + ".tmp"
        try:
            with open(provisoire, "w", encoding="utf-8") as f:
                json.dump(self.touches, f)
            os.replace(provisoire, self.memoire)
        except OSError:
            return False
        return True

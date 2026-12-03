"""Pilote `hote` du matériel (spec L4 décisions 40 et 58, L4d-1c c-3) : « Éteindre la télécommande »
écrit UN fichier, `hote.demande`, dans un dossier de l'hôte monté dans le conteneur
(`/run/didier-extinction` sous `/hote/extinction`, docker-compose-arm.yml). L'unité systemd
`didier-extinction.path` de l'hôte (machines/telecommande/systemd/) le voit et éteint le Pi ; le
conteneur n'a aucun autre droit sur l'hôte. `/run` est un tmpfs : une demande ne survit pas au
redémarrage (l'unité l'efface de toute façon avant d'éteindre).

Santé : `absent` (chemin vide : la machine n'a pas d'extinction), `erreur` (le dossier n'est pas
monté), `ok`. Aucune règle ici : `eteindre` rend vrai si la demande est écrite, la logique dit le
refus. Jamais d'exception.
"""
import os

from theatre_gabarit.pilotes import ABSENT, ERREUR, OK


class HoteFichier:
    def __init__(self):
        self.demande = ""

    def preparer(self, config):
        self.demande = config["hote"]["demande"]

    def eteindre(self):
        """Écrit la demande ; vrai si elle est posée."""
        if self.sante() != OK:
            return False
        try:
            with open(self.demande, "w", encoding="utf-8") as f:
                f.write("eteindre\n")
        except OSError:
            return False
        return True

    def sante(self):
        if not self.demande:
            return ABSENT
        return OK if os.path.isdir(os.path.dirname(self.demande)) else ERREUR

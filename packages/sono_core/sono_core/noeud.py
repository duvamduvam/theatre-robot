"""Nœud MINCE de la sono (geste G6) : un message = un appel à la logique, aucune règle
(verifier_appareil rougit sur tout `if` ici). La plomberie est dans theatre_gabarit.noeud.

Réglages ou manifeste illisibles : sortie code 2 (configuration refusée, message lisible) —
theatre_gabarit.noeud lit la configuration (`reglages.charger_config`) AVANT le pilote, et la
fabrique la reçoit (adresse du PCF8574, dossier des audios, durées). Horloge de la logique :
MURALE, seule exception du gabarit (le `debut_ms` publié est une heure, lue par la page scène)."""
from theatre_gabarit.noeud import NoeudAppareil, murale_ms

from sono_core import contrat, logique, reglages
from sono_core.pilotes import materiel, sim


def main():
    app = NoeudAppareil(contrat.NOM_NOEUD, contrat.NOM_APPAREIL,
                        {"sim": sim.fabrique, "materiel": materiel.fabrique}, reglages.charger_config,
                        # horloge MURALE : `debut_ms` de l'audio est comparé par la page scène à l'heure
                        # du navigateur (theatre_gabarit/noeud.py, en-tête « horloges »).
                        horloge_ms=murale_ms)
    regles = logique.Sono(app.pilote, *app.config)
    app.demarrer(regles.etat, regles.repos, regles.tic)
    app.abonner(contrat.AUDIO, regles.audio)
    app.abonner(contrat.RELAIS, regles.relais)
    app.tourner()


if __name__ == "__main__":
    main()

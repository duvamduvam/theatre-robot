"""Nœud MINCE de la sono (geste G6) : un message = un appel à la logique, aucune règle
(verifier_appareil rougit sur tout `if` ici). La plomberie est dans theatre_gabarit.noeud.

Réglages ou manifeste illisibles : sortie code 2 (configuration refusée, message lisible).
Les pilotes sont préparés (adresse du PCF8574, dossier des audios, durées) avant le premier
repos : NoeudAppareil construit le pilote AVANT de lire la config."""
import sys

from theatre_gabarit.noeud import NoeudAppareil

from sono_core import contrat, logique, reglages
from sono_core.pilotes import materiel, sim


def main():
    app = NoeudAppareil(contrat.NOM_NOEUD, contrat.NOM_APPAREIL,
                        {"sim": sim.fabrique, "materiel": materiel.fabrique})
    try:
        r = reglages.charger(app.config)
        manifeste = reglages.charger_manifeste(r["audio"]["manifeste"])
    except reglages.ReglagesError as erreur:
        app.ros.get_logger().error(str(erreur))
        sys.exit(2)
    app.pilote.preparer(r, manifeste)
    regles = logique.Sono(app.pilote, r, manifeste)
    app.demarrer(regles.etat, regles.repos, regles.tic)
    app.abonner(contrat.AUDIO, regles.audio)
    app.abonner(contrat.RELAIS, regles.relais)
    app.tourner()


if __name__ == "__main__":
    main()

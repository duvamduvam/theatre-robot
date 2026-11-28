"""Nœud MINCE de l'appareil (geste G6) : un message = un appel à la logique, aucune règle
(verifier_appareil rougit sur tout `if` ici). La plomberie est dans theatre_gabarit.noeud : elle
lit la configuration (`reglages.charger`, paramètre `config`) AVANT le pilote, la passe à la
fabrique, et sort en code 2 si elle est refusée (ReglagesError)."""
from theatre_gabarit.noeud import NoeudAppareil

from appareil_gabarit_core import contrat, logique, reglages
from appareil_gabarit_core.pilotes import materiel, sim


def main():
    app = NoeudAppareil(contrat.NOM_NOEUD, contrat.NOM_APPAREIL,
                        {"sim": sim.fabrique, "materiel": materiel.fabrique}, reglages.charger)
    regles = logique.Logique(app.pilote, app.config)
    app.demarrer(regles.etat, regles.repos, regles.tic)
    # APPAREIL : un app.abonner(contrat.<ORDRE>, regles.<ordre>) par topic d'ordre du contrat.
    app.tourner()


if __name__ == "__main__":
    main()

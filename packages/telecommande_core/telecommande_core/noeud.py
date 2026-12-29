"""Nœud MINCE de la télécommande (geste G6) : un message = un appel à la logique, aucune règle
(verifier_appareil rougit sur tout `if` ici). La plomberie est dans theatre_gabarit.noeud (état,
diagnostics, pilote, arrêt propre) et ros.py (les topics du robot).

Les trois entrées d'essai `telecommande/sim/*` passent par `abonner_sim` : avec le pilote matériel
(domaine 42, le Pi), elles n'existent pas (D42, L5-1b).

Réglages illisibles : sortie code 2 (configuration refusée) — theatre_gabarit.noeud lit la
configuration (`reglages.charger`) AVANT le pilote, et la fabrique la reçoit."""
import os

from theatre_gabarit.noeud import NoeudAppareil, maintenant_ms

from telecommande_core import contrat, logique, reglages, ros
from telecommande_core.pilotes import materiel, sim


def main():
    app = NoeudAppareil(contrat.NOM_NOEUD, contrat.NOM_APPAREIL,
                        {"sim": sim.fabrique, "materiel": materiel.fabrique}, reglages.charger)
    regles = logique.Telecommande(app.pilote, app.config, ros.editeur(app.ros),
                                  journal=app.ros.get_logger().info, domaine=os.environ.get("ROS_DOMAIN_ID"))
    app.ros.get_logger().info(app.pilote.gant.origine)
    app.demarrer(regles.etat, regles.repos, regles.tic)
    app.abonner_sim(contrat.SIM_TOUCHER, regles.toucher_sim)
    app.abonner_sim(contrat.SIM_MANCHE, regles.manche_sim)
    app.abonner_sim(contrat.SIM_FIGER, regles.figer_sim)
    ros.lire(app.ros, {contrat.CORPS_ETAT: regles.corps, contrat.REHEARSAL_STATE: regles.seance,
                       contrat.SCENE_OBJETS: regles.objets, contrat.CATALOGUE: regles.catalogue,
                       contrat.JEU_INTENTION: regles.intention}, maintenant_ms)
    ros.ecouter_battement(app.ros, regles.battement, maintenant_ms)
    app.tourner()


if __name__ == "__main__":
    main()

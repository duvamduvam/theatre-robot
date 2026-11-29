"""Le gabarit (spec L4 §5, précisé le 29/11) : `verifier_appareil` rend la liste des gestes qui restent.

Pour L4a-1 elle n'est PAS vide, et elle est gravée EN ENTIER : ce qui manque est exactement ce que
L4a-2 (la sim : service, épreuve, listes de la sim) et L4d (la machine : `machine.yml`, déploiement)
apportent. Tout autre geste qui apparaît, ou un de ceux-là qui disparaît sans que le lot le dise,
fait rougir ce test. Le lot qui comble une ligne la RETIRE d'ici ; L4d y mettra `assert not gestes`.
"""
from conftest import PKG
from theatre_gabarit.essais import verifier_appareil

# L4d : machines/telecommande/machine.yml reste celui de l'ANCIENNE télécommande (le Pi `c` la garde
# jusqu'au premier roulage au sol de la neuve, spec L4 §1) ; la machine neuve (docker/, scripts/,
# compose ARM, packages) est écrite en L4a-2 pour la sim, et déclarée au déploiement par L4d.
GESTES_MACHINE_L4D = [
    'G8 machine : machine.yml sans packages, noeuds_attendus, sentinelle_build',
    'G8 machine : docker/arm/docker-compose-arm.yml absent ou sans service',
    'G8 liste gravée : « "telecommande": » à ajouter à CONTEXTES_DOCKERFILE de packages/didier_core/test/unit/test_arborescence.py',
    'G8 liste gravée : « "telecommande": » à ajouter à COPIES_EN_PLUS de packages/didier_core/test/unit/test_arborescence.py',
    'G8 liste gravée : « "telecommande/docker/arm/docker-compose-arm.yml" » à ajouter à COMPOSES_DOCKERFILE de packages/didier_core/test/unit/test_arborescence.py',
]

# L4a-2 : le service de sim neuf (qui remplace l'ancien), son épreuve de fumée, et toutes les listes
# gravées de la sim qui les nomment.
GESTES_SIM_L4A2 = [
    'G9 sim : service « telecommande » sans « stop_signal: SIGINT » (ros2 launch en PID 1 ignore SIGTERM)',
    'G10 fumée : aucune épreuve id = « telecommande » dans machines/sim/fumee/plan.toml',
    'G9 liste gravée : « "machines/telecommande/docker" » à ajouter à test_chemins_images_graves de packages/didier_core/test/unit/test_fumee_programme.py',
    'G9 liste gravée : « "machines/telecommande/docker" » à ajouter à test_images_deduites_du_compose de packages/didier_core/test/unit/test_fumee_programme.py',
    'G10 liste gravée : « "telecommande" » à ajouter à IDS de packages/didier_core/test/unit/test_fumee_programme.py',
    'G10 liste gravée : « "telecommande": » à ajouter à test_valeurs_attendues_du_plan_gravees de packages/didier_core/test/unit/test_fumee_programme.py',
    'G10 liste gravée : « ("telecommande", "validate-telecommande.sh" » à ajouter à test_valeurs_attendues_du_plan_gravees de packages/didier_core/test/unit/test_fumee_programme.py',
    'G10 liste gravée : « telecommande, » à ajouter à test_choisir_refuse_un_id_inconnu_avec_la_liste_des_valides de packages/didier_core/test/unit/test_fumee_programme.py',
    'G10 liste gravée : « "validate-telecommande.sh" » à ajouter à test_le_plan_actuel_donne_sept_demarrages_de_sim de packages/didier_core/test/unit/test_fumee_programme.py',
    'G10 liste gravée : « "telecommande" » à ajouter à test_ordre_canonique_des_epreuves de packages/didier_core/test/unit/test_fumee.py',
    'G10 liste gravée : « ("telecommande", "non_lance") » à ajouter à test_completer_marque_non_lancees_les_suivantes de packages/didier_core/test/unit/test_fumee.py',
    'G10 liste gravée : « {"id": "telecommande" » à ajouter à test_page_verte_porte_sha_rtf_et_verifications de packages/didier_core/test/unit/test_fumee.py',
    'G10 liste gravée : « "telecommande": "non_lance" » à ajouter à test_ligne_historique_format_grave de packages/didier_core/test/unit/test_fumee.py',
    'G10 liste gravée : « "validate-telecommande.sh" » à ajouter à test_les_compteurs_gravees_sont_ceux_des_scripts_de_verification de packages/didier_core/test/unit/test_fumee.py',
    'G10 liste gravée : « "validate-telecommande.sh" » à ajouter à EPREUVES de packages/didier_core/test/unit/test_compose_sim.py',
    'G10 liste gravée : « "validate-telecommande.sh" » à ajouter à SIM_A_PLAT de packages/didier_core/test/unit/test_arborescence.py',
    'G10 liste gravée : « ("telecommande", "validate-telecommande.sh » à ajouter à EPREUVES de machines/sim/fumee_page.py',
]


def test_les_gestes_restants_sont_ceux_de_l4a2_et_l4d():
    gestes = verifier_appareil(PKG)
    assert [g for g in gestes if g.startswith("G8 ")] == GESTES_MACHINE_L4D
    assert [g for g in gestes if not g.startswith("G8 ")] == GESTES_SIM_L4A2

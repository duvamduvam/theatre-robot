"""Ticket D6 (L5-4, 05/12) — le parc de la sim GRAVÉ UNE SEULE FOIS pour les tests du cœur.

Ajouter un appareil obligeait à recopier les mêmes deux listes (les services du compose de la sim,
les épreuves du plan de fumée) dans 22 listes de cinq fichiers. Ces tests en dérivent désormais
leurs attendus ici. C'est toujours une valeur ÉCRITE EN DUR, jamais lue dans le compose ni dans le
plan (le code testé) : un service ou une épreuve ajouté ou retiré sans qu'on l'ait voulu rougit.
Restent gravées dans leur test les valeurs propres à un service ou à une épreuve (compteurs,
motifs, délais, pages de fumée) et les valeurs de sécurité (STOP, whitelist du pont web).
Ce module n'est pas un test (pas de préfixe test_) : pytest ne le collecte pas.
"""

# Les services de machines/sim/docker-compose.yml, dans l'ordre du fichier. `monde` (Gazebo, les
# épreuves) n'est la machine d'aucun Pi ; chaque autre service est une machine du parc : conteneur
# didier-sim-<service>, image construite depuis machines/<service>/docker.
# L3b (28/11) : + sono, 1er appareil du gabarit ; L4a-2 (29/11) : + telecommande, la neuve.
SERVICES_SIM = ("monde", "robot", "vision", "telecommande", "sono")
MACHINES_SIM = tuple(s for s in SERVICES_SIM if s != "monde")
CONTENEURS_SIM = tuple(f"didier-sim-{s}" for s in SERVICES_SIM)
# Monde et robot écrivent dans le même log/ (bilan L3d) ; chaque autre machine a son log-<service>.
JOURNAUX_PROPRES = tuple(s for s in MACHINES_SIM if s != "robot")

# Les épreuves de machines/sim/fumee/plan.toml, dans l'ordre du plan : (id, script lancé dans
# `monde`, None si l'épreuve n'en a pas). L3b (28/11) : + sono, après machines, sur la même sim.
# F2 (28/11) : + pannes (V-R2), après corps_sur, sur sa propre sim (scénario de pannes « demo »).
# L4a-2 (29/11) : + telecommande, après a1 (même scénario, sim NEUVE : GO y lance la séance).
# T6 (05/12) : validate-rehearsal-route.sh (V-R1) supprimé, versé dans TC23-TC24.
EPREUVES_PLAN = (
    ("image", None), ("demarrage", None), ("rtf", None),
    ("namespace", "validate-namespace.sh"), ("catalogue", "validate-catalogue.sh"), ("parle", None),
    ("edition", "validate-data-edit.sh"), ("machines", "validate-machines.sh"),
    ("sono", "validate-sono.sh"),
    ("audio", "validate-audio.sh"), ("corps_sur", "validate-corps-sur.sh"),
    ("pannes", "validate-rehearsal-faults.sh"), ("chantiers", "validate-rehearsal-chantiers.sh"),
    ("a1", "validate-jeu-a1.sh"),
    ("bugs", "validate-bugs.sh"),
    ("telecommande", "validate-telecommande.sh"),
    ("objets", "validate-objets.sh"), ("conversation", "validate-conversation.sh"),
)
IDS = [i for i, _ in EPREUVES_PLAN]
SCRIPTS = [s for _, s in EPREUVES_PLAN if s]

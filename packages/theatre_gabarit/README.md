# theatre_gabarit — ajouter un appareil au parc

Lot L3a (28/11), spec [`docs/spec-L3-gabarit-sono.md`](../../docs/spec-L3-gabarit-sono.md). Un
**appareil** est une machine du spectacle hors du robot (sono, lumières de scène…) : il tourne
sous le namespace du robot (`/<ROBOT_NAME>/`), publie UN état (enveloppe commune), reçoit des
ordres, et se voit sur la page scène (tuile « Appareils ») sans une ligne de code de page.

Deux moitiés, pour ne copier ni code ni JSON :
- une **bibliothèque** importée (`theatre_gabarit/`, 4 modules, inventaire gravé par test) ;
- un **squelette** mince (`squelette/`, `COLCON_IGNORE`), recopié et renommé par
  `tools/nouvel_appareil.py` : des fichiers à trous (`APPAREIL`) et des tests rouges qui disent
  quoi remplir. Le générateur n'édite **aucun** fichier partagé : ces gestes-là sont dits par
  `test_gabarit.py` (`verifier_appareil`).

## La bibliothèque

| Module | Rôle |
|---|---|
| `noeud.py` | `NoeudAppareil(nom_noeud, appareil, fabriques, charger)` (tient un nœud rclpy, pas d'héritage) : paramètres `pilote`, `config`, `sha_fichier` ; **la configuration est lue AVANT le pilote** (`self.config = charger(chemin)`, refus = `ValueError` -> sortie code 2, aucun pilote construit) ; état latché `<appareil>/etat` publié à chaque changement et au plus tard toutes les 2 s (`Battement`) ; `diagnostics` à 1 Hz (`niveau_diagnostic` : ERROR si un organe `absent`/`erreur`, WARN si un ordre refusé depuis < 10 s, sinon OK) ; sha lu dans `conf/DEPLOY_SHA` (`dev` si absent) ; `abonner(topic, rappel)` (StringTime `volatile(10)`, valeur décodée par `decode_or_raw`) ; `abonner_sim(topic, rappel)` : pareil, avec le pilote `sim` seulement — une entrée d'essai (`<appareil>/sim/…`) n'existe pas avec le pilote matériel (D42, L5-1b) ; `tourner()` : SIGINT/SIGTERM -> pilotes au repos, sortie 0 (les signaux sont pris par Python, pas par rclpy : le contexte ROS reste valide pendant le repos, qui peut donc PUBLIER — les Twist nuls de la télécommande, L4b ; dès le premier signal, les suivants sont ignorés : rien n'interrompt le repos) ; horloges : la logique reçoit `maintenant_ms` (MONOTONE) ou l'horloge passée en `horloge_ms` (aucun appareil n'en passe plus : la sono reste monotone et ne lit l'heure murale que pour publier son `debut_ms`, T5), l'enveloppe d'état porte toujours l'heure murale ; exception d'un rappel -> pilotes au repos, sortie 1 |
| `pilotes.py` | `choisir(nom, fabriques, ros_domain_id, config)` : `sim` ou `materiel`, construit par `fabrique(config)` ; **`sim` hors domaine 43 = `PiloteRefuse`, sortie code 2** ; `Familles(audio=…, relais=…)` : un attribut par famille de matériel, `preparer(*args)` transmis à chacune ; santé `ok` / `absent` / `erreur` |
| `lancement.py` | `groupe_appareil(paquet, executable, nom_noeud, config)` : arguments `robot_name`, `pilote` (défaut `materiel`), `config` ; UN `PushRosNamespace` absolu ; jamais `use_sim_time` |
| `essais.py` | `Enregistreur` (faux pilote qui note ses appels) ; `verifier_appareil(dossier)` : la liste des gestes restants (11 causes, docstring du module) ; `LISTES_A_ETENDRE` : les listes gravées des tests partagés où chaque appareil doit entrer |

**Règle d'émergence** : rien n'entre ici que la sono (`sono_core`, L3b) n'utilise ; un 5e module
exige un 2e appareil qui en a besoin. `verifier_appareil` exige que chaque appareil importe les
4 modules (cause 10).

**Les listes gravées** (bilan L3d, 28/11 : en L3b, la sono a dû étendre des dizaines de listes
écrites en dur dans les tests du contrat, du pont, du cœur et de la fumée, sans
qu'aucun texte ne les cite) : elles restent gravées — c'est ce qui fait rougir un appareil ajouté
ou retiré par erreur —, mais chacune est une ligne de `essais.LISTES_A_ETENDRE` (geste, fichier,
constante ou test, motif), et `test_gabarit.py` rend chaque liste où l'appareil manque comme un
geste : « G9 liste gravée : « "essai" » à ajouter à SERVICES_SIM de
packages/didier_core/test/unit/parc_sim.py ». **D6 (L5-4, 05/12) : 51 → 31 listes, 12 → 11
fichiers.** Les services de la sim et les épreuves du plan ne sont plus recopiés dans 22 listes du
cœur : ils sont gravés UNE fois dans `didier_core/test/unit/parc_sim.py` (`SERVICES_SIM`,
`EPREUVES_PLAN`), dont ces tests dérivent leurs attendus (les deux COMPTES gravés `{services}` et
`{apres_socle}` sont partis avec). Restent gravées chacune à part, exprès : les valeurs de
sécurité (whitelist et STOP du pont web, lectures jamais publiables), le registre et ses topics,
la tuile « Appareils » ligne par ligne, et ce qui est propre à une machine ou à une épreuve
(contexte Docker, compteurs, motifs, délais, pages de fumée). Pendant tous les gestes G1 à G10,
**aucun test du cœur ne rougit sans que `test_gabarit.py` le dise** (rejoué à blanc le 28/11 sur
l'appareil jetable `essai`, relevé
[`docs/seances/2026-11-28-chrono-L3.md`](../../docs/seances/2026-11-28-chrono-L3.md) § Bilan L3d).
Un test partagé renommé fait rougir `test_gabarit.py` de la sono (« introuvable ») : la table suit.

## Les gestes (numérotation du chrono, spec §10)

Exemple : `sono`. Chaque geste dit ce qu'il produit et le test qui passe au vert.

1. **G1 — générer** : `python3 packages/theatre_gabarit/tools/nouvel_appareil.py sono` (refus si
   l'appareil existe ou si le nom est réservé : `theatre_contrats.appareils.nom_reserve`, par exemple
   `lights`, déjà un topic). Écrit `packages/sono_core/`, `machines/sono/`, `machines/sim/sono/entree.sh`.
   Lancer `cd packages/sono_core && ../../.venv/bin/python -m pytest -q -o addopts=` : 5 tests
   rouges ; celui de `test_gabarit.py` liste les gestes restants, listes gravées comprises. Dans
   `packages/didier_core`, un seul test rougit dès G1 (l'inventaire des launch, geste G6) : il est
   dans la liste.
2. **G2 — contrat** : dans `packages/theatre_contrats/`, ajouter l'appareil à
   `appareils.REGISTRE` (topic d'état, topics d'ordres par type d'organe), ses topics à
   `topics.py`, à `test/test_inventaire.py` et au compte de `test/test_topics_relatifs.py` ;
   graver le registre dans `test/test_appareils.py`. Dans `sono_core/contrat.py` : `TOPICS` et
   les noms, depuis `theatre_contrats.topics` — tous sous le préfixe `sono/`, sauf `diagnostics` ; ce que l'appareil écrit chez les autres va dans `PUBLIES`, sous son préfixe lui aussi, sauf exception gravée avec sa raison dans `essais.PUBLIES_HORS_PREFIXE` (D28 : la télécommande et son Twist `cmd_vel_remote`). Le pont web et la page scène suivent seuls
   (whitelists, `stop_all`, tuile), mais leurs tests gravent les listes complètes : dès que
   l'appareil est au registre, `test_web_protocol.py` (whitelists, `STOP_REPETITION`, ordre du
   STOP), `test_panneau_appareils.py` (une ligne par appareil du registre) et
   `test_appareils.py::test_listes_derivees_du_registre` rougissent — `test_gabarit.py` les dit
   une par une (geste G2).
3. **G3 — réglages** : `reglages.py` (YAML + bornes dures, `ReglagesError`), `config/sono.yaml`
   (défauts sûrs), `machines/sono/sono.yaml` (câblage de CETTE machine, lu aussi par la sim),
   `test_reglages.py` (fichier chargé = dictionnaire gravé ; bornes refusées).
4. **G4 — logique** : `logique.py` PUR (stdlib, horloge en argument, pilotes injectés —
   `essais.Enregistreur` pour les tests), construite par le nœud avec `(app.pilote, app.config)` ;
   si la logique a besoin d'autre chose que les réglages (la sono : le manifeste des audios),
   `reglages.charger` le joint à la configuration (`sono_core.reglages.charger_config`) ; `etat(t_ms)` rend `(organes, refus)` construits par
   `theatre_contrats.appareils.organe_*` / `refus` ; `test_logique.py` gravé, bornes à leur limite.
5. **G5 — pilotes** : `pilotes/base.py` (un `Protocol` par FAMILLE de matériel, et `Pilotes`,
   une `Familles` qui en porte une par attribut), `sim.py` (mémoire), `materiel.py` (libs importées
   à l'appel ; matériel absent = `absent`, jamais d'exception) ; chaque `fabrique(config)` reçoit
   la configuration lue par le nœud et prépare ses familles (`pilotes.preparer(config)`) ;
   `test_pilotes.py` (faux exécutable en tête du PATH pour la commande exacte).
6. **G6 — nœud, launch** : `noeud.py` mince — un `app.abonner(...)` par ordre (`app.abonner_sim(...)` pour une entrée d'essai), **aucun `if`**
   (hors `__main__`) ; `launch/sono.launch.py` tient en `groupe_appareil(...)` ;
   `test_contrat_noeud.py` (noms, types, QoS, liste des `if`, namespace absolu ; motif
   `didier_corps_sur/test/test_contrat_node.py`) ; le launch entre dans l'inventaire gravé de
   `didier_core/test/unit/test_namespace_contract.py` (`test_les_neuf_launch_sont_inventories`).
7. **G7 — README-contrat** : `packages/sono_core/README.md`, 8 titres dans l'ordre (Rôle,
   Machine, Topics, Comportement, Pilotes, Simuler, Tester, Déployer), aucun trou `APPAREIL`.
8. **G8 — machine, CI** : `machines/sono/` — le Dockerfile, le compose ARM (avec
   `stop_signal: SIGINT`) et le script de lancement sont COMPLETS dans le squelette pour les 4
   packages de `machine.yml` ; le launch y est le PID 1 du conteneur (T3, T19), `verifier_appareil`
   refuse donc un `pid:`, `command:`, `entrypoint:` ou `extends:` du compose ARM, un ENTRYPOINT qui
   ne fait pas que sourcer le script, et un script qui ne finit pas par `exec ros2 launch` seul
   (ni tube, `&`, `||`, ni `exit` avant) ; il reste les listes apt et pip, `rpi/`, les `devices:` et montages
   propres au matériel (trou `APPAREIL` du compose ARM), et dans `machine.yml` : `packages`,
   `launch_cmd`, `noeuds_attendus`, `sentinelle_build` (déjà posés), `sha_deploye`,
   `audios_prives`, `dossiers_montes`, `fichiers_etc`… (tableau de `machines/README.md`). `deploy/hosts` (groupe, hôte
   `machine: sono` — rien d'autre : utilisateur et clé au groupe parent `didier_pi`) ; une ligne
   `suite:` dans `.github/workflows/tests.yml` ; listes gravées de `test_arborescence.py`
   (`CONTEXTES_DOCKERFILE`, `COPIES_EN_PLUS`, `COMPOSES_DOCKERFILE`, `HOTES_MACHINES`) et de
   `test_ci_workflow.py`. Vérifier : `cd deploy && ansible-playbook -i hosts deploy-pios.yml
   --syntax-check`. **Sha déployé** (`sha_deploye: true` : `conf/DEPLOY_SHA`, la version de la
   tuile « Appareils ») et **audios privés** (`audios_prives: true` : les audios et le manifeste
   `src/<nom>/medias/audios-prives.json`, vérifiés par `ecart-pi.sh` volet d) : lus par les rôles
   depuis L3c (spec L3 décision 23) ; l'image locale du compose ARM est construite par le rôle
   `conteneur` au premier déploiement.
9. **G9 — sim** : service `<nom>` dans `machines/sim/docker-compose.yml`, recopié du service
   `sono` (modèle) : le Dockerfile du Pi, domaine 43 littéral, `pilote:=sim` posé par l'entrée
   générée `machines/sim/<nom>/entree.sh` (complète), **`stop_signal: SIGINT`** (`ros2 launch` en
   PID 1 ignore SIGTERM : sans lui, `docker stop` tue à 10 s sans repos des pilotes), journaux
   dans `$DIDIER_SIM_JOURNAUX/log-<nom>`. Le programme de fumée prend seul, dans le compose, le
   conteneur, l'image (contexte du build + listes de `conf`), le dossier de journaux (créé avant
   `up`) et la récolte ; puis UNE liste gravée : `SERVICES_SIM` de
   `packages/didier_core/test/unit/parc_sim.py` (les tests du compose, de la fumée et des cœurs
   réservés en dérivent, D6).
   L'appareil apparaît dans la tuile « Appareils ».
10. **G10 — épreuve** : `machines/sim/validate-<nom>.sh` (modèle : `validate-sono.sh`), son
    `[[epreuve]]` (`id = "<nom>"`) dans `machines/sim/fumee/plan.toml`, et **son montage dans
    `monde`** : une ligne `- ./validate-<nom>.sh:/home/ros2_ws/validate-<nom>.sh:ro` dans les
    volumes du service `monde` (un montage par script, `verifier_appareil` le contrôle) ; l'épreuve
    dans `EPREUVES_PLAN` de `parc_sim.py` (l'ordre du plan, les scripts : D6), puis ce qui lui est
    propre (compte, script, motif et délai de `test_fumee_programme.py`, compteurs et pages de
    `test_fumee.py`, `fumee_page.EPREUVES`) ; fumée ciblée verte.
11. **G11 — déploiement** : `ansible-playbook -i hosts deploy-pios.yml -e target_group=sono`,
    `./ecart-pi.sh sono --graver`, puis `./ecart-pi.sh sono` vert.

`test_gabarit.py` vert = gestes G2, G6 (partie nœud, 4 modules, inventaire), G7, G8 (machine,
compose ARM, CI, listes), G9, G10 faits ; les autres tests de l'appareil disent le reste.

## Tester

```bash
cd packages/theatre_gabarit && ../../.venv/bin/python -m pytest -q -o addopts=
```

Gravé : les 4 modules ; `choisir("sim", …, 42)` lève ; `fabrique(config)` et `Familles` ;
`NoeudAppareil` (faux rclpy) lit la config avant le pilote, refus = code 2 ; battement à 2,0 s ;
niveaux de diagnostic ; `verifier_appareil` rougit pour chacune des 11 causes (un cas par cause,
dont `stop_signal` ARM et sim, montage du script, module non importé, liste gravée sans
l'appareil ou introuvable) ; l'appareil jetable `essai`, généré dans un dossier
temporaire avec les fichiers des listes gravées en liens, a ses tests rouges pour les bonnes
raisons, s'importe (fabriques à config), et sa liste de 73 gestes est gravée en entier.

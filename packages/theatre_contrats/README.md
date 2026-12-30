# theatre_contrats — le contrat commun du parc Didier

Ce que deux machines (robot, télécommande, vision, sim, page scène) doivent écrire
**pareil** pour se comprendre : noms de topics, clés de payload, noms d'organes, codec
StringTime, profils QoS. Créé au lot L1a (2026-11-02) pour remplacer
`dadou_utils_ros/utils_static.py` comme source du contrat ; ce shim de transition a été
supprimé au lot L5-5e (05/12) : chaque consommateur importe le contrat d'ici, nom par nom.

**Python pur, stdlib seulement** : s'importe sur le PC de dev sans ROS (seul `qos.py` utilise rclpy, importé à l'appel — d'où l'unique `exec_depend`). C'est un package
ament_python pour que colcon l'installe dans chaque conteneur (sim, robot, vision,
télécommande) — les nodes l'importent directement, donc **tout conteneur qui exécute du
code du parc doit avoir ce package dans son `src/`**.

## Ce que chaque module expose

| Module | Contenu | Règle |
|---|---|---|
| `organs.py` | les 10 organes de Didier (`FACE`, `NECK`, `LEFT_ARM`…, tuple `ORGANS`) | critère : topic consommé par un node actionneur du robot ; chaque nom est aussi topic, piste de séquence et clé de payload |
| `topics.py` | tous les noms de topics : organes (ré-exportés), `ANIMATION`, `ANIMATION_STATE`, `EXPRESSION`, `BOUCHE` (la bouche qui suit la voix, T198), `LIGHTS`, `SPEAK`, `SYSTEM`, `VISION_PERSON`, `VISION_PERSON_BOX`, `VISION_STATUS`, ceux du sélecteur de jeu (lot A1) `JEU_CONSOLE`, `JEU_INTENTION`, `JEU_CHAT_MOVE`, `JEU_JOURNAL`, du catalogue (L1c) `CATALOGUE`, `DEPLOY_SHA`, et de l'édition (L1d) `DATA_EDIT`, `DATA_EDIT_RESULT`, de la porte sim (L1d-2) `VALIDATION_SIM`, `VALIDATION_SIM_DEMANDE`, `ROUES_REFUSEES`, du tableau des objets (O0) `SCENE_OBJETS`, de l'improvisation (I0) `JEU_IMPRO`, `JEU_IMPRO_STATE`, `JEU_PROPOSITION`, `JEU_REPERTOIRE`, des appareils (L3a) `SONO_AUDIO`, `SONO_RELAIS`, `SONO_ETAT`, de la voix et des points d'intérêt du régisseur (L5-2b) `REHEARSAL_CHAT_MOVE`, `REHEARSAL_CHAT_MOVE_REPLY`, `REHEARSAL_POI_EVENT` | **relatifs**, jamais de `/` initial (namespace par robot au lot L1b) |
| `keys.py` | clés et valeurs de payload (`DURATION`, `KEYS`, `MODE`, `JOYSTICK`…) | valeurs de fil reprises à l'identique, incohérences historiques comprises (`UP = "UP"`) |
| `stringtime.py` | `decode(ros_msg, topic)` / `decode_payload(raw, topic)` **stricts** (invalide → `None` + log ERROR) ; `decode_or_raw(raw, topic="")` **tolérant** (invalide → la chaîne brute, log DEBUG) ; `loads(raw)` nu (lève comme `json.loads`) ; `encode(value, time_ms=0, anim=False, msg_type=None)` | chaque site d'appel garde SA variante — voir la docstring du module |
| `qos.py` | `volatile(depth=10)`, `latched()` (TRANSIENT_LOCAL, depth 1) | rclpy importé à l'appel ; latché = des DEUX côtés |
| `objets.py` | **lot O0** (18/11) : le contrat du **tableau des objets** (`topics.SCENE_OBJETS`, latché, écrivain unique `didier_perception/objets_node`) — forme d'un objet (`Objet`, champs de l'étude objets §6.2), `encoder` / `decoder` (enveloppe `{"v": 1, "t_ms", "pose", "objets"}`, objet illisible écarté et compté), `normaliser_nom` (LA clé de correspondance des noms du dépôt), `resoudre` (« le banc dont on parle » : `ici` / `pas_ici` / `inconnu`, §6.3), `PORTEE_M` (10 m, la borne d'un déplacement à un seul endroit), `cote`, `ou_dit` ; revue O1 (19/11) : `emprise_m` (taille de l'objet, null = inconnue), `PEREMPTION_S` (3 s, la péremption commune aux quatre lecteurs), `garde_geste` (LA garde des gestes de la bouche, appelée aussi par l'épreuve sim), décodeur sans exception sur un nombre absurde (défaut sûr, compté dans `anomalies`, phrase à journaliser : `avertissement`) | les lecteurs ne recalculent JAMAIS distance, azimut ni `atteignable` : ils lisent les champs ; JSON et non message typé : état sémantique pour LLM et sélecteur (justification en tête du module) |
| `impro.py` | **lot I0** (22/11) : le contrat de l'improvisation (étude `docs/etudes/etude-improvisation.md` §3.2, §4.1) — `jeu/impro` (commande "on"/"off", volatile), `jeu/impro_state` (`EtatImpro`, latché, causes gravées), `jeu/proposition` (`Proposition` du scénariste ; lot L2b : « jouer » un geste composé, `n` et `geste`, 16 Ko au plus, codes de refus `REFUS_GESTE` et de coupure), `jeu/repertoire` (lot L3 : la palette du scénariste, trois familles de noms décrits, `encoder_palette`, `decoder_palette`) | décodeurs sans exception (illisible = None ; état illisible = impro ÉTEINTE, `impro_allumee`) ; battement 2 s, péremption 3 s (`encore_allumee`) ; encodeurs qui lèvent ValueError |
| `dementi.py` | **lot S4-g g-1** (15/12) : le contrat du **démenti** (`chat_dementi`, nom relatif `dementi.TOPIC`, volatile, spec `docs/spec-S4-g-rattrapage.md` §2) — `{dit, fait, t_ms}` (`Dementi`) : « ce que Didier vient de dire contredit son corps », `t_ms` = l'heure de la ligne `chat_transcript` démentie (horloge de la bouche) | décodeur sans exception (illisible = None : jamais de rattrapage par défaut) ; encodeur qui lève ValueError ; textes du LLM tronqués, jamais refusés |
| `tour_spontane.py` | **lot B5d** (26/12) : `chat_prompt`, « prends la parole sur cette direction » — `{direction, raison}` du metteur en scène, plus `bug` quand le sélecteur de jeu y écrit la consigne d'un bug joué (dite pendant sa séquence, jamais hors d'elle), ou `due` quand c'est la réponse promise à quelqu'un (28/12 : l'impro éteinte ne la jette pas). Nom, plafond (600 caractères, faits ajoutés compris) et encodeur ; le décodeur vit chez le seul lecteur, `didier_vision.ai.reflection_contract` |
| `bugs_joues.py` | **lots I0, B2 et B5b** : les garanties des BUGS JOUÉS (`json/sequences/bugs-joues/`, type `bug-joue`) — roues obligatoires (pivots purs, consigne ≤ 0,29, jamais à plus d'un tour du cap de départ, rien la première seconde, images à 100 ms au moins, zéro 200 ms avant la fin), pas de `relay`, ≤ 30 s, sons ≤ 4 s (durée au manifeste), mouvement + son + lumière obligatoires, cou à 30°, **lot B5c** jamais un bras seul à moins de 30° de l'horizontale plus de 500 ms (consigne ≤ 16 ou ≥ 83), retour au repos, marque `apres_protocole_camera` (`bloque_hors_sim`, lu par `AnimationManager`), repos du visage et des lumières rétabli ; `lire(data_dir)` = inventaire acceptés/refusés ; `verifier_deroule` = type, durée et roues seuls, sans références, rejugés par `AnimationManager` au moment de jouer, et `fichiers` = signature du dossier (T196) ; **lot B2 bis** : l'avis de David au registre (`AVIS`, `NOTE_MAX_CHARS`, `lire_avis`, `garde_par_david`) | appliquées aussi par `donnees.verifier_sequence` à toute séquence de type `bug-joue` (donc par l'écrivain du robot) |
| `geste_libre.py` | **lot L2a** (29/12, spec `docs/spec-I3-scenariste.md` R1 et R2 bis) : le GESTE COMPOSÉ par le scénariste — `composer(geste, references) -> (séquence ou None, corrections)` ramène aux bornes le formulaire du LLM (ne lève jamais), `verifier(sequence, references) -> erreurs` rejuge ce qui arrive sur `animation` (`{"geste_libre": …}`) ; sens de chaque servo en tête du module | aucune borne recopiée : les vérifications de `bugs_joues` sont appelées ; 10 s au plus, liste fermée de clés, nom `geste-libre` réservé (`donnees.SEQUENCE_GESTE_LIBRE`) |
| `appareils.py` | **lot L3a** (28/11) : le contrat commun des **appareils** du parc (spec `docs/spec-L3-gabarit-sono.md` décisions 9-11) — `REGISTRE` (LA liste des appareils : topic d'état + topics d'ordres par type d'organe, lue par le pont web), `topics_etat()`, `topics_ordres(type)`, l'enveloppe d'état (`encoder_etat`, `organe_audio`, `organe_relais`, `refus`, `decoder_etat`), types d'organes `audio`, `relais`, noms réservés (`nom_reserve` : liste GRAVÉE `ESPACES_RESERVES` des espaces de topics existants, qu'une inscription au registre ne change pas, préfixes `cmd_vel`, `route`, `wheels`, `chat`, `rehearsal`, `e_stop`) | même enveloppe pour tout appareil, en sim comme en réel ; `decoder_etat` ne lève JAMAIS (illisible, > 64 ko en chaîne OU en dict décodé, > 16 organes, `valeur`/`detail` > 512, `nom`/`sha` > 64, autre appareil = None) ; `encoder_etat` lève ValueError |
| `donnees.py` | **lot L1d** : le contrat des DONNÉES du robot — `nom_valide`, `charger_references`, `verifier_sequence` (bornes roues comprises : consigne ≤ `VITESSE_ROUES_MAX` 0.89, tenue ≤ 60 000 ms, durée ≤ 300 000 ms, arrêt final `[0, 0]`), `verifier_expression`, `verifier_lumiere`, `verifier_brique`, `verifier_image` (PNG strict), `poser_entree`, empreintes (`empreinte_contenu`, `empreinte_roues`), lecture du registre `json/validations-sim.json` (`a_rejouer`, `roues_a_valider`, `roues_validees`, `orphelines`, `non_validees`, format unique `serialiser_registre` ; l'écrire est l'affaire de l'observateur de la sim, `didier_web.validation_sim`), `verdict_a_recharger` ; en ligne de commande : `python3 -m theatre_contrats.donnees non-validees <data_dir>` (code 1 si un élément attend la porte sim) | stdlib seule ; chaque `verifier_*` rend TOUTES les erreurs (liste vide = conforme) ; lu par les tests de `data/` ET par l'écrivain du robot — une règle se change ICI, jamais dans un test |
| `fils.py` | **lot L4c** (30/11, dette D27) : la forme des **fils du catalogue** (clé `playlists` du topic `catalogue`) — un fil `{nom, repliques}`, une réplique `{label, audio?, animation?, duration?}` ; `replique_valide`, `decoder(fils) -> (valides, écartés)` | ne lève jamais ; le lecteur (la télécommande) DIT ce qui a été écarté ; l'écrivain (`didier_web.web_catalog`) y est lié par un test |
| `console.py` | **lot L5-2a** (05/12, D4) : les ordres de `jeu/console` — `VA_LA`, `JOUE_AVEC`, `IGNORE`, `REVIENS`, `PLUS_LENT`, `STOP`, `GO`, tuple `CMDS` | lus par le sélecteur de jeu (tout autre ordre refusé), écrits par le pont web ; `scene.js` et la télécommande les écrivent encore en littéral |
| `chat_move.py` | **lot L5-2b** (05/12, D4, ex-`didier_rehearsal.contracts`) : la forme des demandes de `rehearsal/chat_move` (origines `CHAT_MOVE_ORIGINE_*`, marche `CHAT_MOVE_STOP`/`GO`/`PAUSE`, champ `CHAT_MOVE_PAUSE_OBJET`, gestes `CHAT_MOVE_*_CMD`, dont la halte `CHAT_MOVE_HALTE_CMD` du sélecteur seul) et des réponses (`CHAT_MOVE_REPLY_*`, raisons du sélecteur, genres du verrou), `lire_chat_move` (LA règle de lecture : marche normalisée, origine absente = `david`), `CHAT_MOVE_DIT_A` / `Dates` / `dates` / `lire_dit_a` (l'heure où David a dit son ordre, T207) | lue par le régisseur, le sélecteur et son relais dégradé ; noms repris à l'identique ; la bouche (`didier_vision`) écrit encore ses littéraux, égalités gravées côté cœur |
| `journal.py` | **lot L5-2b** (ex-`didier_core.diagnostic.journal`) : le format JSONL de la boîte noire (`make_event`, `Event`, `parse_line(s)`, `JournalWriter` à monotonie imposée, `JournalError`) | écrit par le régisseur et le sélecteur de jeu ; stdlib seule ; ni champ « à peu près » ni ligne hors d'ordre |
| `domaine.py` | **lot L5-2b** (05/12, D12) : LA lecture du domaine ROS — `DOMAINE_SIM` (43), `DOMAINE_ROBOT` (42), `lire_domaine` (« converti en nombre » : absent ou booléen refusé, entier ≥ 0 tel quel, sinon texte rogné en chiffres ASCII seulement, sans zéro en tête (« 043 » = octal pour rcl), puis entier ; illisible → `None`), `est_sim` | lu par toutes les gardes « simulation seulement » (deadman, corps sûr, vision, barrière de jeu, launch de sim, gabarit, pont web, régisseur) ; jamais 43 par défaut |

Ce qui n'est **pas** ici (pas un contrat) et vivait dans `utils_static.py` jusqu'à L5-5e :
chemins, fichiers JSON et logging, `SERIAL_ID`, `MSG_SIZE` →
`didier_core/robot_static.py` (le cœur est leur seul lecteur) ; `JSON_DIRECTORY` et les
broches lues par la lib → `dadou_utils_ros/constantes.py`.

## Règle : ce qui est physique est typé (décidée le 2026-11-11)

`StringTime` (du JSON dans une chaîne) est réservé aux **ordres de jeu** : animation, visage,
son, lumières, consignes de parole, états de séance. **Toute grandeur physique ou perçue
voyage dans un message ROS standard typé** — `Twist`, `LaserScan`, `Odometry`, `JointState`,
`PointStamped`, `DiagnosticArray`… — jamais dans un nouveau payload JSON. Pourquoi : le
middleware et les outils (enregistrement, tracé, moniteur de collision) ne comprennent que
les types ; un nombre caché dans une chaîne ne se trace pas et ne se vérifie pas.

Corollaire pour la santé du matériel : les prochains signaux (batterie, lidar, odométrie)
vont sur `diagnostics` (`diagnostic_msgs`), pas dans de nouveaux champs de `HardwareStatus`.
Les topics existants ne sont pas réécrits. Origine : `docs/etudes/etude-standards-robotique.md` §6.2.

## Tester

```bash
# depuis la racine du mono-dépôt (n'importe quel python avec pytest) :
.venv/bin/python -m pytest packages/theatre_contrats/test -q
```

Les tests gravent les valeurs **en dur** (`test_inventaire.py` : la liste complète de ce
qui est repris ; `test_stringtime.py` : les sorties du codec, cas invalides compris) :
ajouter ou changer un nom du contrat exige de toucher le test. Côté robot,
`test_contrat_utils.py` fige les mêmes valeurs en les important d'ici (depuis L5-5e ; le
test de la télécommande est parti avec elle en L4d-1c c-3).

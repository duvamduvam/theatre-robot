# Spec F1 — le programme de fumée (25/11/2026)

Lot F1 de l'étude `docs/etudes/etude-fumee.md` (§3 critères, §4 cible, §6 lots, §8.1 réponses
de David, §8 bis mesures F0). Remplace, à terme (F3), `machines/sim/fumee.sh` (1 250 lignes de
bash). **En F1, `fumee.sh` ne change pas** : les deux coexistent jusqu'à ce qu'ils rendent le même
verdict.

## 0. En une phrase

Un programme Python sans dépendance hors bibliothèque standard, piloté par un plan d'épreuves
déclaratif, qui rend pour chaque épreuve **vert, rouge ou invalide**, rejoue seule une épreuve
invalide, tourne sur n'importe quelle révision dans son propre arbre de travail, ne reconstruit
une image que si ses fichiers ont changé, et marche hors ligne.

## 1. Où et comment

- Code : `machines/sim/fumee/` (paquet Python : `__main__.py`, `plan.py`, `banc.py`, `sim.py`,
  `epreuve.py`, `gardiens.py`, `images.py`, `rapport.py`). Python 3.12, **bibliothèque standard
  seule** (le runner GitHub et le PC l'ont ; pas de PyYAML).
- Plan : `machines/sim/fumee/plan.toml` (`tomllib`).
- Lancement : `python3 -m fumee` depuis `machines/sim/` (une ligne d'appel documentée dans
  `docs/operations.md`).
- Cible de taille : **moins de 700 lignes** de code à nous (tests à part). Les scripts
  `validate-*.sh`, `capture_topics.py`, `captures.sh`, `coeurs_reserves.py`, `corps_sur_bringup.py`
  sont **réutilisés tels quels**.
- La page et l'historique restent ceux de `fumee_page.py` : le programme écrit un
  `resultat.json` et des lignes d'épreuve au **même format** que `fumee.sh` (champs de
  `CHAMPS_HISTORIQUE`), plus le statut `invalide`. `fumee_page.py` gagne seulement la lecture de
  `invalide` (pastille orange, ne compte pas comme rouge dans « due ? »).

## 2. Commande

```
python3 -m fumee [--rev <branche|sha|#PR>] [--epreuves a1,objets | --famille logique | --tout | --reprendre]
                 [--hors-ligne] [--minuterie] [--forcer-verrou] [--essai] [--profil …]
```

| Option | Effet |
|---|---|
| `--rev` | révision testée (défaut : `origin/main` à jour). Mise en place dans l'arbre de travail du programme, `~/tmp/didier/fumee-arbre` (worktree git, recréé si absent, jamais le checkout de David) |
| `--epreuves` / `--tout` | sous-ensemble ; les dépendances du plan (`demarrage`, `rtf`) sont ajoutées seules. **F2 (29/11)** : sans `--tout` ni sélection, une révision autre que `origin/main` ne joue que les épreuves de ses **chemins touchés** (§3 bis) ; `--tout` force tout le plan. Sur `origin/main`, défaut = tout le plan |
| `--famille` | (F2, 28/11) les épreuves du plan qui portent `famille = "<nom>"`, dans l'ordre du plan, précédées de `image` et `demarrage` **seuls** : `rtf` n'est ni joué ni exigé, aucune sonde avant les épreuves (`Contexte.rtf_exige` faux). Seule famille : `logique`. C'est la fumée du runner GitHub (`.github/workflows/fumee.yml`), où le RTF est sous le seuil. Famille sans épreuve dans le plan de la révision → refus |
| `--hors-ligne` | aussi détecté seul (DNS de `github.com` injoignable) : aucune reconstruction d'image (absente du cache → `invalide : hors ligne`), `conversation` en `non_lance (hors ligne)`, pas de `git fetch` (la révision doit être locale) |
| `--minuterie` | remplace `--si-due` : décide « due ? » avec les règles actuelles de `fumee_page.py due`, reporte sans page si le banc n'est pas sain. **F2 (28/11)** : lancé par `didier-fumee.service` ; tout le plan sur `origin/main` seulement ; « due ? » sur `origin/main` à jour (`--ref`) ; plages sans commit, rappel et notification de `fumee.sh` repris (`fumee/minuterie.py`) |
| `--essai` | marque la fumée « essai » (jamais référence, jamais commitée) |
| `--reprendre` | (ajout du 25/11, demandé par David) relit le dernier `resultat.json` de la **même révision** (même sha complet) dans le brut, garde ses épreuves vertes et ne rejoue que les rouges, invalides et non lancées, plus leurs dépendances (`image`, `demarrage`, `rtf`, toujours rejouées) et les relances de sim nécessaires. Le résultat fusionne les deux passes dans l'ordre du plan, et la page note « reprise de la fumée `<id>` : N épreuves gardées ». Aucune fumée de ce sha → refus clair (« rien à reprendre pour ce sha », code 2) ; toutes vertes → refus aussi |

Une sélection (`--epreuves`, `--famille`) est **marquée essai** : elle ne dit rien des épreuves non jouées,
elle ne doit jamais devenir la « dernière verte ». Une épreuve inconnue est refusée avant toute
commande, avec la liste des ids valides.

**Tranché en F2 (29/11) : une fumée partielle est TOUJOURS un essai, jamais une référence ; seule
une fumée complète de `origin/main` fait référence.** « Complète » : le résultat couvre tout le plan
de la révision (une reprise qui le couvre l'est). « De `origin/main` » : le sha testé est celui de
`origin/main` tel que le dépôt le connaît (`git fetch` fait en ligne). Une fumée de lot, choisie par
chemins ou complète par `--tout` ou par repli, est donc un essai : page sous
`~/tmp/didier/fumee-essais/`, jamais commitée, jamais « dernière verte » ; son verdict vit dans le
statut `fumee-locale` de la PR (§6 bis).

« Et dodo » (extinction) **reste dans `fumee.sh`** en F1 ; F3 tranchera.

## 3. Le plan (`plan.toml`)

Une entrée par épreuve, dans l'ordre d'exécution. Exemple :

```toml
[[epreuve]]
id = "a1"
script = "validate-jeu-a1.sh"
attendu = 14
motif = "=== A1"              # ligne finale « N OK, M KO »
delai_s = 1500
sim = { monde = "chantiers", regie = "jeu-a1", jeu = true }
corps_sur_arme = true         # exiger_corps_sur_arme + noter_verrous_pendant de fumee.sh
chemins = ["packages/didier_jeu/", "packages/didier_rehearsal/", "packages/didier_core/"]
bloque = []                   # épreuves rendues inutiles par un rouge de celle-ci
```

Champs : `id`, `type` (`script` par défaut ; `interne` pour `image`, `demarrage`, `rtf`, `parle`,
codées dans le programme), `script`, `attendu`, `motif`, `delai_s`, `sim` (monde, régie,
jeu, tête), `corps_sur_arme`, `facultative`, `chemins` (servira en F2, écrit dès F1), `bloque`,
`famille` (F2, 28/11). Table `[selection]` (F2, 29/11) : §3 bis.

**Famille `logique` (F2, 28/11).** Une épreuve qui ne dépend ni de l'horloge simulée ni de la
conduite : graphe ROS, contrats, catalogue, pont web, animations jouées en temps mural (la chaîne
roues seule tourne en `use_sim_time`). Scripts relus le 28/11 : `namespace`, `catalogue`, `parle`,
`machines`, `audio`. **Pas `edition`** : corps sûr armé exigé et piste de roues jouée. Le plan
refuse une famille inconnue, une famille sur le socle (`image`, `demarrage`, `rtf`), et une
famille `logique` avec `corps_sur_arme` ou un régisseur. Sans `--famille`, la porte rtf ne change
pas, pour toutes les épreuves, celles de la famille comprises.
Les **valeurs attendues** (aujourd'hui `ATTENDU_*` de `fumee.sh`) passent dans le plan avec
leur commentaire ; un test grave que le plan et `fumee.sh` donnent les mêmes valeurs tant que
les deux coexistent.

**§3 bis. Choix par chemins touchés (F2, 29/11).** Fichiers touchés = `git diff --name-only
--no-renames origin/main...<sha>` dans le dépôt. Pour chaque fichier, dans cet ordre (`plan.par_chemins`) :

1. le script d'une épreuve (`machines/sim/<script>`) → cette épreuve seule ;
2. couvert par `[selection] tout` (le banc lui-même : `machines/sim/`, dockers robot et vision,
   `packages/didier_sim/`, conf de la télécommande) → **tout le plan** ;
3. couvert par les `chemins` d'une épreuve **hors socle** → ces épreuves (« dossier/ » couvre tout
   ce qu'il contient, sinon le fichier exact). Les chemins du socle (`demarrage` : `machines/`,
   `packages/`) couvriraient tout : ils ne choisissent rien, le socle est toujours joué ;
4. couvert par `[selection] neutres` (doc, consignes, CI GitHub) → rien ;
5. sinon, chemin inconnu → **tout le plan** (repli).

Aucun fichier touché, ou `git diff` en échec → tout le plan. Seulement des neutres → refus (code 2,
« `--tout` pour tout jouer »). La page note le choix. Plan d'une révision sans `[selection]` : ni
neutres ni `tout`, donc tout fichier hors des `chemins` fait jouer tout le plan. Les dépendances
sont celles de `--epreuves` (le socle seul ; `corps_sur` n'est pas ajouté devant une épreuve à
corps sûr armé).

**Sim partagée.** Deux épreuves consécutives qui demandent la même `sim` partagent la même
sim (comme `namespace` → `audio` aujourd'hui). Une `sim` différente arrête et relance la sim
(comme `corps_sur`, `chantiers`, `a1`, `objets`, `conversation`).

Précision F1 : `neuve = true` dans `sim` (pour `objets`, qui ne doit pas hériter de l'état d'`a1`)
relance la sim si elle a déjà servi à une épreuve ; c'est ce qui donne les 6 démarrages du plan
actuel (7 depuis F2, 28/11 : `pannes`, V-R2, a sa sim au scénario `demo`). Le démarrage et la sonde d'une sélection prennent la sim de sa première épreuve.

**Bloquants.** `image`, `demarrage`, `rtf` et `corps_sur` bloquent tout ce qui suit (règle actuelle,
`bloque = ["*"]`), qu'ils soient rouges ou invalides.
Aucune autre épreuve ne bloque : un rouge n'arrête plus la fumée, toutes les épreuves rendent
leur compteur.

**Précisé le 30/11 (T11, décision de David).** Le 30/11 à 00:33, `corps_sur` est sortie rouge (24/25),
les six épreuves suivantes n'ont pas été lancées et la fumée de nuit a fini en 13 min au lieu de 65.
Désormais :

1. Une épreuve **bloquante rouge** est d'abord **rejouée une fois seule** (sim arrêtée, PC sous
   70 °C depuis le 06/12, sim neuve : mêmes gardes que le rejeu d'une invalide). Verte au rejeu : la fumée continue
   normalement, l'épreuve porte « rouge puis verte au rejeu (instable) » (détail de la page et
   note) : à voir comme instable, jamais caché. Encore rouge : le rouge reste (« rouge aussi au rejeu »).
2. **Avec `--tout` seulement** (c'est ce que lance `dodo`), les épreuves bloquées par une bloquante
   restée rouge sont **lancées quand même**. Leur statut est **`non_probante`** (champs `constat` =
   le statut réel, `bloquee_par`), page : pastille « non probante » et détail « non probante
   (bloquée par corps_sur) — constat : vert 18/18 ». Une `non_probante` ne compte **jamais** vert
   (bilan de la page, `rapport.verdict` : rouge même sans rouge à côté) : le verdict global reste
   rouge, et la règle de la spec A0 (pas de répétition sur un corps sûr en défaut) reste vraie pour
   le verdict : on recueille de l'information, on ne valide rien. Elles ne bloquent pas à leur
   tour.
3. Inchangé : hors `--tout` (fumées ciblées, minuterie, branche) le blocage est celui d'avant (`non_lance`) ; une
   bloquante **invalide** ou du socle (`image`, `demarrage`, `rtf` : sans elles la sim n'existe
   pas) bloque toujours sans rien lancer ; 88 °C arrête tout, même en `--tout`.

## 4. Trois verdicts

| Verdict | Quand |
|---|---|
| **vert** | compteur `N OK, 0 KO` avec `N = attendu`, code de retour 0 |
| **rouge** | compteur faux, banc sain pendant toute l'épreuve |
| **invalide** | un gardien a parlé pendant l'épreuve, ou l'enregistreur des captures est mort (« mesure invalide », déjà détecté), ou l'image manque hors ligne |

Gardiens, interrogés toutes les secondes pendant une épreuve (toutes les 5 s jusqu'au 06/12 : un saut
de moins de 85 à 88 °C passait entre deux relevés, T76) :

- **chaleur** : paquet CPU ≥ 85 °C (`sensors`, comme aujourd'hui). Le gardien **ne met plus la
  sim en pause** : il arrête l'épreuve (le script est tué), la marque `invalide : chaleur`,
  arrête la sim, attend que le paquet passe sous 70 °C (au plus 20 min ; 80 °C jusqu'au 06/12),
  relance la sim de l'épreuve et la rejoue. Deux rejeux au plus ; ensuite `invalide`, noté sur la page.
  Jamais au-delà de 90 °C (règle de David) : à 88 °C, arrêt immédiat de toute la fumée.
  Depuis le 06/12 aussi : pas de 1re épreuve au-dessus de 70 °C (attente sous 70 °C), et entre deux
  épreuves au-dessus de 80 °C, sim arrêtée et attente sous 70 °C ; chaque attente plafonnée à
  20 min (sinon `invalide`), chaque décision au journal, bilan thermique hors verdict
  (`docs/operations.md`, « Pauses de chaleur » et « Bilan thermique »).
- **temps réel** : sonde de 20 s avant la première épreuve de chaque sim (seuil 0,8). Sous le
  seuil : `invalide : temps réel`, une nouvelle tentative après 2 min, puis abandon.
- **réseau** (pour `conversation` seulement) : API injoignable → `non_lance (hors ligne)`.

Une fumée dont toutes les épreuves sont vertes ou facultatives non lancées est **verte** ; une
seule rouge la rend **rouge** ; sinon (au moins une invalide, aucune rouge) elle est
**invalide** et n'entre jamais dans « dernier vert ».

## 5. Images

Empreinte d'une image = sha256 des fichiers de `CHEMINS_IMAGES` (même liste que
`fumee_page.py`) qui la composent, posée en étiquette Docker (`didier.empreinte`) au build.
Image locale présente avec la même empreinte : **réutilisée**, jamais reconstruite. Sinon
reconstruite (en ligne) ou `invalide : hors ligne`. Fini « aucune fumée verte de référence, on
reconstruit tout ». `FUMEE_BUILD_ARGS` (frontend « labs » sur GitHub) est conservé.

## 6. Le banc (repris de `fumee.sh`, sans changement de règle)

Domaine 43 revérifié dans chaque conteneur ; sim de quelqu'un d'autre (`didier-sim-*` déjà là)
→ refus, jamais tuée ; verrou `~/tmp/didier/sim-occupee` (pose, péremption 6 h, `--forcer-verrou`) ;
flock contre deux fumées — **file d'attente depuis F2 (29/11)** : une fumée lancée à la main qui
trouve le verrou pris pose un ticket `<etat>/file/<ns>-<pid>`, l'annonce une fois (sortie et
journal), et attend son tour, au plus `FUMEE_VERROU_ATTENTE` (défaut 6 h ; 60 s auparavant), sans
toucher à la fumée en cours ; seul le plus ancien ticket vivant tente le verrou (premier arrivé,
premier servi), un ticket de processus mort est retiré ; la minuterie n'attend pas et ne passe
jamais devant un ticket (« reporté ») ; id et durée de la fumée comptent à partir du tour obtenu ; cœurs réservés (`coeurs_reserves.py`) ; profil d'énergie sur
secteur, rendu à la fin — depuis le 06/12 régime sobre FIXE (décision de David : prévenir plutôt
que réagir) : `balanced` toute la fumée (le réglage « auto » du 28/11, `performance` à chaud, est
supprimé), courbe forte des ventilateurs (`asusctl`) posée au départ et rendue à l'identique dans
le `finally`, `--profil performance|balanced` pour un essai, `aucun` pour ne rien toucher ;
`docs/operations.md`, « Régime sobre ») ; X d'une session pour Gazebo ; journaux récoltés
**avant** chaque arrêt de sim ; arbre de travail inchangé hors `docs/fumee` ; aucun commit
ailleurs que `docs/fumee` (et seulement depuis le checkout de main, `FUMEE_COMMIT`). **F2 (29/11)** :
page et historique ne s'écrivent dans `docs/fumee` du dépôt (`FUMEE_DEPOT`) que pour une référence
ET si ce checkout est sur la branche `main` ; sinon sous `~/tmp/didier/fumee-essais/` (le 28/11, la
fumée de nuit avait écrit dans le checkout de David, sur `etude-visage`). La décision « due ? » de la
minuterie lit le même dossier que celui où elle écrit. `FUMEE_SORTIE` l'emporte toujours.

### 6 bis. Statut sur la PR (F2, 29/11)

À la fin d'une fumée dont le sha n'est pas `origin/main` (pas la minuterie), le programme pose un
statut de commit GitHub sur ce sha : `gh api -X POST repos/<propriétaire>/<dépôt>/statuses/<sha>`
(dépôt lu dans l'URL de `origin`), contexte **`fumee-locale`**, état `success` / `failure` /
`error` pour vert / rouge / invalide, description seule, sans lien :
« `vert : 5 vertes, 0 rouges, 0 invalides, 0 non lancées (5 sur 16 du plan), 23 min` ». **Rien
d'autre** : ni note de la page, ni chemin du poste, ni nom de machine (dépôt public). Hors ligne ou
envoi en échec : le statut va dans `~/.local/state/didier-fumee/statuts/<sha>.json` (le plus récent
d'un sha remplace le précédent) et part au prochain passage en ligne du programme, minuterie
comprise (toutes les 30 min, dès le verrou obtenu, avant « due ? ») ; au dixième envoi en échec
en ligne (sha jamais poussé), il est abandonné, noté au journal. Jamais sur le runner GitHub
(`GITHUB_ACTIONS=true`) ; `FUMEE_STATUT=0` le coupe.
Toute variable `FUMEE_*` existante garde son sens.

## 7. Tests (CI, `packages/didier_core/test/unit/test_fumee_programme.py`)

Valeurs gravées, jamais recalculées par le code testé :

1. Lecture du plan : ordre, champs obligatoires, plan invalide refusé avec un message clair.
2. Mêmes valeurs attendues que `fumee.sh` (lu comme texte) tant que les deux existent.
3. Verdict d'une épreuve : vert, rouge, invalide (chaleur, enregistreur mort, hors ligne).
4. Verdict d'une fumée : vert / rouge / invalide ; facultative non lancée.
5. Rejeu : avec un faux exécuteur et un faux thermomètre, une épreuve invalidée est rejouée
   seule, deux fois au plus ; une épreuve rouge banc sain n'est **jamais** rejouée.
6. Bloquants : rouge de `corps_sur` (2 fois : lancement et rejeu) → suivantes `non_lance` ; rouge de `a1`
   → `objets` lancée. T11 (30/11) : rouge puis verte au rejeu → la fumée continue, verdict vert, mention ;
   `--tout` → suivantes `non_probante` (jamais vertes, verdict rouge, y compris par `main()`), sans
   `--tout` → `non_lance` ; socle rouge et 88 °C → rien derrière, même en `--tout`.
7. Regroupement des sims : le plan actuel donne exactement 6 démarrages de sim (7 depuis F2 : V-R2).
8. Empreinte d'image : stable, change si un fichier de `CHEMINS_IMAGES` change.
9. Hors ligne : aucune commande `docker compose build`, conversation `non_lance`.
10. Régime sobre (06/12) : faux `powerprofilesctl` et faux `asusctl` seuls dans le PATH (le faux
    système refuse le vrai) ; profil et courbe rendus sur chaque sortie (vert, rouge, invalide,
    88 °C, exception, Ctrl-C, SIGTERM, arrêt de sim qui lève) ; jamais `performance` à chaud ;
    relevé 1 s (saut 84 → 89 °C en 5 s pris à 86 °C). 18 mutants tués (`test_fumee_programme.py` § 10).
11. Famille `logique` (F2, 28/11) : choix sans `rtf` ni `edition` ; RTF à 0,700 → aucune sonde,
    tout vert ; les mêmes épreuves par `--epreuves` → sonde jouée deux fois, tout bloqué ;
    `main()` avec les variables du runner (cœurs vides, profil coupé, pas de `sensors`) → vert,
    essai, rien commité. Mutation : retirer `rtf_exige` de `Sim.preparer` rougit deux tests.
12. Minuterie de nuit (F2, 28/11) : pas due → rien, `git fetch` puis « due ? » `--ref origin/main` ;
    due → tout le plan, mode `minuterie`, verdict notifié ; plage sans commit (règles de `fumee.sh`,
    gravées) → reporté ; rappel au plus toutes les 12 h, bloquée comprise ; `--rev` ou sélection
    refusés ; unité installée par l'installeur sous un FAUX `systemctl` : `python3 -u -m fumee
    --minuterie`, aucune extinction. Onze mutations, toutes rouges.
13. Fin de F2 (29/11) : choix par chemins du plan actuel gravé (neutres, script exact, banc, inconnu,
    socle sans choix) ; branche → épreuves de ses chemins, essai, `git diff` gravé ; repli tout le
    plan, toujours essai ; neutres seuls → refus sans sim ; fumée complète de origin/main =
    référence ; page jamais dans `docs/fumee` d'un checkout hors `main` ; statut gravé (faux `gh` en
    tête du PATH), mis en file hors ligne puis envoyé, abandonné au dixième échec, jamais sur
    origin/main, GitHub ou coupé ; file d'attente (attend son tour, premier arrivé premier servi,
    minuterie derrière la file, ticket mort, refus au bout, 6 h par défaut). Dix-neuf mutations,
    toutes rouges.

Les appels système (docker, git, sensors) passent par **un seul** objet injecté, remplacé par
un faux dans les tests.

## 8. Critère de sortie de F1

- Fumée complète du nouveau programme sur le PC, **même verdict épreuve par épreuve** que
  `fumee.sh` sur le même sha.
- Une épreuve invalidée exprès (thermomètre forcé à 86 °C via `FUMEE_THERMOMETRE=<fichier>`,
  variable de test) est rejouée seule et finit verte.
- Une fumée relancée juste après une verte ne reconstruit aucune image (temps < 40 min).
- Une fumée lancée réseau coupé termine (`conversation` non lancée).
- Doc : `docs/operations.md` (commande, verdicts), `machines/sim/README.md`, `docs/chantiers.md`.

## 9. Ce que F1 ne fait pas

Choix des épreuves par chemins touchés, statut sur la PR et file d'attente (F2, **faits le 29/11**) ; suppression de `fumee.sh`
et minuterie basculée (F3 ; **minuterie basculée en F2 le 28/11**, `fumee.sh` gardé pour « et dodo ») ; workflow GitHub appelant le nouveau programme (F4 bis, après F1 :
**fait en F2 le 28/11**, `--famille logique`, à chaque PR).

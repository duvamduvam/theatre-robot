# Étude T90 — Didier coincé dans sa propre zone d'arrêt (06/12/2026)

Ticket [T90](../tickets.md), séance du 06/12 ([note](../seances/2026-12-06-seance-bugs.md)).
Étude écrite en Fable 5.2, sans code. Statut : **à trancher par David** (§5).

## 0. Résumé en cinq lignes

1. Didier s'arrête de lui-même à 60 cm d'un obstacle. Une fois là, sa sécurité lui interdit
   tout, y compris de tourner sur place : il ne peut plus en sortir seul.
2. Je recommande de **ne pas assouplir la sécurité** : ni pivot ni recul dans la zone d'arrêt.
   Le lidar ne voit que devant, les cotes du robot ne sont pas mesurées, il n'a jamais roulé.
3. À la place, **Didier s'arrête 20 cm plus tôt** quand c'est lui qui avance (à 80 cm au lieu
   de 60). Il reste alors dans la zone « ralenti », où tourner sur place est déjà permis.
4. S'il est quand même coincé (quelque chose est venu se coller à lui et ne part pas), il **le
   dit** et demande ton aide ; ta télécommande le sort, comme aujourd'hui.
5. Rien ne change dans le corps sûr. Tout se joue dans le jeu, donc en sim seulement pour
   l'instant (le jeu ne tourne pas encore sur le vrai robot).

## 1. Ce qui se passe, relu dans le code

- **Le piège est dans la construction, pas dans un réglage.** Toute avance vers un obstacle
  finit au même endroit : le corps sûr ralentit à 1,20 m, coupe à 0,60 m
  (`zones.py`), et ne relâche qu'à 0,65 m vus trois fois de suite. Didier s'arrête donc
  toujours juste *à l'intérieur* de la zone ARRET. Dans cette zone, `filtre.py` (étape 3) met
  zéro sur tout, rotation comprise. Le recul est refusé par ailleurs (`recul_aveugle`).
- **Le garage du 22/11** (`standoff_pour`) ne protège que « va voir X ». « Avance »,
  « approche-toi » et la route n'ont pas cette retenue : c'est par là que le cas est revenu.
- **Ce que le lidar voit** (calculé avec `couverture.py`, pose face avant, masque
  `[90, 270]`) : `avant` vrai, `arriere` faux, `flanc_g` faux, `flanc_d` faux. Un ARRET
  vient donc toujours de quelque chose **devant**.
- **Le pivot, en chiffres** (cotes par défaut, « estimées depuis les photos ») : la caisse
  tourne autour de l'essieu ; son point le plus éloigné (la flèche arrière) est à 0,65 m.
  Pendant un demi-tour, cette flèche vient balayer jusqu'à **0,45 m devant la face avant**.
  Garé à 0,55-0,60 m de la table, elle passerait donc à **10-15 cm de la table**. Si les
  coins arrière du robot sont pleins (0,78 m de l'essieu, point ouvert n° 1 de la relecture
  du 19/11), elle la **touche** de 3 cm. Les cinq cotes ne sont pas mesurées (A0-7).
- **Sur le vrai robot**, `angulaire_aveugle_autorise` est faux
  (`machines/robot/corps_sur.yaml`) : Didier n'y pivote jamais seul, zone ARRET ou pas. Et à
  0,3 rad/s, un demi-tour dure 10 s : la durée bornée (4 s) le couperait en trois morceaux.
- **Ce que le lidar ne voit pas**, à garder en tête pour tout ce qui suit : une seule nappe
  à 25 cm du sol. Invisibles : le plateau d'une table qui déborde de ses pieds, un objet
  couché ou une bordure sous 25 cm, ce qui est plus haut (guidon, bras tendu), une flaque
  (T93), une vitre, le vide. Et tout ce qui est sur les flancs et derrière.

## 2. Les options

| # | Option | Sûreté | Coût | Ce qu'elle supprime ou modifie |
|---|---|---|---|---|
| A | **Le jeu s'arrête avant la zone** : toute consigne *qui avance* est retenue dès que le corps sûr annonce un obstacle à 0,80 m ou moins ; un pivot pur passe | Aucune règle de sécurité touchée. Si le jeu se trompe, le corps sûr coupe à 0,60 m comme aujourd'hui | Petit : un abonnement à `corps_sur/etat` et une règle pure côté régisseur | Didier n'approche plus à moins de 0,80 m par ses propres moyens (0,60 avant). L'issue « stalled » d'une approche disparaît |
| B | **Pivot lent permis en ARRET**, dans le corps sûr : rotation pure, 0,3 rad/s au plus, seulement si l'obstacle est entre 0,50 et 0,60 m | **Affaiblie.** 10 cm de jeu sur des cotes non mesurées ; le lidar ne distingue pas une table d'un enfant ; la flèche balaie des flancs non vus alors qu'on *sait* qu'il y a quelque chose tout près | Moyen : nouvelle bande dans `zones`/`filtre`, tests gravés, mutants, épreuves, relecture adverse | **Contredit la décision du 02/11** (« rotation seulement si rien à moins de 0,6 m sur tout le tour, sinon gel ») et la ligne ARRET de la spec §5.1 |
| C | **Petit recul lent à l'aveugle** | **Non.** L'arrière n'est pas vu ; c'est ta place et celle des enfants qui suivent ; un trottoir derrière = chute ; pas d'odométrie pour borner la distance | Petit | **Contredit** « refus de tout mouvement vers ce que le lidar ne voit pas » (spec §2, §5.2) et « pas de recul autonome » (18/11) |
| D | **Recul « par où il est venu »**, appuyé sur la mémoire de ce qu'il a vu en arrivant | Meilleure que C sur le papier (ce sol était libre il y a 5 s), mais fausse dès que quelqu'un le suit, et c'est le cas normal en rue | Gros : mémoire de trajectoire, odométrie absente sur le robot. Usine à gaz | Même contradiction que C |
| E | **Sortie sur ton ordre seulement** | Sûre : c'est l'existant. La télécommande ne passe pas par le filtre (spec §0) | Nul | Rien. Mais Didier reste muet sur sa situation tant que la bouche ne la dit pas (§4) |

## 3. Recommandation : A + E, et la bouche qui dit vrai. B, C, D : non.

**Pourquoi pas le pivot en ARRET (B).** Géométriquement il passe, de 10 cm, avec des cotes
devinées. Mais la marge de 0,60 m n'est pas faite pour les tables : elle est faite pour ce
qui bouge et pour ce que la nappe ne voit pas. Le 02/11 tu as décidé que le gel près d'un
obstacle est un cas de *jeu* (il râle, il parle), pas un cas de mouvement. Rien de mesuré
depuis ne justifie de revenir dessus, et le robot n'a pas encore roulé. À rouvrir, si tu le
veux, à la relecture A0-8, **après** les cotes mesurées (A0-7) et le premier roulage.

**Pourquoi pas le recul (C, D).** Ton impression est la bonne. Aucun argument ne tient
contre « derrière, il ne voit rien et c'est là que tu marches ». Le jour où un capteur voit
l'arrière, la question se repose proprement ; pas avant.

**Ce que je propose de faire (lot T90-a).**

1. **Règle de jeu « il ne se gare jamais dans sa zone d'arrêt ».** Là où le régisseur
   fabrique les consignes d'avance (`didier_rehearsal`, logique pure de `goto.py`, qui sert
   aussi à la route) : si la consigne avance (v > 0) et que `corps_sur/etat` donne
   `d_min_m` ≤ marge d'arrêt + 0,20 m, la consigne part à zéro (les deux composantes : on
   ne transforme pas un arc en pivot). Un pivot pur n'est pas retenu. La marge est lue dans
   les réglages du corps sûr, comme le fait déjà `standoff_pour`, jamais recopiée. Les
   0,20 m couvrent l'arrondi de 5 cm de l'état publié, le retard de la chaîne et
   l'hystérésis de 5 cm ; à caler en sim dans le lot.
   Sans état lisible, le jeu ne retient rien : la sécurité, c'est le corps sûr, pas lui.
2. **Aucun fichier de `didier_corps_sur` ne change.** La spec A0 et les décisions du 02/11
   et du 18/11 restent entières. Le point 7 du README du corps sûr reçoit sa conclusion.
3. **Le geste refusé d'emblée.** En zone ARRET, le sélecteur connaît déjà la situation
   (`corps_etat.CorpsSur.retient`). Un ordre de roues y est refusé tout de suite, cause
   `corps_sur_zone`, au lieu d'être accepté puis de caler 2 s plus tard.
4. **T95** (« regarde X » derrière lui) suit la même règle, sans rien de plus : pivot si la
   zone le permet, refus dit à voix haute sinon.

**Ce qui reste vrai après le lot, à savoir.**
- Si un obstacle *vient à lui* et reste (quelqu'un pose un carton à 40 cm), il gèle. C'est
  voulu (02/11). Il repart seul si l'obstacle s'en va ; sinon c'est toi.
- Sur le vrai robot, rien de tout cela ne joue encore : le jeu n'y tourne pas, et les
  pivots autonomes y sont fermés (question 3).

## 4. Ce que la bouche doit dire (lien avec T91)

Aujourd'hui l'état du corps dit, en zone ARRET : « Tu ne peux pas avancer : ta sécurité te
retient. Tu repars dès qu'elle te laisse. » La seconde phrase est fausse devant un meuble :
il ne partira jamais. Deux cas à distinguer, sur un seul fait nouveau (« en zone ARRET
depuis N secondes ») :

| Cas | Ce que la bouche reçoit | Exemple de réplique |
|---|---|---|
| ARRET depuis moins de 10 s | « Quelque chose est trop près devant toi. Tu attends que ça s'écarte. » | « Oh, pardon. Après vous. » |
| ARRET depuis 10 s ou plus | « Tu es coincé : quelque chose à moins de 60 cm devant toi ne bouge pas. Tu ne peux ni avancer, ni tourner, ni reculer. Demande à David de te dégager. Ne promets aucun mouvement. » | « Je suis collé à cette table. David, tu me sors de là ? » |

T90-a fournit le fait et les deux textes ; T91 (S4) garantit que tout refus atteint la
bouche. La réplique ne doit jamais annoncer un geste (T92).

## 5. Questions pour David

1. **Confirmes-tu qu'on ne touche pas à la sécurité : ni pivot ni recul en zone d'arrêt, et
   Didier s'arrête de lui-même à 80 cm au lieu de 60 quand c'est lui qui avance ?** (Il
   ira donc 20 cm moins près des choses.) Sans réponse : oui.
2. **Quand il est coincé parce que quelque chose est venu sur lui et y reste, acceptes-tu
   que la seule sortie soit toi (télécommande, ou tu écartes l'obstacle), et qu'il le dise
   au bout de 10 s ?** Ou veux-tu que le pivot lent entre 50 et 60 cm (option B, qui revient
   sur ta décision du 02/11) soit instruit à la relecture A0-8, après les cotes mesurées ?
   Sans réponse : la sortie, c'est toi ; B n'est pas instruit.
3. **Sur le vrai robot, les pivots autonomes sont fermés** (`angulaire_aveugle_autorise`
   faux), alors que ta réponse du 18/11 disait « vrai à la maison seulement, 0,3 rad/s ».
   **Les ouvre-t-on à la maison après le premier roulage au sol, ou restent-ils fermés ?**
   Tant qu'ils sont fermés, ni demi-tour ni « regarde derrière toi » sur le vrai Didier.
   Sans réponse : fermés.
4. **Les deux textes du §4 te vont-ils, et le délai de 10 s avant « je suis coincé » ?**

## 6. Le lot proposé, et comment on le vérifie

**T90-a — « il ne se gare plus dans sa zone d'arrêt »**. Modèle **Opus** (roues : jamais
Sonnet ni Haiku), **relecture adverse Fable** avant fusion (elle vérifie d'abord qu'aucun
fichier du corps sûr n'a bougé). Durée estimée : une demi-journée d'agent, plus une heure
de relecture, plus une fumée de nuit. À faire avant T95 ; T91 peut avancer en parallèle.

| Niveau | Quoi | Attendu, gravé en dur |
|---|---|---|
| Tests du régisseur | retenue d'avance | `d_min` 0,85 : la consigne passe ; 0,80 : zéro ; pivot pur à 0,70 : passe ; état absent : passe ; arc à 0,75 : zéro sur v **et** ω |
| Tests du sélecteur | refus d'emblée | ordre de pivot en zone ARRET : refusé, cause `corps_sur_zone`, aucun ordre publié |
| Tests de l'état du corps | les deux textes | ARRET à 9 s : texte « attends » ; à 10 s : texte « coincé » |
| Mutation | chaque règle retirée une à une | au moins un des tests ci-dessus rougit, sinon le test est à réécrire |
| Corps sûr (inchangé) | la décision reste gravée | `test_filtre::test_arret` (mutant 9) tient toujours ; liste des fichiers du package inchangée dans le diff |
| Fumée, phase `corps_sur` | **CS14, deux verdicts** (compte 25 → 27) | a. obstacle à 0,55 m devant, pivot pur demandé 3 s sur `cmd_vel_follow` : `cmd_vel` reste nul. b. obstacle à 0,75 m : le pivot passe, plafonné |
| Fumée, phase conversation | **l'impasse du 06/12 rejouée** | « approche-toi de la table », puis « fais demi-tour » : zone jamais ARRET, caisse à 0,65 m ou plus de la table, cap tourné de 180° ± 15°, aucune issue « stalled » |
| Protocole caméra hors sol (spec A0 §10.2, avec A0-7) | un geste ajouté, roues levées, filmé | carton à 0,55 m devant, demande de pivot : roues immobiles. Ne prouve que la règle du corps sûr ; la règle de jeu attend le jeu sur le vrai robot |

Documentation dans le même lot : README de `didier_corps_sur` (point 7, clos avec renvoi
ici), README de `didier_rehearsal`, `docs/tickets.md` (T90 fait, T95 débloqué),
`docs/chantiers.md`.

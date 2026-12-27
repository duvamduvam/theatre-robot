# Séance sim du 26/12 — David juge les bugs joués

Code : main `b2c09589`. Scénario `jeu-a1`, sans panne. De 14:33 à 14:43, casque USB.
Journaux : `~/tmp/didier/sim/seances/2026-12-26_1443/` (hors dépôt).

## Ce que David a dit

| Remarque | Constat | Suite |
|---|---|---|
| « Bras en grève : on va éviter le salut nazi » | bras droit tendu en l'air, tenu 3,5 s (`right_arm` à 0,05 de 45 % à 90 %) | T187 |
| « Il faut absolument inclure les roues dans les bugs, sinon ça ne rend pas grand-chose » | décision du 25/12 (pas de roues) à remplacer | T186 |
| « Tu n'as pas pris en compte d'arrêt pour les bugs ? Une coupure, les roues continuent ? » | `coupure` lancé à la main à 14:36:22, route en marche : Didier a continué de rouler | T186 |
| « Tout est à revoir, l'impact visuel doit être le plus important possible » | les huit bugs sont à refaire | T186, T187 |
| « Les bugs doivent être scénarisés : Didier décrit son problème, exagère » | aucun bug ne fait parler Didier de ce qui lui arrive | T187 |
| « C'est chiant que je ne puisse pas parler pendant que Didier parle » | pendant une réplique, seuls les mots d'arrêt passent | T188 |
| « Pour la simulation, le côté plat du bras est à la verticale, pas à l'horizontale » | pale modélisée le plat vers l'avant | T189, corrigé |
| « Sinon ça avance, je n'ai pas vu de défaut majeur » | conversation et déplacements : rien à signaler | — |

Bugs lancés à la main : `mise_a_jour`, `court_circuit`, `bras_en_greve`, `coupure` (deux fois),
`tic`, `tete_figee`. Aucun avis « garder » ni « à refaire » posé. « Bugs tout seuls » pas essayé.

## Suite

Étude refaite : [`etudes/etude-bugs-theatraux.md`](../etudes/etude-bugs-theatraux.md) §11.

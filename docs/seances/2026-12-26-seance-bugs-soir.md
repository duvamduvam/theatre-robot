# Séance sim du 26/12 au soir — les bugs refaits, et couper la parole

Code : `610b6692` (PR #250, sur #249 et #248). Scénario `jeu-a1`, sans panne. De 22:47 à 23:03, casque USB.
Journaux : `~/tmp/didier/sim/seances/2026-12-26_2303/` (hors dépôt).

## Ce que David a dit

| Remarque | Constat | Suite |
|---|---|---|
| « Pour les bugs, la bouche ne suit pas toujours, même quand l'animation de visage est normale » | une séquence en cours retient l'animation « parle » : 268 messages retenus, dont ceux de petits mouvements de cou | T198 |
| « Il voit un vélo inexistant » | vélo réel de la carte, à 15 m derrière la terrasse, jugé « en travers » d'un trajet de 36 m | T199 |

## Avis posés sur la page

| Bug | Avis | Note |
|---|---|---|
| `coupure`, `mise_a_jour`, `tete_figee`, `tic` | garder | |
| `court_circuit` | à refaire | il faut un filtre de la voix |
| `begaiement` | à refaire | beaucoup trop court |
| `faux_redemarrage` | à refaire | le compteur de la bouche (3/47 à 6/47) s'arrête en route : le raccourcir pour qu'il aille au bout |
| `bras_en_greve` | **supprimé** | demandé par David après la séance |

Roues des quatre bugs gardés : validées pour le robot par David (« oui c'est beaucoup mieux », dit dans
la conversation après la séance, sans le bouton ; tampon posé par le code du bouton).

## Constaté dans les journaux

- Couper la parole marche avec une vraie voix au casque. Il répond aussi quand la phrase s'adresse
  à quelqu'un d'autre (T202).
- `mise_a_jour` : roues encore en mouvement 1 s après la fin (T201).

# Revues d'architecture

Décision de David du 29/11 : une relecture adverse (Fable) de l'architecture **entière** toutes
les 5 PR fusionnées, et avant le lot L5 (ménage). Maintenabilité et cohérence d'abord : chaque
dette trouvée est classée et rangée dans un lot de `docs/chantiers.md`.

Après la migration (L5) : analyse adverse externe par un modèle d'OpenAI (« Sol », demande de
David du 29/11), en plus de la revue Fable.
**Faite le 31/12 avec GPT-6 Astra** : [91 constats](2026-12-31-revue-externe-astra.md), tickets T303 à T308.
**Même passe avec Gemini 4 Carbon** : [lot 1 seulement](2026-12-31-revue-externe-carbon.md), service en panne ensuite ; tickets T309 à T311.

Vue vérifiée en continu (CI) : `tests/architecture/architecture.toml` — cliquet de taille et
dépendances entre paquets.

| Revue | Date | PR fusionnées depuis la précédente |
|---|---|---|
| [n°1](2026-11-29-revue-1.md) | 29/11 | #80, #81, #76, #82, #83 — 19 dettes, toutes rangées dans un lot ; compteur remis à 0 |
| [n°2](2026-11-30-revue-2.md) | 30/11 | #84 à #93 (10 PR : la revue avait 5 PR de retard, L4b fusionné entre-temps) — 10 dettes nouvelles (D20 à D29 : 1 bloquante pour L4c, 6 importantes, 3 mineures), 6 lignes de `tickets.md` corrigées ; compteur remis à 0 |
| [n°3](2026-12-01-revue-3.md) | 01/12 | #94 à #100 (7 PR : L4c, vue d'architecture, fumée T11-T12, spec L4d-1, L4d-1a) — 9 dettes nouvelles (D30 à D38 : 1 bloquante pour L4d-1b, 6 importantes, 2 mineures), 15 lignes faites de `tickets.md` passées en « Fermés », 9 états corrigés, plan de L5 en sous-lots (§7) ; compteur remis à 0 |
| [n°4](2026-12-02-revue-4.md) | 02/12 | #102 à #106 (5 PR : L5-0, D30, L5-1, page scène, L4d-1b) — 6 dettes nouvelles (D39 à D44 : 1 bloquante pour le protocole caméra, 4 importantes, 1 mineure), D30, D31 et D35 fermées, 12 lignes faites de `tickets.md` passées en « Fermés » et 14 lignes ouvertes sorties du tableau « Fermés », recommandation pour L5-1b (§5) ; compteur remis à 0 |
| [n°5](2026-12-02-revue-5.md) | 02/12 | #108 à #112 (5 PR : L5-1b, D39 consigné, spec L4d-1c, c-0, c-1) — 5 dettes nouvelles (D45 à D49 : 3 importantes, 2 mineures), D39 et D40 fermées, T30, T31, T33 et T44 passés en « Fermés », T45 élargi avec sa correction (§2), ce que c-2 et sa relecture adverse doivent regarder (§5) ; compteur remis à 0 |

Dettes connues avant la 1re revue (toutes confirmées sur pièce par elle, voir n°1) :
- `didier_vision/ai/conversation.py` (2 498 lignes), `nodes/chat_node.py` (1 588),
  `didier_jeu/selecteur.py` (1 502), `didier_rehearsal/director.py` (1 309),
  `didier_web/web_bridge_node.py` (1 240), `didier_rehearsal/director_node.py` (1 129) ;
- contrats `chat_move` / POI dans `didier_rehearsal.contracts` au lieu de `theatre_contrats`
  (d'où `didier_jeu` -> `didier_rehearsal`) ; journal de diagnostic importé de `didier_core`
  par le jeu et le régisseur ; `didier_rehearsal` -> `didier_corps_sur`.
- protocole texte `GESTE` (lot S2b) et ses rattrapages de l'écart du LLM : `filtre_lignes_geste`,
  barrière par phrase, relance de l'appel 2, repli « Je regarde… », geste tardif (#78) — à
  remplacer par l'appel d'outil du LLM (proposé pour S4), qui les supprime.

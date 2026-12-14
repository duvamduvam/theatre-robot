# Spec S4-g : Didier se rattrape quand il a dit faux (T103, T113)

Décision de David du 14/12 : on n'ajoute **aucune annonce**. Le LLM rapide de la bouche dit
parfois des choses fausses (« j'avance vers le hangar » sans bouger, « je vois des pigeons »
absents). Quand son corps ou ce qui l'entoure le contredit, Didier **se rattrape juste après, en
personnage** (mauvaise foi, excuse bidon). S'il n'y a pas eu d'erreur, il n'y a pas de rattrapage.

## 1. Ce qui existe et ce qui manque

- La bouche (Haiku, réflexion coupée) parle ; après un geste, Sonnet raconte la réponse du corps.
  Les faits lui sont donnés à chaque réplique : `corps/etat` (« Ton corps… ») et le tableau des
  objets (« Ce que tu vois de tes yeux… »).
- Rien ne compare ce qui a été **dit** à ces faits. Une réplique fausse reste dans l'historique
  et dans la transcription du metteur en scène, qui en fait un fait de sa situation (T113, 3/3 au
  banc du 11/12 ; une règle de prompt n'y a rien changé).
- Règle du dépôt gardée : le code ne réécrit, ne filtre ni ne remplace jamais une réplique. Le
  rattrapage est une **information de plus donnée au LLM**, qui parle lui-même.

## 2. Principe

```mermaid
sequenceDiagram
  participant B as bouche (chat_node)
  participant V as vérificateur (reflection_node)
  participant M as metteur en scène
  B->>V: chat_transcript (réplique de Didier)
  Note over V: appel court : la réplique + corps/etat + tableau
  V-->>B: chat_dementi {dit, fait} (seulement si faux)
  V-->>M: la ligne est marquée « (FAUX : fait) »
  Note over B: tour de rattrapage : `dire` seul, une phrase
```

1. **Vérificateur.** Un appel LLM court et dédié, dans `reflection_node`, pour chaque réplique de
   Didier. Entrées : la réplique, la phrase `corps/etat` du moment, le tableau des objets. Sortie
   JSON fermée : `{"faux": bool, "dit": "<citation courte>", "fait": "<ce qui est vrai>"}`.
   Deux familles seulement :
   - **corps** : il dit avancer, tourner, être arrivé, s'être arrêté, alors que `corps/etat` dit
     le contraire (refusé, pas bougé, encore en route) ;
   - **vue** : il dit voir une chose qui n'est pas « vue de ses yeux » dans le tableau.
   Jamais faux : opinion, blague, souvenir, métaphore, imaginaire assumé, intention (« je
   voudrais… »), question. **Dans le doute, pas faux** : un rattrapage à tort est pire qu'une
   erreur non rattrapée.
2. **Démenti.** Si `faux`, publication sur un nouveau topic `chat_dementi` (contrat dans
   `theatre_contrats`). Rien n'est publié sinon.
3. **Rattrapage.** La bouche sert un tour de plus, comme un tour spontané (`dire` seul, aucun
   geste), avec un texte utilisateur gravé :
   « (Tu viens de dire : « {dit} ». C'est faux : {fait}. Rattrape-toi en une phrase, à ta façon :
   mauvaise foi, excuse bidon, ou aveu grognon. Ne redis pas l'erreur.) »
4. **Metteur en scène (T113).** Dans la transcription qu'il reçoit, la ligne démentie porte
   « (FAUX : {fait}) ». C'est un marquage par le code de ce qu'on lui donne, pas une règle de
   prompt.

## 3. Gardes (gravées par des tests)

| Garde | Valeur | Pourquoi |
|---|---|---|
| Une réplique de rattrapage n'est jamais vérifiée | — | pas de boucle |
| Écart minimal entre deux rattrapages | 20 s | l'effet comique s'use |
| Péremption du démenti | 6 s après la réplique | un rattrapage tardif n'a plus de sens |
| David a parlé depuis la réplique | rattrapage abandonné | sa parole passe avant |
| Silence avant de servir | 0,5 s (comme une continuation) | il enchaîne |
| Vérificateur en panne ou JSON illisible | rien | jamais de rattrapage par défaut |

Abandonné ou périmé, le démenti reste rangé pour le metteur en scène (point 4) ; la bouche, elle,
ne dit rien.

## 4. Lots

- **g-0, banc (avant tout code de prod).** Outil hors prod `tools/banc_s4_g.py` :
  - *Vérificateur* : répliques déjà jugées des bancs (`docs/seances/bancs/2026-12-08-s4-a-coherence.json`,
    `2026-12-09-s4-a-relecture.json`, `2026-12-09-corrections-je-sais.json`,
    `2026-12-11-s4-e-coherence.json`) et cas de la séance du 14/12 (hangar, « tout contre »).
    Au moins 12 fausses et 30 vraies, étiquetées à la main dans le fichier de cas.
    **Critères : au plus 1 faux positif sur 30 vraies ; au moins 9 fausses détectées sur 12 ;
    médiane sous 1,5 s.** Haiku réflexion coupée d'abord ; Sonnet si Haiku échoue.
  - *Rattrapage* : 10 répliques de la bouche de prod sur le texte gravé. Critères : une phrase,
    l'erreur n'est pas redite, aucun geste annoncé. Lues une à une, brut versé au dépôt.
  - Critères non tenus : on s'arrête et on revoit le principe, on ne code pas g-1.
- **g-1.** Contrat `chat_dementi`, vérificateur dans `reflection_node` (module pur + appel),
  marquage de la transcription du metteur en scène (T113).
- **g-2.** Tour de rattrapage dans la bouche (`conversation.py`), gardes du §3.
- **g-3.** Épreuve de fumée conversation (une scène : réplique fausse forcée, rattrapage
  attendu ; une réplique vraie, aucun rattrapage), doc, tickets.

Roues : aucun chemin nouveau, le tour de rattrapage n'offre que `dire`. Coût : un appel court
par réplique de Didier.

## 5. Hors lot

- Effacer ou corriger la réplique fausse dans l'historique de la bouche.
- Le personnage qui représente David en sim (T101), lot suivant.

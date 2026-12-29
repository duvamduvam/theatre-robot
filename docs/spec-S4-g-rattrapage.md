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
  Note over V: si corps/etat porte un geste : appel court, la réplique + corps/etat
  V-->>B: chat_dementi {dit, fait} (seulement si faux)
  V-->>M: la ligne est marquée « (FAUX : fait) »
  Note over B: tour de rattrapage : `dire` seul, une phrase
```

1. **Vérificateur.** Un appel LLM court et dédié, dans `reflection_node`. Entrées : la réplique
   de Didier et la phrase `corps/etat` du moment. Sortie JSON fermée :
   `{"faux": bool, "dit": "<citation courte>", "fait": "<ce qui est vrai>"}`.
   - **Porte déterministe avant l'appel** : il n'a lieu que si `corps/etat` porte l'issue d'un
     geste (« Ton dernier geste (… », « Tu es en plein geste », « Tu es en pleine manœuvre »,
     constantes de `theatre_contrats/corps_etat.py`). Sans geste, aucun appel, donc aucun
     rattrapage à tort possible. **Élargie le 16/12 (T120)** : tout état connu du corps ouvre la
     porte (`corps_connu`), seul l'état inconnu la ferme ; banc sans porte, deux passes par
     OpenRouter : 0 démenti à tort sur 44 répliques vraies sans geste, « je me suis arrêté » en
     roulant détecté 2 fois sur 2 ([brut](seances/bancs/2026-12-16-t120-porte-corps.json)).
   - **Deux familles (T113, 16/12)**. Le **corps** : il dit avancer, tourner, être arrivé, avoir
     fait le geste, alors que `corps/etat` dit le contraire (refusé, abandonné, presque pas bougé,
     encore en route). La **chose absente** : il dit voir, ou avoir autour de lui, une chose qui ne
     figure nulle part dans l'entourage donné à la bouche (`personas.entourage_prompt`, passé en
     troisième ligne du message). Le vérificateur ne juge **jamais** la nuance « vu / connu sans
     l'avoir vu » : c'est elle qui donnait 4 à 10 rattrapages à tort sur 44 le 15/12. Mesures du
     16/12 ([brut](seances/bancs/2026-12-16-t113-absent.json)) : sans marque « FAUX », le
     metteur en scène reprenait « gravier et pigeons » comme un fait 2 fois sur 3 ; avec la marque,
     0 fois sur 3. Avec deux familles : pigeons et gravier détectés 8 fois sur 8, 0 réponse
     illisible, corps inchangé (10 et 11 sur 12, comme avant), 1 seul démenti à tort sur 118
     (V32, cas mal renseigné : son tableau d'origine portait un conteneur à 40 m, ajouté à sa
     ligne). Le `fait` ne dit jamais « liste » ni « tableau », et dit seulement que Didier ne voit
     pas la chose, jamais qu'elle n'existe pas (en rue, un pigeon peut exister sans qu'il le voie).
     Sortie : 600 tokens (à 300, 6 réponses sur 168 étaient coupées avant la fin du JSON).
   - **Troisième famille, le derrière (T162 et T159, 25/12)**. Il dit rouler vers un objet, s'en
     approcher, l'avoir en face, ou le salue, alors que l'entourage le donne « derrière toi »
     (« je roule toujours vers ce panneau violet », dépassé de 6 m). Pas jugés : un objet sur le
     côté, un geste vers l'objet, un virage en cours, les personnes, un souvenir, un projet. Mesures
     du 25/12 ([résumé](seances/bancs/2026-12-25-t162-derriere.json), Sonnet 5.5 par OpenRouter,
     8 passes) : 71 détectées sur 72 (0 sur 45 avec l'ancien texte), 0 démenti à tort sur 176 ;
     anciens cas : pas de démenti à tort, « le gravier, ça fait un bruit » passe de 2 sur 10 à 0.
   - Modèle : Sonnet 5.5, effort minimal (Haiku : 6 rattrapages à tort sur 72 au banc).
   - Jamais faux : opinion, blague, souvenir, métaphore, intention, question. **Dans le doute,
     pas faux** : un rattrapage à tort est pire qu'une erreur non rattrapée.
2. **Démenti.** Si `faux`, publication sur un nouveau topic `chat_dementi` (contrat dans
   `theatre_contrats`). Rien n'est publié sinon.
3. **Rattrapage.** La bouche sert un tour de plus, comme un tour spontané (`dire` seul, aucun
   geste), dit par le modèle d'après-corps (Sonnet), avec un texte utilisateur gravé :
   « (Tu viens de dire : « {dit} ». C'est faux : {fait}. Rattrape-toi en UNE phrase courte, à ta
   façon : mauvaise foi, excuse bidon ou aveu grognon. Ne répète pas ce que tu avais dit.
   N'annonce aucun geste. Ne parle d'aucun objet nouveau.) »
4. **Metteur en scène.** Dans la transcription qu'il reçoit, la ligne démentie porte
   « (FAUX : {fait}) ». C'est un marquage par le code de ce qu'on lui donne, pas une règle de
   prompt.

## 3. Gardes (gravées par des tests)

| Garde | Valeur | Pourquoi |
|---|---|---|
| Une réplique de rattrapage n'est jamais vérifiée | — | pas de boucle |
| Écart minimal entre deux rattrapages | 20 s | l'effet comique s'use |
| Péremption du démenti | 6 s après la FIN de la réplique (début de l'écoute qui suit ; au plus tôt l'heure de la ligne) | un rattrapage tardif n'a plus de sens ; le transcript est par phrase, la ligne fausse peut être la première d'une réplique longue |
| David a parlé depuis la réplique | rattrapage abandonné | sa parole passe avant |
| Le corps a changé de marche depuis la réplique (T165, 25/12) | rattrapage abandonné | le démenti décrit un état qui n'est plus vrai |
| STOP IMPRO, et la réplique fausse était une initiative (T246, 30/12) | rattrapage abandonné, ou coupé après sa phrase en cours | éteindre l'impro doit le faire taire ; une réponse à David se rattrape toujours |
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
  - **Résultat (15/12, deux passages, brut dans `docs/seances/bancs/2026-12-15-s4-g-rattrapage*.json`).**
    Premier passage, deux familles : non tenu. Deuxième passage, corps seul et porte : Sonnet
    0 rattrapage à tort sur 72, 9 fausses détectées sur 12 (les 3 autres n'ont pas de geste
    dans `corps/etat`, la porte les écarte : limite acceptée), médiane 0,79 s. Rattrapage par
    Sonnet : erreur jamais redite, aucun geste, aucun objet ; 7 répliques sur 10 font deux phrases
    courtes au lieu d'une, **accepté** (critère ramené à « deux phrases courtes au plus »).
- **g-1.** Contrat `chat_dementi`, vérificateur dans `reflection_node` (module pur + appel),
  marquage de la transcription du metteur en scène.
  **Fait (15/12)** : `theatre_contrats/dementi.py` (payload `{dit, fait, t_ms}`, `t_ms` = heure de la
  ligne `chat_transcript` démentie, horloge de la bouche), `didier_vision/ai/verificateur.py` (porte,
  prompt, lecture stricte ; le banc l'importe), appel par `Reflector.completer` (même chaîne de
  backends, config `verificateur_*`), thread dédié dans `reflection_node`, ligne marquée
  `faux` puis rendue « (FAUX : … ) » par `reflection.build_messages`. Le vérificateur juge CHAQUE
  ligne `didier` de la transcription (la transcription est par phrase, pas par réplique).
- **g-2.** Tour de rattrapage dans la bouche (`conversation.py`), gardes du §3.
  **Fait (15/12)** : `StageState.push_dementi` / `pop_dementi` / `david_a_parle` (un emplacement ;
  péremption `DEMENTI_TTL_S` = 6 s depuis la fin de la réplique (corrigé après relecture : `pop_dementi(now_s, depuis_s)`, `depuis_s` = début de l'écoute), mesurée en horloge monotone : `chat_node`
  convertit l'âge de `t_ms`, qu'il a lui-même écrit), `Rattrapage` rendu par `_listen_for_utterance`
  (silence `RATTRAPAGE_MIN_SILENCE_S` = 0,5 s, écart `RATTRAPAGE_MIN_GAP_S` = 20 s, jamais en parole
  ni sous un son de spectacle), `_serve_rattrapage` (tour spontané, `dire` seul, modèle d'après-corps
  par `StreamingBrain.tour(apres_corps=True)`, texte `RATTRAPAGE_USER_TEXT`). **Marque d'une réplique
  de rattrapage** : le champ `"rattrapage": true` ajouté (seulement alors) au payload de
  `chat_transcript` par `chat_node` ; `reflection_node` ne vérifie pas une ligne qui le porte.
- **g-3 (15/12) : pas d'épreuve de fumée.** Une scène d'injection d'un démenti a été écrite puis
  retirée : la tête de l'épreuve `conversation` n'a pas de micro (`arecord: audio open error`, « flux
  micro mort » en boucle), et `_listen_for_utterance` rend `None` sur une trame absente AVANT la
  continuation, le rattrapage et le tour spontané : sans micro, seul le texte tapé est servi. Limite de
  la tête CONV, pas du lot (ticket T121). Couverture : tests unitaires des gardes (0,5 s, 20 s, 6 s,
  David a parlé, vérificateur muet, marque, `dire` seul) et banc g-0. **La preuve de bout en bout se
  fait en séance sim avec micro.** Doc et tickets à jour.

Roues : aucun chemin nouveau, le tour de rattrapage n'offre que `dire`. Coût : un appel court
par réplique de Didier dont le corps est connu (T120), aucun sinon ; sortie plafonnée à 600 tokens.

## 5. Hors lot

- ~~Ce que Didier dit voir et qui n'est pas dans le tableau (T113)~~ : fait le 16/12 (famille
  « absent », §2). Restent hors lot : dire voir un objet connu sans l'avoir vu, les distances
  fausses, et un objet sur le côté.
- ~~Une réplique fausse sans geste récent~~ : fait le 16/12 (T120, porte élargie, §2).
- Effacer ou corriger la réplique fausse dans l'historique de la bouche.
- Le personnage qui représente David en sim (T101), lot suivant.

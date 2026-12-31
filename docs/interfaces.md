# Robot Interfaces

## Message contract: `StringTime` + JSON payload

Almost every application topic uses `theatre_interfaces/msg/StringTime`:

```
string msg    # JSON-ENCODED payload (see below)
int64  time   # duration in ms — for wheels/servos during an animation it
              # carries the REMAINING time, used to arm their deadman
bool   anim   # true when the message is emitted by a running animation
```

**`msg` is JSON encoded as a string.** A bare name is NOT valid JSON: publish
`{msg: '"joie"'}` (with embedded quotes), an object as `{msg: '{"brightness": 0.15}'}`,
a stop as `{msg: '"stop"'}` (animation stop: `{msg: 'false'}`, JSON boolean).
Invalid payloads are rejected with an explicit ERROR log naming the topic
(`robot/nodes/payload.py`) — before 2026-07-11 they were silently dropped.

## ROS 2 application topics (all `StringTime`, no prefix)

| Topic | Node | Payload examples | Description |
|-------|------|------------------|-------------|
| `animation` | `animations_node` | `"parle"`, `false` (stop), `{"geste_libre": {…}}` | Plays/stops a JSON sequence; fans out per-track messages to the topics below. `geste_libre` (lot L2a, 2026-12-29, contract `theatre_contrats.geste_libre`): a composed gesture, sent WHOLE, with no file — `name` and `types` = `geste-libre` (reserved: no sequence file may bear it), `duration` an integer ≤ 10 000 ms, at most 101 keyframes per track, `desc`, and the tracks of a sequence; closed list of keys. Same topic as the stop on purpose: two topics would have no guaranteed order. `animations_node` refuses it under emergency stop, **outside simulation (domain 43)**, or if `verifier` finds one fault (bounds of `bugs_joues`: neck 30°, no arm raised alone > 500 ms and 500 ms of rest before the next hold, pure pivots ≤ 0.29, one turn, sounds ≤ 4 s and over before the gesture ends); refused = WARNING in the log, the running sequence goes on. `time` is ignored. Its wheel track follows the play gate below (never in the register). `animation_state` says `geste-libre`. Composed by the game selector (lot L2b, 2026-12-30, from `jeu/proposition`) ; **any web client can send one too**: `animation` is in the bridge's whitelist (`didier_web.web_protocol`), hence the re-check on arrival, and the selector (degraded mode included) watches `geste-libre` like a bug launched by hand. |
| `face` | `lights_node` | `"joie"`, `"calib"`, `"stop"` | Facial expression (mouth 24x16 + two 8x8 eyes). Since 27/11 the body LEDs **follow the face**: an expression's optional `corps` field names a (looping) `robot_lights` entry, played when the face changes — unless an explicit `robot_lights` command holds the body, until it falls back to rest (`theatre_contrats.lumiere_visage`, same rule in `lights_node` and the scene page preview). |
| `robot_lights` | `lights_node` | `"trip"`, `{"brightness": 0.15}` | Body LED sequences; brightness is global (face AND body: one strip) and non-persistent (default 0.05). The new remote sends `{"brightness": 0.06…0.3}` from its Settings (L4c, T8). |
| `audio` | `audio_node` | `"didier20/superbe-jack.mp3"`, `"stop"` | Audio cues (`mpg123`, one process per sound). One `"stop"` fades then kills the sound within half a second and restores the volume (lot B2a, 2026-12-25). `animations_node` sends it only when it cuts (`false`) or replaces a PLAYING sequence that has an audio track, NOT at its normal end: a sound longer than its sequence, or launched by hand, survives the `false` that ends every spoken sentence. A real STOP must therefore send `audio "stop"` itself, as the STOP buttons of the pages and of the remote do (the voice "stop" does not). |
| `relay` | `relays_node` | relay keys | Accessory relays. |
| `system` | `system_node` | system commands | Shutdown/restart/status. |
| `neck`, `left_eye`, `right_eye`, `left_arm`, `right_arm` | one `servo_node` each | `50`, `"up"`, `{"mode": "random", ...}`, `"stop"` | Servo targets (0-99), reached through a linear ramp; random mode self-paces. |
| `wheels` | `wheels_bridge` (didier_drive) | `[0.5, 0.5]` pairs in [-1, 1] | Legacy wheels input, converted to Twist (see drive chain) — ANIMATION messages only (`anim` true) since L4d-1a, plus `"stop"` (any `anim`): an immediate zero on `cmd_vel_anim` — the end of a sequence from `animations_node` (David, 30/11); any other `wheels` is ignored and logged (the old remote no longer drives). |
| `gaze` | `gaze_follower_node` | `"on"` / `"off"` | Enables the neck person-following (OFF by default, launched manually). |
| `look` | `gaze_follower_node` | `{"angle_deg": 30, "hold_ms": 4000}`, compat `{"dir": "gauche"\|"droite"\|"devant"}` | « Regarder » gesture (lot M2, [`spec-aller-voir.md`](spec-aller-voir.md) §7.1), published by `chat_node`. `angle_deg` + = LEFT ; scaled on the neck's tracking course (gain × 180/99 °, ±36.4° at gain 20), beyond it SATURATED and logged ; `dir` = full course / centre. `hold_ms` bounded 1000-8000 (default 4000), counted from arrival ; persons ignored while held, then slow return to centre, interrupted by the first detection when `gaze` is on. Works with `gaze` on or off ; an explicit `gaze` off cuts it. At most 3 consecutive re-arms without returning to tracking, beyond that the hold is cut and `look` ignored 4 s. Malformed payloads are refused and logged, never fatal. Ignored while an animation has the hand (`animation_state`), cut when a sequence starts. Neck + eyes (robot), `/neck/position` (sim). Volatile. Never wheels. |
| `chat_text` | `chat_node` (vision Pi) | `"bonjour Didier"` | Text « heard » WITHOUT mic nor STT (régie keyboard, web `/scene`) : served at the next turn, interrupts a listening in progress. Prod-generic (2026-10-14). **SIM-ONLY** (`CHAT_SUIVI`, T230) : « suis-moi » and « ne me suis plus », typed or spoken, are recognized before the LLM and published on `route` / `follow` (see `follow`) ; such an order is dated by the ARRIVAL of the message. |
| `chat_instruction` | `chat_node` (vision Pi) | `"tu es amoureux du lampadaire"`, `""` (lifted) | Current stage direction, injected as a second system message every turn ; local expiry 120 s. Published by the sim régisseur (`instruction` faults ; scenario lubies removed in L5-3b) or by the régie. **Masked** in the web `state` (David must not see the draw). |
| `rehearsal/chat_fault` | `chat_node` (vision Pi) | `{"op": "delay", "params": {"delay_ms": 6000}, "until_ms": 40000}`, `{"op": "pass"}` | Conversation fault from the sim régisseur (`delay`/`garble`/`deaf`/`mute`/`phantom`) ; `until_ms` = duration, capped locally at 60 s. No publisher on the real robot. |
| `chat_transcript` | `chat_node` (vision Pi) | `{"role": "david", "text": "...", "t_ms": 1760...}` | **Flow** (volatile, depth 10) : what Didier understood (`david`, after garble) and each sentence he says (`didier`). Never directions nor faults. Relayed by the web bridge as `feed`. Lot S4-g g-2 (2026-12-15) : the sentences of a catch-up turn (see `chat_dementi`) carry an extra `"rattrapage": true` : `reflection_node` never checks them, so there is no loop. Same mark on the lines of a played bug and of the reply to « suis-moi » (T230 : the body state still says « route cut »). |
| `rehearsal/chat_move` | `jeu_node` (didier_jeu, **SIM-ONLY**), which relays to `director` on `jeu/chat_move` — always since L5-3 (2026-12-05), no selector-less mode ; `director` also reads it directly but keeps ONLY a `david` `stop` (T190, 2026-12-27 : stops the route even with `jeu_node` dead ; same for `{"cmd": "stop"}` on `jeu/console`, the red STOP of the pages and the remote, T279, 2026-12-30 ; ignored if it arrived more than 1 s before an already handled `david` `go`, unless that `go` was said before it or less than 1 s after, T207) | `{"cmd": "go"\|"stop"\|"pause", "origine": "david"\|"didier"}`, `{"cmd": "aller_voir", "objet": "anneaux", "origine": "david"}` (lot S4-f : on `jeu/chat_move` the selector may add `"deja_la": "pivot"\|"devant"`, see `chat_move_reply` ; T207 : on `jeu/chat_move` every `david` `go` or gesture carries `"dit_a"`, epoch seconds, the earlier of its publication and its arrival at the selector — the `director` ignores one older than the arrival of the last direct `david` `stop`, until that same `stop` comes back relayed (it then carries its raw publication time as `"dit_a"`) (`go` : `stop_plus_recent` ; gesture : answered `arret_de_david`, without the key) ; no key : accepted as before), `{"cmd": "tourner", "angle_deg": 90, …}` (compat `"sens"`), `{"cmd": "avancer", "metres": 2, …}` ; old forms `"go"`/`"stop"`/`"pause"` and objects without `origine` still accepted, read as `david` | **Origin (lot S1, 2026-11-25, [`spec-S1-ordres-propositions.md`](spec-S1-ordres-propositions.md), `contracts.lire_chat_move`)** : `david` = an order (stop word heard by the STT, gestures and go/pause of a human turn or task continuation), `didier` = a proposal (the LLM's own `s_arreter` tool in a human turn, lot S4-a 2026-12-08 ; the selector's resumes and whims). Only a `david` stop locks the selector ; a `didier` stop stops without lock and the selector resumes after a drawn silence (10-40 s) ; a spontaneous turn emits nothing. The régisseur never ignores a `stop` (any origin, session or not) and remembers who set the voice hold : a `didier` go only lifts a `didier` hold, a `david` go lifts any ; outside a session it refuses only `didier` gestures (`hors_seance`) ; end of session keeps the hold (rules R1-R6, 2026-11-25/26). Movement intents (lots M1/M2, [`spec-aller-voir.md`](spec-aller-voir.md)) : `"pause"` (lot « texte raccord », 2026-11-18, `contracts.CHAT_MOVE_PAUSE`) = « look at that » : the mouth's `regarder` tool since S4-a (before : `"marche": "pause"` on the LLM's `GESTE` line, S2b), optional `"objet": "<name>"` (2026-11-28, `contracts.CHAT_MOVE_PAUSE_OBJET`) → `{"cmd": "pause", "origine": "david", "objet": "banc"}` ; the game selector publishes the `look` itself, toward the object's azimuth resolved in `scene/objets` (`objets.resoudre`, near or far), ahead (0) when there is no object, an unknown one or no azimuth ; the mouth adds no default `look` when an object is named ; the game selector relays `stop` at once WITHOUT a lock and `go` after the single drawn-silence resume if Didier was walking (cancelled by a stop or route OFF from David) ; the degraded relay (and the régisseur, should one reach it) treat it as `stop` (safe side, no automatic resume) ; never in a spontaneous turn ; `tourner` = pivot in place, + = LEFT, 0 < \|a\| ≤ 180 ; `avancer` = straight line holding the current heading, 0.1 ≤ m ≤ 5, negative refused (no reversing), kept within the route corridor like `aller_voir` (T132, 2026-12-17 : cut at its last point in the corridor, `bord_du_chemin` in the answer ; under 0.1 m allowed : refused `invalid` / `bord_du_chemin`) ; arrived when the projection on the heading reaches m. Arbitrated like `aller_voir` (refused when the route is OFF by David or without a fresh pose ; lifts the voice hold ; `stop`/abort → `cancel`), journalised `tourner` / `avancer`, executed by `route_driver` via `route_goto`. Walk order requested by Didier (lot I1, 2026-10-22 ; since S4-a the mouth's `repartir` / `s_arreter` tools, before the `"marche"` key of the LLM's final JSON), published by `chat_node` (vision) ONLY when `CHAT_MOUVEMENT` is set (rehearsal bench). The régisseur alone decides and acts through `route` / `route_speed` (never above the speed in effect, never against a `route off`) ; journalised `voice_move`. No consumer on the real robot : no effect. Volatile. `chat_node` forces it OFF unless `ROS_DOMAIN_ID=43`. |
| `chat_situation` | `chat_node` (vision) | `{"text": "[Perception] …", "t_ms": …}` | Situation board written by `reflection_node` (the inner stage director, 2026-10-23) : perception, play direction, mission, understanding. Republished every second ; **5 s expiry** on the speech side ; sent as a system message each turn, never stored. Only when `CHAT_REFLEXION` is set. |
| `chat_prompt` | `chat_node` (vision) | `{"direction": "…", "raison": "…", "due": true?}` | Spontaneous-turn request from `reflection_node` : single slot, 8 s TTL, served only after 3 s of silent listening, never while someone speaks, during show audio or with chat off. Since the « texte raccord » lot (2026-11-18) a direction that asks for a gesture nobody can trigger (look for, go somewhere, read, take, open… — `raccord.geste_impossible`) is dropped by `parse_reflection` and nothing is published. Lot B5d (2026-12-26, contract `theatre_contrats.tour_spontane`) : the game selector writes here too, with `"bug": "<id>"`, the acting instruction of a played bug ; own slot, ahead of a waiting direction, served without the 3 s and without the show-audio hold, only while `animation_state` is that bug ; dropped when the bug leaves the stage before the first sound, or when David speaks. STOP IMPRO (2026-12-28) : `"due": true` marks the answer promised to someone (deep reflection) ; own slot, served first, never dropped by `jeu/impro` off ; its 8 s only run while listening is free (not while Didier talks, nor during a show sequence), when someone speaks first it is given in that reply (T225 ; dropped on a « stop » or « suis-moi »), two waiting answers are said together (T247), and it falls when the chat is off. With `"bug"` (2026-12-29) it marks a bug launched BY HAND : all its sentences are said, impro off ; the bug Didier launched himself stops talking after the sentence already started. Without it, it is an initiative : dropped on arrival while the impro is off, and never starts being said once it goes off (a sentence already started ends). |
| `chat_dementi` | `reflection_node` (vision) | `{"dit": "…", "fait": "…", "t_ms": …}` | **Volatile** (depth 10). Lot S4-g g-1 (2026-12-15, [`spec-S4-g-rattrapage.md`](spec-S4-g-rattrapage.md), contract `theatre_contrats.dementi`) : « what Didier just said is false ». Published by `reflection_node` ONLY when a short LLM check (Sonnet 5.5, minimal effort, `verificateur_*` config) finds a `didier` line of `chat_transcript` contradicting `corps/etat` (gesture refused, abandoned, barely moved, still running…) ; the check runs only when `corps/etat` carries a gesture, never on a catch-up line, and an unreadable answer publishes nothing. `t_ms` = the time of the contradicted `chat_transcript` line (the mouth's own clock) : it ties the denial to its line and dates it. The same line is marked « (FAUX : …) » in the transcript given to the stage director. Consumed by `chat_node` (lot g-2) : it keeps ONE denial and, in a silent listening, serves a catch-up turn (`dire` only, no gesture, after-body model, spec §2.3 fixed text) under guards : 0.5 s of silence, 20 s between two catch-ups, denial dropped 6 s after the line, abandoned as soon as David speaks ; a lost or unreadable denial = no catch-up. |
| `chat_reflect` | `reflection_node` (vision) | `{"demande": "…"}` | `"reflechir"` key of Didier's final JSON (complex instruction) → immediate deep reflection (Sonnet 5.5), answer always sent back as `chat_prompt`. |
| `mission_state` | scene page « Coulisses » (read-only, `TOPICS_LECTURE`, 18/11) | `{"criteres": {…}, "guides": […], "indication": …}` | Latched mission state (I0) : the five criteria, guides, last indication. Written only by `reflection_node`. Never commands the body. |
| `rehearsal/state` (**SIM-ONLY**) | `director` (didier_rehearsal) | `{"seance": "attente"\|"en_cours"\|"terminee", "arret_vocal": true\|false, "curseur_a_zero": true\|false, "arret_david": true\|false}` | **Latched** (`TRANSIENT_LOCAL`, depth 1, both sides) state of the rehearsal session for the scene page : published at start-up and at EVERY change (start, end by duration/stop/abort, voice hold set or released by voice/fader/abort/end, speed cursor put to or raised from 0), never repeated. `arret_vocal` = Didier held by a spoken « stop » (route_speed 0 retained). `curseur_a_zero` = David's own speed cursor is at 0 (his last gesture, launch speed included ; never a speed imposed by a fault) : a restarted `jeu_node` reads it back (T194). `arret_david` = that voice hold was set by David or by an unknown author, not by Didier (T207) : while the last state read says so, `jeu_node` starts no played bug and cuts the one on stage. Carries NO fault/lubie information (the page must not reveal the draw). Read-only for the web bridge (`TOPICS_LECTURE`). |
| `corps/etat` (**SIM-ONLY**, lot S2a, 2026-11-27) | scene page (read-only, `TOPICS_LECTURE`) ; S2b : `chat_node`, `reflection_node` | `{"v": 1, "t_ms": …, "marche": "arrete", "cause": "david_stop_console", "qui_relance": "david_console", "repart_dans_s": null, "geste": null, "ici": {"sur": "flaque", "proches": [{"nom": "banc", "cote": "devant", "distance_m": 6.2}]}, "phrase": "Tu es arrêté : David t'a arrêté. Seul David te relance ; te dire de continuer ne suffit pas. …"}` | **Latched** (`TRANSIENT_LOCAL`, depth 1, both sides) state of Didier's BODY, written ONLY by the game selector (`jeu_node`, [`spec-S2-le-corps-raconte.md`](spec-S2-le-corps-raconte.md) §2) ; republished at every change and at the latest every 2 s ; a reader that received nothing for 3 s holds it UNKNOWN (`theatre_contrats.corps_etat.lire`). `suit: true` while « Suis-moi » drives, absent otherwise (T232) ; `marche` ∈ en_route · arrete · geste · empeche ; ONE `cause` (11 values : `david_stop_voix|console`, `david_route_off`, `didier_lubie|pause|stop`, `geste_fini`, `corps_sur_verrou|zone`, `seance_non_lancee`, `aucune`), the safe body (`corps_sur/etat`) first ; a missing source (route state, safe body, session) → `empeche` / `aucune` / « Tu ne sais pas où en est ton corps. », never a guess. `geste` = last gesture (`en_cours|arrive|abandonne|refuse`, reason, travelled), kept 60 s ; `ici` from `scene/objets` (`sur` = within footprint + 0.5 m, 2 neighbours within 10 m, side incl. `derriere`) ; optional `jeu` (lot I1b, 2026-12-25, no version change) = the PLAYED bug `{"genre": "bug", "quoi": "ecran_noir", "desc": "…", "etat": "en_cours"\|"fini"\|"coupe"}`, derived from `animation_state` (so a bug started by hand from the page is told too), absent 20 s after its end ; genre `geste` (lot L2b, 2026-12-30) = the composed gesture, and the ANSWER to `jeu/proposition` : adds `n` (that of the proposal, null when it came from elsewhere), `raison` (code, null otherwise) and `etat` `refuse`, never told in `phrase`, which never replaces a running play ; sent even when the body state is unknown ; `phrase` ≤ 300 chars, 1-3 sentences, texts engraved in `theatre_contrats/test/test_corps_etat.py`. Rule, encoder and tolerant decoder : `theatre_contrats/corps_etat.py`. Each change of `marche` or `cause` is a `corps_etat` line of the game journal. Degraded mode (`RelaisSeul`) publishes nothing. While `person_follower` follows (fresh `follow_state` `on`) : `marche` `en_route`, « Tu suis David… », before any hold by David (T232). |
| `jeu/impro` | game selector (`jeu_node`) | `"on"` \| `"off"` | **Volatile** (depth 10), written by the scene page (whitelist, real robot included) and by `stop_all` (`off`, after the wheels). The single switch of Didier's own initiatives (STOP IMPRO, lot L1, 2026-12-28, contract `theatre_contrats.impro`). `off` always accepted ; `on` refused without a presence beat (3 s), under `e_stop` or a locked safe body. Never touches the route ; on the wheels, one single thing (2026-12-29) : `off` during the pivot of Didier's own whim sends a `didier` `stop`, never against an order of David. |
| `jeu/impro_state` | scene page (`TOPICS_LECTURE`), `reflection_node`, `chat_node` | `{"impro": "on"\|"off", "cause": "demarrage"\|"cmd"\|"sans_superviseur"\|"e_stop"\|"corps_sur", "t_ms": …}` | **Latched** (both sides), written ONLY by the game selector ; `off` at start-up, never back `on` by itself. Republished every 2 s ; for `reflection_node` and `chat_node` an `on` older than 3 s reads `off` (same values as `corps/etat`). Unreadable or never received reads `off` : no spontaneous turn, no proposal, no background reflection. |
| `jeu/proposition` (**SIM-ONLY**) | game selector (`jeu_node`) | `{"quoi": "s_arreter", "cible": "flaque", "pourquoi": "…"}` \| `{"n": 7, "quoi": "jouer", "geste": {"desc": "…", "temps": [{"a": 0, "tete": 60}, …]}, "cible": null, "pourquoi": "…"}` | **Volatile** (depth 10), written by `reflection_node` (`jouer` since lot L3, 2026-12-30). Contract `theatre_contrats.impro` ; over 16 KB : unreadable, not even decoded. `jouer` (lot L2b, 2026-12-30, rules in `didier_jeu/geste.py`) : a gesture composed by the LLM (`theatre_contrats.geste_libre.composer`), played at once on `animation` or refused, no queue (lot L4b : a gesture that pivots while he drives is accepted, `corps/etat.jeu` says `annonce`, he halts, and it leaves once MEASURED still, or `refuse`) ; answer in `corps/etat.jeu`. Refusal codes, first that applies : `impro_coupee`, `inconnu`, `corps`, `ordre_david`, `calme` (10 s after a stop), `parole`, `en_route`, `occupe`, `mouvement` (a pivot without MEASURED stillness), `trop_tot` (8 s since the end of his previous gesture). Cut codes : the same, plus `ordre` (a stop or an order came in), `sans_suite` (never seen on stage within 2 s), `interrompu` (stopped or replaced elsewhere), `empeche` (ran to its end, but the MEASURED rotation is under half of what it asked). |
| `jeu/repertoire` (**SIM-ONLY**, lot L3, 2026-12-30) | `reflection_node` | `{"visage": {"joie": "yeux qui rient, …"}, "lumieres": {…}, "son": {…}}` | **Latched** both sides, written once at start by the game selector (`jeu_node`) from `data/json/palette-geste.json` : the only names the LLM may use in a composed gesture, each with what the audience sees or hears. Contract `theatre_contrats.impro` (names ≤ 64 chars, descriptions ≤ 80, 40 names per family). Unreadable or never received : no gesture is offered. |
| `rehearsal/chat_move_reply` (**SIM-ONLY**) | `chat_node` (`MoveTask.on_reply`), game selector | `{"demande": <request as received>, "effect": "accepted"\|"dropped"\|"deja_la"\|…, "reason": …, "source": "director"\|"jeu"}` (+ `name`, `distance_m`, `cote`, `verrou`, `pivot`, `bord_du_chemin`) | Answer to a movement request (`didier_rehearsal.contracts.CHAT_MOVE_REPLY_TOPIC`), volatile, matched by EQUALITY of `demande`. `director` : one verdict per arbitrated gesture. `jeu` : since lot S2a (2026-11-27) an answer to EVERY `david` request of the mouth — go, stop, pause and gestures — `accepted` (relayed ; for a gesture : sent to the director, BEFORE it, so before the director's verdict) or `dropped` + reason (`arrete` with `verrou` = console\|route\|voix, `sans_superviseur`, `pas_ici`, `hors_atteinte`, `corps_sur` = safe body locked : go and gestures neither relayed nor sent) ; a stop is never refused and its answer goes AFTER it ; `no_reply` when the director stays silent ; no answer to a `didier` request (except `pas_retenu`). `hors_seance` stays a director code. Lot S4-f (2026-12-14, T118) : `distance_m` is the distance to the object's EDGE (its footprint `emprise_rect` in `rehearsal/objects`), in cm. **`deja_la`** (source `jeu` only, the ONE place that decides, rule `theatre_contrats.objets.deja_la` : edge ≤ 2.0 m) replaces `accepted` for an `aller_voir` already within reach, with `distance_m` and `pivot` (true : not in front, \|azimuth\| > 30°) ; the request is STILL sent to the director, marked `"deja_la"`, which turns it into a 0 m arrival (route stopped, face pivot if `pivot`, `arrived`, resume as after any arrival). **`bord_du_chemin`** (director, on `accepted`) : the stop point was cut at the edge of the route corridor (`COULOIR_M` = 5.0 m from the polyline), value = remaining distance to the object (m) ; for `avancer` (T132) : the metres NOT done, and `name` is the shortened order (`avancer 0.3 m`). **`curseur`** (director, 2026-12-26) : `demande` = `{"cmd": "curseur", "origine": "david"}`, `accepted` — not an answer but a notice to the selector that David moved the speed slider (more than 0.05 since his last move, or down to 0) ; it cuts a played bug. `valeur` = its position (0 to 1) : while the last known one is 0, no played bug at all. |
| `rehearsal/journal` (**SIM-ONLY**) | `director` (didier_rehearsal) | `{"type": "fault_start", "payload": {…}, "t_ms": <epoch ms>}` | Live copy of EVERY event written to the director's JSONL journal (18/11, « Coulisses » panel of the scene page : David now sees the draw, the panel can be folded to train blind). **Volatile** (depth 10, never latched). A publish error is logged and never kills the director. Read-only for the web bridge (`TOPICS_FLUX`, in no whitelist). |
| `camera_enable` | web scene page (**SIM-ONLY**, `WHITELIST_REPETITION`) | `"on"`, `"off"` | Switches the perception webcam on/off (consumed on the vision side). Writable from the web only when `rehearsal_enabled`, never on the real robot. |
| `camera_state` | vision (perception webcam) | `"on"`, `"off"` | **Latched** (`TRANSIENT_LOCAL`) real state of the webcam, answer to `camera_enable`. Read-only for the web bridge (`TOPICS_LECTURE`) ; when `off` the scene page shows « webcam coupée » instead of a frozen image. |
| `camera_source` | web scene page (**SIM-ONLY**, `WHITELIST_REPETITION`) | `"webcam"`, `"gazebo"` | Selects, live, the image SOURCE of the perception (PC webcam or Gazebo camera ; consumed by `person_tracker` on the vision side). Writable from the web only when `rehearsal_enabled`, never on the real robot. |
| `camera_source_state` | vision (`person_tracker`) | `"webcam"`, `"gazebo"` | **Latched** (`TRANSIENT_LOCAL`) source actually in use, answer to `camera_source`. Read-only for the web bridge (`TOPICS_LECTURE`) ; the scene page highlights the button and shows the source in the « Ce que Didier voit » title. Also read by `person_follower` (**SIM-ONLY**) : anything but `gazebo` refuses or cuts the following. |
| `camera_sources` | vision (`person_tracker`) | JSON list, e.g. `["webcam"]` or `["webcam","gazebo"]` | **Latched** (`TRANSIENT_LOCAL`) sources AVAILABLE. Read-only for the web bridge (`TOPICS_LECTURE`) ; the scene page hides « Caméra Gazebo » until `"gazebo"` is listed. |
| `route_goto` (**SIM-ONLY**) | `route_driver` | `{"name": "anneaux", "x": 78.42, "y": 4.19, "standoff": 1.5}`, `{"turn_rad": 1.5708}`, `{"forward_m": 2.0, "heading_rad": 0.0524}`, `{"halt": true}`, `"cancel"` | Manoeuvre order from the `director` (`{"halt": true}`, B5b 26/12 : leave the route before a played bug — one zero, then `arrived` at the next tick, no pose needed, then silence ; requested by the selector only, `{"cmd": "halte", "origine": "didier"}` on `jeu/chat_move`, refused `halte_refusee` unless the route is `on` with no hold ; exclusive forms, refused if invalid, never saturated). `route_driver` is the only Twist producer (`cmd_vel_follow`, prio 20) ; bounds in `didier_rehearsal/goto.py` (\|ω\| ≤ 0.6 × fader factor, floor 0.15 ; pivot timeout 15 s and stall detection ; straight line 10 s + 4 s/m and ≤ 1.5 × m travelled, stall 2 s, held on `heading_rad` when given — the heading the `director` checked the corridor on, ALIGN first if the pose is off by more than 0.1 rad (T132, 17/12) — else on the first fresh pose ; a repeated gesture is a new order, fader 0 = nothing, stale pose = zero, `cancel`/route off = immediate zero). State `goto` → `arrived` on `route_state`. Volatile. Lot S4-f : for an object with a footprint, `x`, `y` = the nearest point of its EDGE and `standoff` counts from it (1.5 m in sim) ; the stop point stays within `COULOIR_M` = 5.0 m of the route polyline (cut there otherwise : `bord_du_chemin`) ; a `deja_la` request becomes an order at the current distance (no driving, FACE only). |
| `route_state_cause` (published by `route_driver`, **SIM-ONLY**) | `director`, `jeu_node` | `"boot"`, `"cmd"`, `"muet"` | **Latched** (`TRANSIENT_LOCAL`, depth 1, both sides) cause of the route state : `"boot"` at node start ; `"muet"` when `route_driver` cuts what rolls after 1 s without `rehearsal/heartbeat` (T274, 2026-12-30 : `director` dead or stuck, no `stop` could reach it) : both readers take it as a `stop` of David, only his `go` resumes ; `"cmd"` at EVERY switch-off by command (`off`/`false`/`0`/`"0"`). The régisseur relaunches by voice only on state `off` + cause `boot` or `muet` ; unknown cause = refused. |
| `route_speed_state` (published by `route_driver`, **SIM-ONLY**) | `director` | `{"vitesse": 0.0, "derniere": 0.3, "arret": true}` | **Latched** (`TRANSIENT_LOCAL`, depth 1, both sides ; T280, 2026-12-30) : speed factor in effect, position of David's slider, and whether a stop is held (`route_arret`) ; at start and at each change. `derniere` follows the slider even under a stop, 0 included ; the zeros of `director` (`route_speed` with `anim` true) are not a slider position (2026-12-31). Read ONCE by a `director` at its birth (it has forgotten David's slider) : `derniere` becomes the speed in effect ; `arret` true, or `vitesse` 0 with another `derniere` = a `stop` was holding him, taken back as David's, only his `go` or his slider resumes. |
| `route_arret` (published by `director`, **SIM-ONLY**) | `route_driver` | `true` \| `false` | **Latched** (`TRANSIENT_LOCAL`, depth 1, both sides ; 2026-12-31) : a `stop` is being held. While `true`, `route_driver` applies speed 0 whatever `route_speed` repeats ; unreadable = held. Published on change only, never at the birth of `director` (a stop held before it stays). |
| `follow` (**SIM-ONLY** writer) | `person_follower` (didier_core) | `"on"`, `"off"` | Wheel following of DAVID (`cmd_vel_follow`, prio 20), OFF at start ; volatile. Who to follow comes from his position (`scene/partenaire`) and Didier's (`ground_truth/odom`) : more than 20° off axis, or 10° as long as no box of him has been accepted since the last designation, rotation on the spot with zero forward speed, until under 10° ; then the camera alone drives, on the box whose azimuth is David's (± 0.3) and whose height fits his distance (2.17 / distance in m, 1 at most, within a factor 1.4 either way) ; a box with a non-finite field is ignored. Either position missing or older than 2 s = no motion, never a fallback on somebody else (§3 bis). Written by the « Suis-moi » button and by both STOP buttons of the web bridge (`WHITELIST_REPETITION`, never the real robot's whitelist), and by the bridge itself when the page's writer is lost or replaced. Also written by `chat_node` when `CHAT_SUIVI` is set AND the domain is 43 (sim compose only, never a Pi ; T230, §3 ter) : « suis-moi » said or typed publishes `route` `off` then `follow` `on`, exactly like the button (`route` is never written `on` from there) ; « ne me suis plus » publishes `follow` `off`, also when heard while Didier speaks (his line goes on). An order given before a STOP never leaves after it : `chat_node` listens to `rehearsal/chat_move`, `jeu/console`, `rehearsal/cmd`, `follow` and `route` (`on` only : David chose the route), compares their ARRIVAL time (`received_timestamp`, not the callback's) with the time the order arrived (typed) or started (spoken), same monotonic clock, and sends `follow` `off` behind its own `on` at the first of them seen after it. Also cancelled : an order older than 30 s, of unknown time, waiting when the chat is paused, or given or waiting while `corps_sur/etat` does not say `ARME` (never received = not armed ; a stop ZONE stays armed). It leaves under the lock of the listening guard, once the previous reply's guard has judged all it heard (5 s at most, else nothing leaves). `on` is REFUSED unless `corps_sur/etat` says `ARME` (never received = refused), and unless `camera_source_state` says `gazebo`, Didier's own camera (never received = refused too). It then WAITS, 5 s at most, until `route_state` says `off` or `arrived` : `route_driver` drives the same topic. Following and waiting are both cut, with one plain zero then silence if it was driving, by `off`, a console STOP (`jeu/console`, scene page and remote), any « stop » on `rehearsal/chat_move`, `stop`/`abort` on `rehearsal/cmd`, a safe body no longer armed, and a vision switched to another camera ; following alone by `route_state` `on`/`goto` by David not seen for 10 s (suspended while rotating, from zero again when the rotation ends) and by 30 s, real time, rotation included, without a single box of him accepted ; only a new `on` starts it again ([`spec-suiveur-sim.md`](spec-suiveur-sim.md) §3). Launched, disabled, by `complement_sim.launch.py` only ; the node itself refuses to start outside domain 43. Also cut, 2026-12-31 (spec-suiveur-sim.md §3 quater) : any `cmd_vel_remote`, a non-zero `cmd_vel_web`, the page heartbeat (`jeu/console` `presence`) lost for 3 s, the follower itself frozen for 2 s, a `designate` it did not send. |
| `follow_state` (published by `person_follower`, **SIM-ONLY**) | web bridge (`TOPICS_LECTURE`), `didier_jeu` (T232) | `on`, `off`, `attente` (an `on` waiting for the route to be off) (raw, like `route_state`) | **Latched** (`TRANSIENT_LOCAL`, depth 1, both sides) real state of the wheel following, at start, at every change and **every second** : older than 3 s (`theatre_contrats.suivi`), the follower is dead and readers stop believing it (T236) ; the « Suis-moi » button shows it, never the click. |
| `follow_info` (published by `person_follower`, **SIM-ONLY**) | web bridge (`TOPICS_LECTURE`) | raw text : `il se tourne vers toi`, `il te suit`, `il ne te voit pas`, `il attend : ta position ou la sienne manque`, `il est assez près`, `suivi coupé : <cause>`, `refusé : <cause>`, or empty | **Latched** (`TRANSIENT_LOCAL`, depth 1, both sides), at every change : what Didier is doing, or why the following was last cut or refused. Shown as is next to the « Suis-moi » button ; never parsed (the state is `follow_state`). |
| `designate` | `person_tracker` (vision) | `on`, `off`, `{"azimut": x}` | `on` locks the vision on the most centered person, `off` frees it. `{"azimut": x}` (`theatre_contrats.designation`; x in [-1, 1], +1 = right edge of the image) locks it on the person closest to x, within 0.3; nobody there: it waits and picks nobody else. Anything else: a warning, nothing changes. Written by the remote (glove keys) and, **SIM-ONLY**, by `person_follower` : David's expected azimuth once Didier faces him within 10° (at the start and each time a rotation ends), `off` then the azimuth again, once a second at most, when no box of David has been accepted for 1 s (somebody else held, or nobody), `off` when the following is cut. |
| `vision/personnes` (T282, 2026-12-31) | `objets_node` (didier_perception) | `{"source": "gazebo", "age_ms": 180, "boites": [[azimut, bas, hauteur, confiance], …]}` (`theatre_contrats.personnes`, 8 boxes at most, biggest first, fractions of the image) | Written by `person_tracker` : EVERYONE in the image, volatile, silence = nobody. `age_ms` is an age, never a date (two machines). `objets_node` turns each box into an object `passant` of `scene/objets`, so « va voir les gens » is an ordinary `aller_voir`. Used ONLY with the sim camera (`source: gazebo`) : the pose of the robot is known only there. Ignored if Didier has turned more than 3° since the image ; the 3 nearest only, forgotten 4 s after the last sighting, each keeps its name while seen ; David (`scene/partenaire`) is not a `passant`. |
| `scene/partenaire` (lot T101, 2026-12-15 ; **SIM-ONLY** publisher in this lot) | `objets_node` (didier_perception) | `{"x": -3.0, "y": -3.0, "repere": "monde", "t_ms": …}` | Position of David's stand-in (« partenaire »), world frame ; in sim the ground truth, published at 5 Hz by `partenaire_sim_node` (didier_sim, refuses outside domain 43) : what it has just posed through `set_pose`, nothing before the first success (a world without the model, `rue`). The table writer adds ONE object (`id` `partenaire`, name = parameter `partenaire_nom`, alias `moi`, desc « ton partenaire », source `carte`, footprint RADIUS 0.25 m) only when `partenaire_nom` is set — EMPTY by default, set only by the sim launch (`VISION_SIM_PARTENAIRE` = `CHAT_PARTENAIRE`, « David » by default) — and the position is younger than 2 s. « Viens par ici » = the mouth's `aller_voir` of that object, unchanged chain ; stop at 1.65 m from its centre (0.25 + safe-body guard 0.90 + 0.5). Contract `theatre_contrats/partenaire.py`, [`spec-T101-partenaire-sim.md`](spec-T101-partenaire-sim.md). |
| `sim/partenaire_cmd` (lot T101, **SIM-ONLY**) | `partenaire_sim_node` (didier_sim) | `{"dx": 1, "dy": 0}` | Direction HELD with the arrow keys of the scene page, each -1/0/1 ; resent at 10 Hz while a key is held. OPTIONAL fields : `repere`, `"monde"` (default) or `"didier"` (dx = ahead of him, dy = to his left ; his heading, `ground_truth/odom`, is read when the held direction CHANGES then frozen ; unknown heading = the stand-in does not move and the node says so), and `allure`, `"normale"` (default, 1.2 m/s) or `"lente"` (0.5 m/s), and `angle` (rad, default 0, ±π), which rotates the direction within that frame : the scene page puts the yaw of the displayed exterior view there, so « up » walks away from the camera. The scene page always sends all three. The stand-in faces where it walks, and stops 0.3 s after the last message (key released, page closed) or on `{0, 0}`. Volatile. Silent in the web bridge (`web_protocol.TOPICS_SILENCIEUX`) : published without a log line nor an `ack`. Only launched in worlds that have the model (`chantiers`, `stage`, `nantes` ; not `rue`). |
| `animation_state` | `animations_node` | `"parle"`, `""` (idle) | **State topic** (not an actuator track), latched (`TRANSIENT_LOCAL`, depth 1 — subscribers MUST use the same durability or they miss the latch): current sequence name or `""` at rest. Published on transition AND on every sequence (re)start (same name included) with `time = remaining_ms`, so subscribers can arm a deadman-style expiry (remaining + 2 s) in case `animations_node` dies mid-sequence. Actuator-arbitration upstream (lot B, [`etude-arbitrage-actionneurs.md`](etude-arbitrage-actionneurs.md)): `gaze_follower_node` (robot) and `chat_node` (vision Pi) subscribe and go silent on face/head while a sequence has the hand. |
| `catalogue` | `catalogue_node` (`didier_web`) | `{"faces": [...], "audios": [{"label", "value": path}], "animations": [...], "relays": [...], "robot_lights": [...], "visuals": [...]}` | **State topic**, latched (`TRANSIENT_LOCAL` on BOTH sides), lot L1c. What the robot can play, built from `json/` by `didier_web.web_catalog.build_catalog` (same function as `GET /api/catalog`, plus `visuals`). Re-published only when the serialized JSON changes (checked every `refresh_period_s`, 2 s) : dropping a file in `json/` is enough. Audio `value` is the PATH the robot expects on `audio`, not the label. The remote's `test_buttons_vs_catalogue` compares `BUTTONS_LAYOUT` to it.  |
| `deploy_sha` | `catalogue_node` (`didier_web`) | `"a1b2c3d…"`, `"a1b2c3d…-dirty"`, `"dev"` | **State topic**, latched, lot L1c. Git sha written by Ansible into `conf/DEPLOY_SHA` at rsync (read once at start), `"dev"` when the file is absent (sim). `-dirty` = the rsynced tree was not a clean commit. Read by the web bridge (`TOPICS_LECTURE`) for the version badge. |
| `data_edit` | `data_edit_node` (`didier_web`) | `{"id": "a1", "kind": "sequence", "mode": "replace", "name": "eternel-show/parle", "content": {…}, "base_sha256": "…"}` | **Edit request**, lot L1d. Volatile (`qos.volatile(10)` both sides), **never latched** (a replayed request would rewrite an old edit). ≤ 131 072 bytes. Written only when the node's `enabled` is true (`DATA_EDIT` flag, OFF by default everywhere) ; otherwise answered `edition_desactivee`. See « Data editing through the robot » below. |
| `data_edit_result` | `data_edit_node` (`didier_web`) | `{"id": "a1", "ok": true, "code": "ok", "detail": [], "kind": "sequence", "name": "…", "mode": "replace", "sha256": "…", "sauvegarde": "json/backup/…", "avertissements": ["a_rejouer_en_sim"]}` | **Verdict**, lot L1d, volatile, seen by ALL : `animations_node` (sequence), `lights_node` / `face_sim` (expression, image ; lights_node also light, brick) and `leds_sim_node` (light, brick) re-read the written file on `ok` (hot reload, the message carries no content). |
| `validation_sim` | `validation_sim_node` (`didier_web`, **SIM ONLY**, refuses outside domain 43) | `{"kind": "sequence", "name": "eternel-show/parle", "ok": true, "code": "tamponnee", "detail": []}` (+ `"id"` when answering a wheel validation request) | **Sim gate verdict**, lot L1d-2, volatile. One per thing played (whatever the trigger) and per wheel validation request. See « Sim gate » below. |
| `validation_sim_demande` | page scène (L1d-3), scripts | `{"id": "v1", "name": "eternel-show/trip"}` | **Wheel validation request** (« Valider les roues pour le robot »), lot L1d-2, volatile, sim only. Accepted only if the current version was played to the end in sim (`non_rejouee` otherwise). With `"avis": "garder"\|"a_refaire"` and `"note"` (≤ 120 chars, may be empty) in addition : **David's opinion on a played bug** (lot B2 bis), see « Sim gate ». |
| `roues_refusees` | `animations_node` | `{"name": "trip", "raison": "non_validee_sim"}` | **Play gate**, lot L1d-2, volatile : a wheel track not validated in sim is built EMPTY on the robot (the rest of the sequence plays) ; WARNING in the log. |

Other inputs: `/vision/person` (`PointStamped`, from the vision Pi) feeds
`gaze_follower_node`.

## Data editing through the robot (lot L1d)

Spec: [`spec-L1-contrats-donnees.md`](spec-L1-contrats-donnees.md) « L1d ». ONE writer,
`data_edit_node` (`didier_web/data_edit.py`, `traiter()`), launched always by
`robot_app.launch.py` (robot, and the sim's robot container), enabled only by `DATA_EDIT=true`.

- **Kinds** (`theatre_contrats.donnees.KINDS`) : `sequence` → `json/sequences/<dossier>/<nom>.json`
  (name `<dossier>/<nom>`) ; `expression` / `lumiere` / `brique` → ONE entry of
  `expressions.json` / `robot_lights.json` / `lights_base.json` (entry name
  `[a-z0-9][a-z0-9 _-]{0,63}`) ; `image` → `medias/visuals/<mouth|eye>/<nom>.png`, content = PNG
  bytes in base64. No delete, no rename, no folder creation (git + deploy).
- **Request** : `{id, kind, mode: create|replace, name, content, base_sha256?}` ; `base_sha256`
  required in `replace` = sha256 of what the editor loaded (file bytes for `sequence`/`image`,
  canonical JSON of the ENTRY for the three others) ; different from disk → `conflit`.
  Canonical JSON : `json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`.
- **Verdict codes** (engraved) : `ok`, `inchange` (identical content : no backup, no journal),
  `edition_desactivee`, `payload_invalide`, `trop_gros`, `kind_inconnu`, `mode_inconnu`,
  `nom_invalide`, `dossier_absent`, `existe_deja`, `absent`, `nom_en_double` (the loaders index by
  bare file name), `conflit`, `cle_inconnue` (top-level keys outside the engraved list),
  `contrat`, `quota_jour` (200 backups/day), `erreur_ecriture` (target untouched).
  Warnings : `a_rejouer_en_sim`, `roues_a_valider_en_sim` (sim gate below).
- **Contract** : `theatre_contrats.donnees` (`verifier_sequence`, `verifier_expression`,
  `verifier_lumiere`, `verifier_brique`, `verifier_image`) — the SAME functions as the data
  tests. Wheel tracks are bounded : `[fraction, [left, right]]` numbers only, |value| ≤ 0.89,
  a non-zero image held ≤ 60 000 ms, `duration` ≤ 300 000 ms when the track is non-empty, last
  image `[0, 0]`. Images entering : PNG, CRCs right, 24x16 (mouth) / 8x8 (eye), RGB 8 bits
  non-interlaced, ≤ 16 384 bytes.
- **Write order** : backup of the old file in `json/backup/<YYYY-MM-DD>/` (replace, and any
  entry-file write ; 30 dated folders kept) → line appended + fsync to
  `json/backup/EDITIONS-EN-ATTENTE.jsonl` (BEFORE writing) → temp file `json/backup/.tmp/<id>`
  (`medias/.tmp/<id>` for an image : other mount) → `os.replace` + fsync of the folder → owner of
  `json/` restored, mode of the replaced file kept.

### Sim gate (lot L1d-2)

Nothing modified reaches the real robot without having been played in sim. Register
`data/json/validations-sim.json` (versioned ; `indent=1`, sorted keys ; written ONLY in sim by
`validation_sim_node`, never by hand) : `{"version": 1, "sequence": {"<dossier>/<nom>": {"rejeu",
"roues", "origine_roues": "sim"|"heritee"}}, "expression": {"<nom>": {"rejeu"}}, "lumiere": {…}}`.
A played bug may also carry `"avis": {"valeur": "garder"|"a_refaire", "note", "empreinte"}` (lot B2 bis,
contract `theatre_contrats.bugs_joues`) : David's opinion on THAT version of the file (`empreinte` =
`empreinte_contenu`) ; file modified, `apres_protocole_camera` included → the opinion lapses. It is not a
stamp : never required by the barriers below, and no replay needed. `a_refaire` → the selector skips the
bug ; on the real robot, `animations_node` plays a bug only with `apres_protocole_camera: false` AND
`garder` on the loaded version.
Fingerprints : `theatre_contrats.donnees.empreinte_contenu` / `empreinte_roues`.

- **Stamp `rejeu`** (observer, whatever triggered the play) : sequence — `animation_state` goes to
  the name then back to `""` between 0.95 × `duration` and `duration` + 5 s, no new ERROR/CRITICAL
  line in the robot log (unreadable, rotated — other inode — or shortened log → `erreur_journal`, never a
  stamp), nodes present at start still there, and for a wheel track a `cmd_vel` received during the play and
  every direction written in the track (sign of v, sign of ω ; a frame at 100 % is never played, T178) asked on
  `cmd_vel_anim`, and the commands counted per direction on `cmd_vel_anim_sur` : at most one missing (depth-1
  queues, T307), never all of them ; `corps_sur/etat` never other than `ARME` ; at least one non-null `cmd_vel` if
  a movement left the safe body ; else `roues_sans_cmd_vel` (`cmd_vel` mixes the other sources : it
  proves the stop, not the track) — and, from 1 s to 2.5 s after the end (slow sim), a last `cmd_vel` null AND received
  after the end (the deadman sends zeros at 20 Hz at rest), else `roues_non_arretees` ;
  a NaN is neither a movement nor a stop (T302, T305) ; expression / light — name
  received on `face` / `robot_lights`, `face_sim_node` / `leds_sim_node` alive and error-free for
  min(`duration`, 10 s) without another command. Same fingerprint already stamped with the same warnings → no write.
- **Warning `recul_jamais_vu`** : only reverse motions (v < 0) were held back, by a `corps_sur` that answered
  and whose `corps_sur/etat` stayed `ARME` with `vue.arriere` false during the whole play → stamped, with
  `"avertissements": ["recul_jamais_vu"]` in the verdict (also in the answers to a wheel validation) and next
  to `rejeu` in the register (dropped by the next stamp without it).
- **Codes** (engraved, `didier_web.validation_sim`) : played — `tamponnee`, `deja_tamponnee` (ok),
  `interrompue`, `trop_longue`, `erreur_journal`, `noeud_absent`, `roues_sans_cmd_vel`,
  `roues_non_arretees`, `absente`, `homonyme` (same bare name in two folders : never stamped),
  `erreur_ecriture` ; wheel request — `roues_validees`, `deja_validees` (ok), `non_rejouee`, `version_changee`,
  `sans_roues`, `absente`, `nom_invalide`, `payload_invalide`, `erreur_ecriture` ; opinion — `avis_note`
  (ok), `avis_invalide`, `pas_un_bug`, `absente`, `nom_invalide`, `payload_invalide`, `erreur_ecriture`.
- **Barriers** : host test `test_validations_sim.py` (every element stamped, every wheel track
  validated, no orphan) ; `python3 -m theatre_contrats.donnees non-validees <data>` (exit 1 if
  anything waits — read by the Ansible guard, L1d-4) ; on the robot, `animations_node` parameter
  `exiger_validation_roues` (default true ; launch argument of `robot_app.launch.py`, set false
  by the sim's robot-container entry only, `machines/sim/robot/entree.sh` ; ignored outside domain 43).

## Drive chain (geometry_msgs/Twist — safety path, frozen contract)

Since lot A0-4 (20/11, `docs/spec-A0-corps-sur.md` §3) the three AUTONOMOUS inputs are
**requests**: they go through the safe body (`didier_corps_sur`, node `corps_sur`) BEFORE
`twist_mux`, which subscribes to their filtered `_sur` outputs. The remote does not.

```
wheels (StringTime, anim only) -> wheels_bridge -> cmd_vel_anim ──┐
suivi, route (person_follower, route_driver) -> cmd_vel_follow ─┼─> corps_sur -> cmd_vel_anim_sur (10)
cmd_vel_web (web_bridge_node, SIM-ONLY) ───────────────┘            cmd_vel_follow_sur (20)
                 scan, e_stop, superviseur/battement,               cmd_vel_web_sur (50) ─┐
                 corps_sur/rearmer -> corps_sur -> corps_sur/etat (latched), diagnostics   │
cmd_vel_remote (telecommande_core ONLY, NOT filtered) ────────────────────── (100) ─────┤ twist_mux
                                                                         e_stop lock 255 ┘
        -> cmd_vel_mux -> twist_deadman (zeros at 20 Hz after 400 ms silence)
        -> cmd_vel -> wheels_node (local 400 ms deadman, hard stop on zero twist)
           twist_deadman -> roues/battement (std_msgs/Empty, 5 Hz on the steady clock, best effort 1)
                            -> telecommande (its liaison: stale after 1.0 s, L4d-1a)
```

`cmd_vel_remote` has ONE writer since L4d-1a (D24): the new remote (`telecommande_core`, ceiling
0.25 m/s); graved by `test_wheels_bridge_node.py` (packages scan) and smoke check TC21 (graph).

| Topic (relative) | Type | Dir. (corps_sur) | QoS | Note |
|---|---|---|---|---|
| `scan` | `sensor_msgs/LaserScan` | in | best effort, 1 | lidar (sim: `pont_lidar`; robot: `sllidar_ros2`, A0-6) |
| `cmd_vel_anim`, `cmd_vel_follow`, `cmd_vel_web` | `geometry_msgs/Twist` | in | reliable, 1 | requests; publishers unchanged |
| `cmd_vel_anim_sur`, `cmd_vel_follow_sur`, `cmd_vel_web_sur` | `geometry_msgs/Twist` | out | reliable, 1 | one output per input, plus the anticipated ZERO (always null) when the body becomes blocked |
| `e_stop` | `std_msgs/Bool` | in | reliable, 10 | same topic as the mux lock; also read by `animations_node` and every `servo_node` (T177, below) |
| `superviseur/battement` | `std_msgs/Empty` | in | best effort, 1 | contract for A-préalables: ≥ 5 Hz, any message = present. **Nobody publishes it** since L4c (David's decision of 30/11, D23); `exige: false` everywhere |
| `corps_sur/rearmer` | `std_msgs/Empty` | in | reliable, 10 | lifts a lock once its cause is gone; published by the stage page « Réarmer » button (`web_bridge_node`, WS type `corps_sur_rearmer`, writer only, A0-5) |
| `corps_sur/etat` | `theatre_interfaces/StringTime` | out | latched | JSON `{etat, cause, zone, d_min_m, vue, superviseur, temoin, terrain}`, on change; shown on the stage page (read-only topic of `web_bridge_node`, A0-5) |
| `diagnostics` | `diagnostic_msgs/DiagnosticArray` | out | reliable, 10 | 1 Hz; ERROR in VERROU |

Safe by construction: if `corps_sur` dies, freezes or is not launched, nothing reaches the `_sur`
topics, the mux falls silent and the deadman stops the wheels within 400 ms. On the robot, until
the lidar is mounted, `corps_sur` stays in DEMARRAGE `capteur_absent`: sequences play without
their wheels, the remote drives as before.

`cmd_vel_web` (priority **50**, timeout 0.5 s) is the web drive input, between the
physical remote (100, always wins) and animations (10). It is published ONLY when
`web_bridge_node` runs with `drive_enabled:=true` (default false, **SIM-ONLY** —
real-robot use is gated on the wheels camera protocol). Frozen contract verified
by `test_twist_mux_contract.py`.

⚠️ The `e_stop` lock is declared in `twist_mux.yaml` (and read by `corps_sur`, A0-4) but **no node
publishes on `e_stop` yet** (neither robot nor controller, checked 2026-07-11). The actual
emergency stop relies on the deadman (silence → zeros). Wiring a real source is
pending (W1).

Since T177 (2026-12-28) `e_stop` true also stops the body without the game selector:
`animations_node` cuts the running sequence (same cut as `animation=false`) and refuses any new one;
each `servo_node` freezes where its ramp stands (PWM held, random mode off) and ignores every order,
`"stop"` included. Once lifted, nothing moves before a new order. Never received = false.

## API web (W0)

Pont HTTP + WebSocket (`didier_web` package, autonome façon `didier_drive`, node
`web_bridge_node`) exposant un SOUS-ENSEMBLE des topics ci-dessus pour une UI
navigateur. Implémentée le 2026-07-11 (sim), voir
[`etude-interface-web.md`](etude-interface-web.md) pour le plan complet
(phases W1-W5). **W0 = supervision + contenus + panneau technique. La whitelist
`cmd` n'expose NI roues (`wheels`/`cmd_vel_*`) NI verrou `e_stop`** — garantie
inchangée. Le pilotage roues (W3, partie sim) passe par un canal `drive`
SÉPARÉ (message `drive` → `cmd_vel_web`), **SIM-ONLY, derrière `drive_enabled`
(défaut false)** : voir le bloc pilotage plus bas. Le verrou `e_stop` reste sans
source (W1 à venir).

- **Port** : paramètre ROS `web_port` (défaut `8765` — 8088 évité, c'est le
  défaut Superset et la collision a été vécue sur le PC de dev en réseau
  host ; `WEB_PORT` le surcharge en sim). En sim :
  `cd machines/sim && docker compose up -d` puis
  `http://localhost:8765`.
- **Endpoints HTTP** : `GET /` (page UI), `GET /static/*` (assets), `GET
  /api/catalog` (catalogue JSON pour les boutons — faces/audios/animations/
  relais/robot_lights, construit depuis `json/`), `GET /video` (flux MJPEG
  `multipart/x-mixed-replace` de la caméra embarquée, servi à `video_fps` ;
  **503 "pas de vidéo"** si aucune frame fraîche depuis 2 s — l'UI affiche alors
  un placeholder). `GET /api/data?kind=<kind>[&name=<nom>]` (lot L1d-3, LECTURE
  SEULE, `didier_web.lecture_donnees` sur `data_dir`, défaut `/home/ros2_ws/src/robot`) :
  sans `name`, liste triée `[{name, rejeu?, roues?}]` des éléments du kind (`sequence`,
  `expression`, `lumiere`, `brique`, `image`) avec leur état de porte sim lu au registre
  (`a_jour`, `a_faire`, `heritee` pour les roues ; clé absente = sans objet) ; avec `name`,
  `{name, content, sha256}` (`content` en base64 pour une image ; `sha256` = le
  `base_sha256` d'un `replace`). Kind hors liste, nom hors forme (`nom_valide`) ou absent → 404.
  `GET /api/bugs-joues` (lot I0, 22/11, LECTURE SEULE, `lecture_donnees.bugs_joues(data_dir)`) :
  `{"acceptes": [{id, desc, apres_protocole_camera, duree_s, direction, pistes, avis}], "refuses": [{chemin, erreurs}], "avis_erreur"}`
  (`avis` : celui de David sur cette version, ou `null` ; `avis_erreur` : registre illisible, sinon `null`)
  — les bugs joués jugés par `theatre_contrats.bugs_joues` ; la page joue un bug par `cmd`
  `animation` = `id`.
  `GET /api/audio` (22/11, SIM-ONLY : 404 hors domaine 43, LECTURE SEULE) : verdict de l'onglet
  « Audio » = `didier_web.panneau_audio.synthese(état de la veille audio de l'hôte, chat_state,
  dernier chat_hearing)` — `{service, verdict: ok|attention|ko|attente, message, action, autres,
  entree: {nom, present, muet, suit_ubuntu, casque, casque_connecte, pct, pct_3s, seuil_pct},
  sortie: {…}, temoins: {entend: oui|jete|non, entendu, parle, chat_state}, redetection,
  derniere_action}`. La veille (`machines/sim/banc-vision/audio_veille.py`) est lue sur
  `http://127.0.0.1:<audio_banc_port>` (défaut 8767) ; injoignable = `verdict: ko`, `service: false`.
- **Aperçu des bandes LED** (lot I0, 22/11) : le pont tient un modèle de ce que le ruban du robot
  afficherait d'après les `robot_lights` reçus (`didier_web.apercu_lumieres`) ; le message
  `state` porte `lumieres` = `{sequence, brique, methode, rgb, depuis_ms, luminosite, repos,
  bandes: [{nom, leds}]}`, et un message serveur `{"type": "lumieres", "lumieres": {…}}` part
  dès que la brique change (relu à 10 Hz). La page dessine les pixels (`static/lumieres.js`).
- **Source vidéo** (paramètre `camera_compressed`, 2026-07-11) : en **sim**,
  `camera/image_raw` (sensor_msgs/Image brut de la caméra gz, encodé JPEG par le
  bridge) ; sur le **vrai robot**, `camera/image_raw/compressed`
  (sensor_msgs/CompressedImage DÉJÀ en JPEG, publié ~5 i/s par le
  `person_tracker` du **Pi vision** — seule source possible, la webcam lui
  appartient en exclusif) servi TEL QUEL, zéro ré-encodage (~125 Ko/s réseau,
  compatible WiFi/4G). Câblé dans `robot_app.launch.py` (robot réel) et
  exposé en argument de `web.launch.py`.
- **Second flux, perception** (paramètre `perception_topic`, 2026-10-31, défaut
  vide = désactivé, aucun abonnement) : `GET /perception`, MJPEG LECTURE SEULE
  d'un `CompressedImage` (QoS best effort depth 1), servi par le même code que
  `/video` (404 si désactivé). `hello.perception` l'annonce ; la page `/scene`
  affiche alors « Ce que Didier voit ». Posé en sim par l'entrée du conteneur robot (`machines/sim/robot/entree.sh`)
  (`camera/image_raw/compressed`, la webcam vue par person_tracker) ; jamais sur
  le vrai robot (`robot_app.launch.py` ne le passe pas). Topic hors whitelist.
- **WebSocket** : `GET /ws`. Le `msg` publié sur les topics ROS est sérialisé
  EXACTEMENT comme la télécommande (`msg.msg = json.dumps(valeur)`, pas de
  ré-emballage `{topic: valeur}` sur le fil).

**Whitelist** (`didier_web.web_protocol.WHITELIST`, seuls topics publiables) :
  - spectacle : `animation`, `face`, `audio`, `robot_lights`
  - technique : `relay`, `neck`, `left_eye`, `right_eye`, `left_arm`,
    `right_arm`, `gaze`, `chat`, `persona`, `system`, `chat_text`,
    `chat_instruction` (2026-10-14 : souffler un texte « entendu » / poser une
    consigne de jeu, cf. tableau des topics) (`chat` = toggle on/off
    de la parole IA, consommé par chat_node sur le Pi vision — même contrat
    que `gaze` ; `persona` = sélection de la personnalité de Didier, payload
    `"bougon"`/`"naif"`/`"vantard"`/`"mauvaisefoi"`, cf. `vision.ai.personas` —
    nouvelle session de conversation à chaque changement)
  - **répétition** (`WHITELIST_REPETITION`, SIM-ONLY) : `route`, `route_speed`,
    `rehearsal/cmd`, `camera_enable`, `camera_source`, `jeu/console`, `sim/partenaire_cmd`, `follow` — dans la whitelist EFFECTIVE seulement si le node a
    `rehearsal_enabled` (launch `rehearsal:=true`, env `REHEARSAL=true`) ET
    tourne en domaine 43 (`rehearsal_allowed`) ; annoncés par `hello.rehearsal`.
    Sur le vrai robot : refusés comme un topic inconnu.
  - **masqués** (`TOPICS_MASQUES`) : `chat_instruction` et `route_speed` sont
    publiables mais leur dernière valeur n'apparaît JAMAIS dans `state` (la
    consigne en cours, la batterie faible = le tirage). Le masque reste valable pour
    la console `/` ; depuis le 18/11 (re-décision de David) la page scène montre
    les coulisses par des topics dédiés : `mission_state` (lecture, latché) et,
    en flux (`TOPICS_FLUX`, volatils), `chat_situation`, `chat_prompt`,
    `rehearsal/journal`.
  - lecture seule (`TOPICS_LECTURE`, jamais publiables depuis le web) :
    `chat_state`, `persona_state`, `route_state`, `follow_state`, `follow_info`, `jeu/impro_state`, `chat_audio_chain`, `rehearsal/state`
    (séance + arrêt vocal, sans info de panne), `camera_state`, `camera_source_state` et `camera_sources`, topics d'ÉTAT latchés publiés par
    chat_node (Pi vision) — pilotent la surbrillance verte `en-cours` des
    boutons Parole/Personnalité de la console (chat_node absent = aucun
    bouton vert). Le groupe Gaze, lui, est surligné d'après le DERNIER ORDRE
    vu sur le topic `gaze` (gaze_follower ne publie pas d'état propre —
    approximation à remplacer si un `gaze_state` naît un jour).

**Messages client → serveur** (JSON, un objet `{"type": ...}` par message) :
| Type | Champs | Effet |
|------|--------|-------|
| `auth` | `token: str\|null` | Authentifie la connexion ; token serveur vide/null = accès libre (dev/sim). |
| `hb` | `t: int` (ms client) | Heartbeat du writer ; répond `hb_ack` avec le même `t` (mesure RTT côté client). |
| `cmd` | `topic: str` (whitelist), `value: any`, `time: int` (ms, défaut 0) | Publie sur le topic ROS (writer seulement). |
| `take_control` | — | Reprise d'écriture explicite (toujours autorisée pour un client authentifié). |
| `stop_all` | — | (accepté de tout client authentifié, sans la main) STOP général de la régie (page `/`), roues d'abord (décision de David du 28/11). Publie dans l'ordre, chaque envoi isolé (un envoi qui lève est journalisé, les suivants partent) : Twist nul sur `cmd_vel_web` ; répétition activée : `route="off"`, `follow="off"`, `jeu/console={"cmd":"stop"}` (verrou console de David), `rehearsal/cmd="stop"` (l'abort vide aussi la file de la panne `retard`) ; `animation=false` (coupe aussi les pistes roues des séquences) ; `audio`, `face`, les 5 servos à `"stop"` ; `jeu/impro="off"` (28/12) ; `"stop"` sur chaque topic d'ordre des appareils du registre. Répond `ack` avec `rates` : la liste des topics ratés (`cmd_vel_web` pour le Twist), vide si tout est parti. Limites connues : sur le vrai robot le Twist web est inerte (`drive_enabled` faux) et le suivi de personne (`cmd_vel_follow`) n'est arrêté par aucun STOP de la page. |
| `scene_stop` | — | (accepté de tout client authentifié, sans la main) Gros STOP du panneau « Jeu » de la page scène (28/11) : Twist nul, `follow="off"` (répétition activée), `animation=false`, puis (répétition activée) `jeu/console={"cmd":"stop"}`, puis `audio="stop"` (25/12). Ni route ni séance : un GO console fait repartir Didier (règle S1). Mêmes isolement et `ack` avec `rates` que `stop_all`. |
| `drive` | `x: float`, `z: float` (∈ [-1, 1]) | **SIM-ONLY.** Consigne de pilotage roues normalisée (x = linéaire avant/arrière, z = angulaire). Voir bloc pilotage ci-dessous. |
| `data_edit` | `demande: {id, kind, mode, name, content, base_sha256?}` | **Lot L1d-3**, writer seul. Publie la demande, en JSON compact, sur `data_edit` (format et codes : § « Data editing through the robot »). Le pont ne juge que l'enveloppe (objet, `id` texte non vide) et la taille (≤ 131 072 octets UTF-8, `DATA_EDIT_TAILLE_MAX`, égale à celle de l'écrivain par test) ; le reste est jugé par le robot. Publisher créé SEULEMENT si `data_edit_enabled` (drapeau `DATA_EDIT`), sinon `err`. `ack` = publiée ; le verdict arrive par le flux `data_edit_result`, même `id`. |
| `valider_roues` | `id: str`, `name: "<dossier>/<nom>"`, `empreinte: str` (optional) | **Lot L1d-3, SIM-ONLY**, writer seul. Publie `{id, name[, empreinte]}` sur `validation_sim_demande` (T296 : `empreinte` = version seen, copied from the `tamponnee` / `deja_tamponnee` verdict ; differs from the file → `version_changee`) (publisher créé seulement en domaine 43, sinon `err`) ; verdict par le flux `validation_sim`, même `id`. |
| `avis_bug` | `id: str`, `name: "bugs-joues/<id>"`, `avis: "garder" \| "a_refaire"`, `note: str` (≤ 120, vide permise) | **Lot B2 bis, SIM-ONLY**, writer seul. Même topic, même publisher et même verdict que `valider_roues`. |
| `audio_banc` | `action: "tester" \| "redetecter"` (liste fermée) | **22/11, SIM-ONLY**, writer seul. Relayé à la veille audio de l'hôte (pas un topic) : `tester` = bip par la chaîne de la voix ; `redetecter` = `audio_banc.py choisir auto --sans-redemarrer`, puis, à sa fin, `chat` `off` → `on` si la parole était active (le micro de la tête se rouvre sur le nouveau choix). `ack` = fait / lancée ; détail par `GET /api/audio`. Veille injoignable ou refus → `err`. |

`data_edit` et `validation_sim_demande` ne sont dans AUCUNE whitelist : un `cmd` ne peut pas
les publier.

**Pilotage roues (`drive`, SIM-ONLY, W3)** — canal SÉPARÉ des `cmd` (ne passe
PAS par la whitelist ; `cmd_vel_web` n'y figure jamais) :
- **Format** : `{"type":"drive","x":<float>,"z":<float>}`, émis ~15 Hz par le pad
  ou la manette. `x`/`z` non-numériques (bool exclu), NaN ou inf → **refusés**
  (`err`) ; débordement de [-1, 1] → **clampé SILENCIEUSEMENT** (pas de spam à
  15 Hz sur 1 % de dépassement).
- **Plafonds SERVEUR (durs)** : `drive_to_twist` applique `|lin| ≤ max_linear`
  (défaut 0.5 m/s) et `|ang| ≤ max_angular` (défaut 1.0 rad/s) — un navigateur
  bugué/compromis ne peut pas les outrepasser. Le facteur "vitesse %" de l'UI ne
  fait que réduire davantage.
- **Zéro automatique** : après `DRIVE_TIMEOUT_S = 0.3 s` de silence de drive, le
  node publie UN Twist nul (arrêt franc), une seule fois par arrêt (anti-spam,
  motif `DriveFlow`). Zéro immédiat aussi sur : relâchement du pad, déconnexion
  du writer, perte d'écriture (timeout heartbeat / `take_control`), `stop_all` et `scene_stop`.
- **`drive_enabled`** : paramètre node (défaut **false**). À false, le publisher
  `cmd_vel_web` N'EXISTE PAS (aucun mouvement possible) et un `drive` reçu est
  refusé (`err "pilotage désactivé"`). L'UI grise alors le pad. Réel = protocole
  caméra d'abord (SIM-ONLY).

**Messages serveur → client** : `hello` (`domain_id`, `mode`:
`SIMULATION`/`ROBOT RÉEL`/`INCONNU` selon `ROS_DOMAIN_ID` 43/42/autre,
`writer`, `token_required`, + `drive_enabled`, `max_linear`, `max_angular` pour
que l'UI verrouille le pad et affiche les plafonds), `hb_ack` (`t` échoté),
`rehearsal` (bool : boutons route/vitesse/séance de `/scene`), `data_edit` (bool, L1d-3 :
le pont relaie les retouches → éditeur de `/scene`), `validation_sim` (bool, L1d-3 : domaine 43,
états de porte sim et bouton de validation des roues), `audio_banc` (bool, 22/11 : domaine 43,
onglet « Audio » de `/scene`)), `feed`
(`topic`, `msg` — UN message par événement d'un topic de FLUX, `TOPICS_FLUX =
{chat_transcript, chat_hearing, jeu/journal, data_edit_result, validation_sim, roues_refusees}`,
diffusé immédiatement à tous les clients, sans historique),
`ack` (`topic` — non émis pour `drive` : 15 Hz spammerait le fil), `err`
(`reason` — connexion JAMAIS fermée sur un message invalide, motif du
décodage StringTime commun), `state` (toutes les 2 s : dernier payload +
âge par topic, liste des nodes ROS vivants, nombre de clients, écriture
détenue ou non).

**Pages** : `/` = console de régie ; `/scene` (2026-10-14) = la scène de
répétition : caméra (`/video`), visage LED (flux MJPEG de `face_sim`, URL
modifiable), conversation en direct (`feed`), clavier (`chat_text`), consigne
(`chat_instruction`), Parole/persona, et — si `hello.rehearsal` — route
on/off/restart, slider `route_speed`, séance start/stop. Fichiers :
`scene.html` + `scene.js` + `scene.css` (styles propres, chargés après le
`style.css` partagé avec la console ; disposition : `docs/spec-refonte-page-scene.md`,
12/11). La scène ignore la
cible mémorisée de la console (jamais de bascule silencieuse vers le vrai
Didier) et n'affiche ni pannes ni consignes. Si `hello.data_edit` (lot L1d-3) :
« Éditer les données », en bas de la colonne de droite — séquence, expression,
lumière, brique (Charger / Envoyer / Rejouer, verdict corrélé par `id`, « pas de
réponse du robot » après 5 s, JSON illisible jamais envoyé) et envoi d'une image PNG
du visage ; si `hello.validation_sim`, états de porte sim et « Valider les roues pour
le robot ». Mode d'emploi : `docs/operations.md` § « L'éditeur de la page scène ».

**Session / heartbeat** : écriture EXCLUSIVE — le premier client authentifié
l'obtient, les suivants sont lecteurs (`take_control` la reprend
explicitement). Le writer doit battre (`hb`) au moins toutes les
`HEARTBEAT_PERIOD_S` = 1.0 s ; silence > `WRITE_TIMEOUT_S` = 3.0 s → écriture
libérée (personne ne la récupère automatiquement). Toute la logique
(`didier_web.web_protocol`) est pure (horloge injectée) et testée sans ROS ni
réseau (`robot/tests/unit/test_web_protocol.py`, `test_web_catalog.py`).

## Files & directories consumed
- `json/expressions.json`, `json/sequences/**`, `json/robot_lights.json`,
  `json/lights_base.json`, `json/colors.json`: validated by the data contract
  `theatre_contrats.donnees` (lot L1d), called by the data tests
  (`packages/didier_core/test/unit/test_sequences_json.py`, `test_sequences_assets.py`,
  `test_expressions_json.py`, `test_lights_json.py`) AND by the robot's writer — every
  referenced visual/audio/brick must exist, wheel tracks are bounded.
- `medias/visuals/{mouth,eye}/`: PNG assets, mouth 24x16 / eye 8x8 (enforced) ;
  `test_visuels_png.py` holds them to the strict image contract, 21 legacy exceptions engraved.
- `json/backup/` (lot L1d, not versioned) : backups, journal of edits not yet brought back.
- `medias/audios/`: audio assets (versioned).

## Outputs
- Application log: `/home/ros2_ws/log/robot.log` INSIDE the container (not
  docker stdout).
- Hardware side-effects through `robot/actions/*` (PCA9685 servos/wheels PWM,
  WS2812 strip via `FastNeoPixel` (vendored write, frame-completion sleep
  kept — incident 2026-07-13), relays).

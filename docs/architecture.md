# Robot Runtime Architecture

## Purpose
`dadou_robot_ros` is the software deployed on the robot's Raspberry Pi 4
(Docker, ROS 2 **Jazzy**). It plays authored animation sequences, reacts to the
remote controller (`packages/telecommande_core` since L4; the old one was removed in L4d-1c c-3) and to the vision Pi, and actuates the
physical subsystems.

## Two worlds in one repository
- **`didier_core`** — the Python application, package `packages/didier_core/` of the
  mono-repo since L1e-3c (2026-11-07; it was the `robot/` module of this repo, imported as
  `robot.*`, now `didier_core.*`; executables unchanged). Its DATA (`json/`, `medias/`, `db/`,
  `conf/`) stays in this repo, root read from `DIDIER_DATA_DIR`. It is coupled to the
  shared library `dadou_utils_ros` (a standalone package of `packages/` since L1e-3a,
  2026-11-07 — it used to be a symlink in this repo; no versioning, protected by
  contract tests and the root CI).
- **`packages/`** (mono-repo root; they lived in this repo's `conf/` until L1e-1,
  2026-11-06, names unchanged) — standalone ROS 2 (ament) packages built by colcon:

| Package | Role | Depends on |
|---|---|---|
| `theatre_interfaces` | messages (`StringTime`, …) — **`packages/theatre_interfaces` of the theatre-robot mono-repo: single copy for robot/vision/remote since lot L1a (2026-11-02), renamed from `robot_interfaces` in lot L1e-3b (2026-11-07), message names unchanged** | nothing — the shared contract |
| `theatre_contrats` | **`packages/theatre_contrats` (lot L1a)**: topic names (relative), payload keys, organ names, the StringTime codec, QoS profiles, the `chat_move` request form and the black-box JSONL journal format (`chat_move.py`, `journal.py`, L5-2b) — pure Python | nothing (stdlib) |
| `didier_drive` | cmd_vel chain (bridge, twist_mux config, deadman, kinematics) | `theatre_interfaces`, and `theatre_contrats` for the `roues/battement` name (L5-2a) |
| `didier_sim` | Gazebo Harmonic simulation (servos + LED logic re-implemented) | `theatre_interfaces`, `theatre_contrats` (its extension-less Python scripts) |
| `didier_description` | URDF (xacro) | — |
| `didier_vision` | perception/speech brain of the vision Pi — **`packages/didier_vision` since L1e-3d (2026-11-08)**, ex-package `vision` (`vision.*` → `didier_vision.*`, executables unchanged); DATA lives outside the repo (`~/ros2_ws/src/vision/` on the Pi), root read from `DIDIER_VISION_DATA_DIR` | `theatre_interfaces`, `theatre_contrats`, `dadou_utils_ros` (nothing from `didier_core`) |
| `didier_bringup` | launch of the real app | `didier_core.*` + utils (the one assumed exception) |

`didier_drive` and `didier_sim` import **nothing** from the application (contracts aside: `theatre_contrats` is not application code): the
sim/real boundary is code duplication by design (documented in their
docstrings), with mirror unit tests on both sides. Runtime isolation is doubled
by `ROS_DOMAIN_ID` (42 = real robot, 43 = simulation) — a test command must
never be able to reach the real Didier.

## Dépendances entre paquets (vérifiées en CI)

La table ci-dessus dit le rôle ; la carte complète et EXACTE est celle-ci, calculée depuis
`tests/architecture/architecture.toml` par `test_la_figure_de_la_doc_suit_le_toml` (le test donne
le bloc à recopier quand le TOML change). Flèche pleine : le code (Python sans extension compris,
D35) importe le voisin, cite un de ses types par son nom ou lit un de ses fichiers ; pointillés : un
launch démarre son nœud ou lit son share. Un cycle toléré, dette nommée, serait en rouge : il n'y
en a plus depuis L5-3 (05/12, `didier_jeu` ↔ `didier_rehearsal` cassé : le launch du sélecteur
inclut la répétition, plus l'inverse). Les arêtes DETTE sont commentées dans le TOML. Les `package.xml` disent la même carte
(`test_les_package_xml_disent_la_carte`), aux écarts nommés près (`[package_xml.absents]`).

<!-- vue-archi:debut -->
```mermaid
graph LR
  didier_bringup --> didier_core
  didier_bringup --> theatre_contrats
  didier_core --> dadou_utils_ros
  didier_core --> didier_drive
  didier_core --> theatre_contrats
  didier_core --> theatre_interfaces
  didier_corps_sur --> theatre_contrats
  didier_corps_sur --> theatre_interfaces
  didier_drive --> theatre_contrats
  didier_drive --> theatre_interfaces
  didier_jeu --> didier_rehearsal
  didier_jeu --> theatre_contrats
  didier_jeu --> theatre_interfaces
  didier_perception --> theatre_contrats
  didier_perception --> theatre_interfaces
  didier_rehearsal --> didier_corps_sur
  didier_rehearsal --> theatre_contrats
  didier_rehearsal --> theatre_interfaces
  didier_sim --> theatre_contrats
  didier_sim --> theatre_interfaces
  didier_vision --> theatre_contrats
  didier_vision --> theatre_interfaces
  didier_web --> theatre_contrats
  didier_web --> theatre_interfaces
  sono_core --> theatre_contrats
  sono_core --> theatre_gabarit
  sono_core --> theatre_interfaces
  telecommande_core --> theatre_contrats
  telecommande_core --> theatre_gabarit
  telecommande_core --> theatre_interfaces
  theatre_gabarit --> didier_core
  theatre_gabarit --> didier_web
  theatre_gabarit --> theatre_contrats
  theatre_gabarit --> theatre_interfaces
  didier_bringup -. lance .-> didier_core
  didier_bringup -. lance .-> didier_drive
  didier_bringup -. lance .-> didier_web
  didier_drive -. lance .-> didier_corps_sur
  didier_jeu -. lance .-> didier_rehearsal
  didier_sim -. lance .-> didier_description
  didier_vision -. lance .-> didier_perception
  classDef cycle stroke:#c00,stroke-width:3px
```

Dépendances de test (en plus de celles du paquet) :

- `didier_core` → `didier_bringup`, `didier_corps_sur`, `didier_description`, `didier_jeu`, `didier_rehearsal`, `didier_sim`, `didier_vision`, `didier_web`, `sono_core`, `telecommande_core`
- `didier_corps_sur` → `didier_core`, `didier_drive`, `didier_rehearsal`, `didier_web`
- `didier_jeu` → `didier_core`, `didier_corps_sur`, `didier_vision`
- `didier_perception` → `didier_rehearsal`
- `didier_web` → `didier_core`
- `telecommande_core` → `didier_core`, `didier_corps_sur`, `didier_drive`, `didier_vision`, `didier_web`
- `theatre_contrats` → `didier_corps_sur`
- `theatre_gabarit` → `sono_core`

Code de `machines/` :

- `machines/sim` → `didier_core`, `didier_corps_sur`, `didier_rehearsal`, `didier_vision`, `theatre_contrats`, `theatre_interfaces`
- `machines/telecommande` → `telecommande_core`
<!-- vue-archi:fin -->

Arêtes voulues hors contrat (décision de David, ticket D4) : `didier_rehearsal` → `didier_corps_sur`
est gardée — le régisseur lit deux nombres fixes (`caisse.x_avant`, `zones.marge_arret_m`) dans le
fichier de réglages du corps sûr pour garer « aller voir » hors de la bande d'arrêt, et cette valeur
doit venir du fichier même du corps sûr. Le domaine ROS (43 = sim, 42 = robot) se lit partout par
`theatre_contrats.domaine` (D12) : une garde « simulation seulement » n'a pas d'autre source.

## Layering inside `didier_core/` (strictly downward, no cycles)

```
nodes/      ROS boundary: decode StringTime payloads (nodes/payload.py,
            explicit rejection of invalid JSON), 20 Hz tick (TICK_PERIOD_S)
  └─> actions/    one Action per subsystem (contract: didier_core/actions/action.py,
                  ABC update(msg) / process()) — Face, Lights, AudioManager,
                  Servo (linear ramp + I2C anti-spam + deadman), Wheels,
                  RelaysManager, AnimationManager
        └─> sequences/track.py   ONE keyframe-track class (Track), injected
                                 clock, two named constructors for the two JSON
                                 readings (emit-at-t / displayed-until-t)
        └─> visual/              ImageMapping (LED wiring as a precomputed
                                 table — the PHYSICAL truth, locked by tests),
                                 FastNeoPixel (vendored direct _rpi_ws281x
                                 write: the stock Blinka backend resolution
                                 is broken in the container; the ~31 ms
                                 frame-completion sleep is KEPT — removing
                                 it corrupted frames, incident 2026-07-13),
                                 Visual (raw PNG load)
        └─> robot_config.py / robot_static.py   deploy constants; shared
                                 CONTRACT constants live in theatre_contrats
                                 (lot L1a), imported directly (the
                                 dadou_utils_ros/utils_static shim was
                                 removed in L5-5e ; contract test)
```

## Animation pipeline
`animations_node` samples the JSON sequence tracks at 20 Hz through
`AnimationManager` (one `Track` per track: audio, face, lights, neck, eyes,
arms, wheels) and publishes per-track `StringTime` messages. Each consumer node
applies them event-driven. Values are discrete; smoothing lives in consumers
(servo linear ramp, LED frame rendering).

**Stop & deadman**: end of sequence broadcasts `"stop"` on every track. Wheels
AND servos also receive the remaining time (`msg.time`) while an animation
runs, and arm an absolute stop deadline (+2 s margin): if `animations_node`
dies mid-animation, wheels stop and servos return to rest.

## Safety & constraints
- Any movement feature MUST handle its stop case (deadman, e-stop, link loss).
- Wheels-path changes: simulation first, then the camera protocol (wheels off
  the ground) before any ground use. The drive chain contract is frozen.
- `e_stop` currently has NO publisher (mux lock is declared but sourceless) —
  the deadman is the effective safety net. `animations_node` and `servo_node`
  already obey it (T177). See `interfaces.md`.
- Face LED wiring (mouth serpentine entering bottom-right, eyes 384/448,
  bottom row and eyes mounted upside down) was established physically with the
  calibration test patterns on 2026-07-11 and is LOCKED by
  `packages/didier_core/test/unit/test_image_mapping.py` — do not "fix" those tests without
  re-running the patterns on the robot.

## Tests
1618 unit tests on 2026-11-07 (pytest, `packages/didier_core/test/unit`, run from
`packages/didier_core` with this repo's `.venv`; no hardware — deferred hardware
imports pattern), run by CI on every push — since 2026-11-11 the single workflow
`.github/workflows/tests.yml` at the mono-repo root (eight suites: core, shared lib, game
selector, contracts, perception (object table, O0, 2026-11-18), safe body `didier_corps_sur` (A0-3), vision, legacy remote); between L0 (2026-11-02) and that date the
per-repo workflows sat under `legacy/` and GitHub ran nothing. Data contracts (expressions,
lights, sequences, referenced assets) are tested too.

Complementary documentation: `interfaces.md` (topics & payload contract),
`operations.md` (deploy & calibration), `../CLAUDE.md` (working state, French).

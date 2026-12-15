"use strict";
/*
 * Partenaire de scène aux FLÈCHES du clavier (lot T101, spec docs/spec-T101-partenaire-sim.md §2.6) :
 * en sim, le cylindre vert qui représente David marche dans la direction des flèches tenues.
 * La page n'a pas de vue de dessus : haut = +x du monde, gauche = +y (droite = -y, bas = -x).
 * Tant qu'au moins une flèche est tenue, la direction part sur sim/partenaire_cmd toutes les
 * 100 ms ; relâchée (ou fenêtre quittée), la page se tait et le partenaire s'arrête seul 0,3 s plus
 * tard (didier_sim, partenaire_logic). Rien dans un champ de saisie (on y écrit, on ne marche pas),
 * rien sans la répétition (hello.rehearsal : le pont refuse le topic) ni sans la main (écriture).
 */

const PARTENAIRE_TOPIC = "sim/partenaire_cmd";
const PARTENAIRE_PERIODE_MS = 100;
// Touche -> [dx, dy] dans le repère du monde.
const PARTENAIRE_FLECHES = { ArrowUp: [1, 0], ArrowDown: [-1, 0], ArrowLeft: [0, 1], ArrowRight: [0, -1] };
const flechesTenues = new Set();
let partenaireMinuterie = null;

function dansUnChamp(el) {
  return Boolean(el) && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName));
}

function arreterPartenaire() {
  flechesTenues.clear();
  if (partenaireMinuterie !== null) {
    clearInterval(partenaireMinuterie);
    partenaireMinuterie = null;
  }
}

function envoyerPartenaire() {
  if (flechesTenues.size === 0 || !state.rehearsal || !state.isWriter) {
    arreterPartenaire();
    return;
  }
  let dx = 0;
  let dy = 0;
  for (const touche of flechesTenues) {
    dx += PARTENAIRE_FLECHES[touche][0];
    dy += PARTENAIRE_FLECHES[touche][1];
  }
  envoyerCmd(PARTENAIRE_TOPIC, { dx: Math.sign(dx), dy: Math.sign(dy) });
}

function installerPartenaire() {
  document.addEventListener("keydown", (ev) => {
    if (!(ev.key in PARTENAIRE_FLECHES) || dansUnChamp(ev.target) || !state.rehearsal || !state.isWriter) {
      return;
    }
    ev.preventDefault();   // pas de défilement de la page pendant qu'il marche
    if (flechesTenues.has(ev.key)) {
      return;              // répétition automatique du clavier : la minuterie renvoie déjà
    }
    flechesTenues.add(ev.key);
    envoyerPartenaire();
    if (partenaireMinuterie === null) {
      partenaireMinuterie = setInterval(envoyerPartenaire, PARTENAIRE_PERIODE_MS);
    }
  });
  document.addEventListener("keyup", (ev) => {
    if (!(ev.key in PARTENAIRE_FLECHES)) {
      return;
    }
    flechesTenues.delete(ev.key);
    envoyerPartenaire();   // nouvelle direction, ou plus rien de tenu : la page se tait
  });
  // Une touche relâchée hors de la fenêtre n'arrive jamais ici : on la tient pour relâchée.
  window.addEventListener("blur", arreterPartenaire);
}

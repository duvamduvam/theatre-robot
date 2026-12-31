"use strict";
/*
 * Le clavier de la scène, en répétition (hello.rehearsal) seulement.
 *
 * Partenaire de scène aux FLÈCHES (lot T101, spec docs/spec-T101-partenaire-sim.md §2.6 ; repère et
 * allures : docs/spec-suiveur-sim.md §2) : en sim, le personnage qui représente David marche dans la
 * direction des flèches tenues, DANS L'IMAGE AFFICHÉE : haut = s'éloigne de la caméra, gauche = vers la
 * gauche de l'image (retour de David du 30/12 : la vue « Large » filme Didier de face). Maj tenue =
 * allure normale (1,2 m/s), sinon lente (0,5 m/s) : Didier suit à 0,25 m/s au plus.
 * Tant qu'au moins une flèche est tenue, la direction part sur sim/partenaire_cmd toutes les
 * 100 ms ; relâchée (ou fenêtre quittée), la page se tait et le partenaire s'arrête seul 0,3 s plus
 * tard (didier_sim, partenaire_logic). Rien dans un champ de saisie (on y écrit, on ne marche pas),
 * rien sans la répétition (hello.rehearsal : le pont refuse le topic) ni sans la main (écriture).
 *
 * ENTRÉE hors d'un champ : le curseur va dans le champ de texte. ÉCHAP dans un champ où l'on tape du
 * texte : on en sort ; partout ailleurs, curseur, case, liste et bouton compris : le gros STOP
 * (spec-suiveur-sim.md §4).
 */

const PARTENAIRE_TOPIC = "sim/partenaire_cmd";
const PARTENAIRE_PERIODE_MS = 100;
// Touche -> [dx, dy] dans le repère de la vue : devant la caméra, à sa gauche.
const PARTENAIRE_FLECHES = { ArrowUp: [1, 0], ArrowDown: [-1, 0], ArrowLeft: [0, 1], ArrowRight: [0, -1] };
// Vue « Extérieur » -> où regarde sa caméra (rad), par rapport à l'avant de Didier : les caméras sont
// montées sur lui (dadou_robot_gz.urdf.xacro). « public » est fixe dans le monde (nantes.sdf).
const PARTENAIRE_ANGLES_VUES = { dos: 0, face: 3.14159, visage: -2.93, gauche: -1.5708, droite: 1.5708,
                                 large: -2.9275, dessus: 0, public: 1.0561 };
const flechesTenues = new Set();
let partenaireMaj = false;
let partenaireMinuterie = null;

function dansUnChamp(el) {
  return Boolean(el) && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName));
}

// Échap ne sort que de là : le focus resté sur un curseur ou une liste ne doit pas avaler un STOP.
function recoitDuTexte(el) {
  return Boolean(el) && (el.isContentEditable || el.tagName === "TEXTAREA"
    || (el.tagName === "INPUT" && ["text", "search", "number"].includes(el.type)));
}

// Une touche de la page, pas un raccourci du navigateur (Alt + ← = page précédente) ni un accent en
// cours de composition.
function toucheSimple(ev) {
  return state.rehearsal && !ev.ctrlKey && !ev.altKey && !ev.metaKey && !ev.isComposing;
}

function arreterPartenaire() {
  flechesTenues.clear();
  if (partenaireMinuterie !== null) {
    clearInterval(partenaireMinuterie);
    partenaireMinuterie = null;
  }
}

// En grand, ce que voit Didier : son avant. Sinon la vue extérieure choisie.
function vueDesFleches() {
  const principale = document.querySelector(".scene-tuile.principale");
  const yeux = principale && ["camera", "perception"].includes(principale.dataset.vue);
  const bouton = document.querySelector('#exterieur-vues button[aria-pressed="true"]');
  const vue = yeux || !bouton ? "dos" : bouton.dataset.cam;
  return { repere: vue === "public" ? "monde" : "didier", angle: PARTENAIRE_ANGLES_VUES[vue] || 0 };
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
  envoyerCmd(PARTENAIRE_TOPIC, { dx: Math.sign(dx), dy: Math.sign(dy), ...vueDesFleches(),
                                 allure: partenaireMaj ? "normale" : "lente" });
}

function installerRaccourcis() {
  document.addEventListener("keydown", (ev) => {
    // ev.repeat : Échap gardé enfoncé sort du champ, il ne devient pas un STOP.
    if (!toucheSimple(ev) || ev.repeat) {
      return;
    }
    if (ev.key === "Enter" && !dansUnChamp(ev.target)) {
      ev.preventDefault();   // sinon Entrée presserait aussi le dernier bouton cliqué
      choisirOnglet("jouer");
      $("scene-texte").focus();
    } else if (ev.key === "Escape" && recoitDuTexte(ev.target)) {
      ev.target.blur();
    } else if (ev.key === "Escape") {
      document.querySelector(".jeu-stop").click();   // le bouton lui-même : même envoi, même accusé
    }
  });
}

function installerPartenaire() {
  document.addEventListener("keydown", (ev) => {
    partenaireMaj = ev.shiftKey;
    if (!(ev.key in PARTENAIRE_FLECHES) || dansUnChamp(ev.target) || !toucheSimple(ev) || !state.isWriter) {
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
    partenaireMaj = ev.shiftKey;
    if (!(ev.key in PARTENAIRE_FLECHES)) {
      return;
    }
    flechesTenues.delete(ev.key);
    envoyerPartenaire();   // nouvelle direction, ou plus rien de tenu : la page se tait
  });
  // Une touche relâchée hors de la fenêtre n'arrive jamais ici : on la tient pour relâchée.
  window.addEventListener("blur", arreterPartenaire);
}

"use strict";
/*
 * Flux vidéo de la page (visage LED, perception, vu de l'extérieur) et vue principale /
 * vignettes (spec refonte, D2).
 * Découpé de scene.js (L5-7c, D11) ; carte des fichiers et ordre de chargement en tête de scene.js.
 */

// --- Visage LED (flux MJPEG de face_sim) --------------------------------------------

function urlVisageParDefaut() {
  return "http://" + location.hostname + ":" + PORT_VISAGE + "/stream";
}

function urlVisage() {
  return localStorage.getItem(CLE_URL_VISAGE) || urlVisageParDefaut();
}

// http(s) seulement : une adresse mémorisée part telle quelle dans <img src>.
function urlVisageValide(texte) {
  try {
    const url = new URL(texte);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch (e) {
    return false;
  }
}

let fluxVisage = null;

// Flux perception (lecture seule) : créé ici, chargé par surLiaison à l'annonce.
let fluxPerception = null;

// Flux « vu de l'extérieur » (lecture seule) : même mécanique que la perception.
let fluxExterieur = null;

// Un bouton par caméra (scene.html, data-cam), une seule rendue : la vue ne part au
// serveur (?vue=) qu'au chargement et sur un clic, JAMAIS dans les ré-essais automatiques.
// Deux onglets sur des vues différentes : le dernier clic gagne, sans bascule en boucle.
const CLE_VUE_EXTERIEURE = "sceneVueSim";

function installerExterieur() {
  const boutons = [...document.querySelectorAll("#exterieur-vues button")];
  const memorisee = localStorage.getItem(CLE_VUE_EXTERIEURE);
  let vue = boutons.some((b) => b.dataset.cam === memorisee) ? memorisee : "large";
  let aDemander = true;
  let dejaVue = false;   // la vue choisie a déjà donné une image
  const marquer = () => boutons.forEach(
    (b) => b.setAttribute("aria-pressed", String(b.dataset.cam === vue)));
  marquer();
  fluxExterieur = creerFluxMjpeg("exterieur", "exterieur-placeholder", () => {
    const demande = aDemander ? "&vue=" + vue : "";
    aDemander = false;
    return urlHttp("/exterior?ts=" + Date.now() + demande);
  });
  fluxExterieur.charge = false;
  // Le 503 du serveur (aucune image après ATTENTE_VUE_S) arrive ici en « error », sans son texte.
  // Seul `nantes` a la caméra « Public » ; un flux tombé après une image reste « pas de vidéo ».
  const img = $("exterieur");
  img.addEventListener("load", () => { dejaVue = true; });
  img.addEventListener("error", () => {
    $("exterieur-placeholder").textContent = vue === "public" && !dejaVue
      ? "pas de vue Public dans ce décor" : "pas de vidéo";
  });
  const recharger = () => {
    aDemander = true;
    fluxExterieur.charger();
  };
  $("btn-exterieur-refresh").addEventListener("click", recharger);
  boutons.forEach((b) => b.addEventListener("click", () => {
    vue = b.dataset.cam;
    dejaVue = false;
    localStorage.setItem(CLE_VUE_EXTERIEURE, vue);
    marquer();
    recharger();
  }));
}

function installerPerception() {
  fluxPerception = creerFluxMjpeg("perception", "perception-placeholder",
                                  () => urlHttp("/perception?ts=" + Date.now()));
  fluxPerception.charge = false;
  $("btn-perception-refresh").addEventListener("click", () => fluxPerception.charger());
}

function installerVisage() {
  const champ = $("scene-visage-url");
  champ.value = urlVisage();
  // Cache-buster comme la vidéo : relancer un flux tombé. L'adresse mémorisée est
  // toujours validée à la saisie (ci-dessous), donc new URL() n'échoue pas.
  fluxVisage = creerFluxMjpeg("scene-visage", "scene-visage-placeholder", () => {
    const url = new URL(urlVisage());
    url.searchParams.set("ts", Date.now());
    return url.toString();
  });
  $("scene-visage-refresh").addEventListener("click", () => fluxVisage.charger());
  // L'adresse ne sert qu'une fois : rangée derrière ⚙ (spec refonte, D7).
  $("scene-visage-reglage").addEventListener("click", (event) => {
    event.stopPropagation();   // ne pas promouvoir la vignette au passage
    $("scene-form-visage").hidden = !$("scene-form-visage").hidden;
  });

  $("scene-form-visage").addEventListener("submit", (event) => {
    event.preventDefault();
    const saisie = champ.value.trim();
    if (saisie === "") {
      // Champ vidé = retour à l'adresse par défaut.
      localStorage.removeItem(CLE_URL_VISAGE);
      champ.value = urlVisageParDefaut();
    } else if (urlVisageValide(saisie)) {
      localStorage.setItem(CLE_URL_VISAGE, saisie);
    } else {
      logErreur("adresse du flux visage invalide (http://hôte:port/chemin) : " + saisie);
      return;
    }
    $("scene-form-visage").hidden = true;
    fluxVisage.charger();
  });
  fluxVisage.charger();
}

// --- Vue principale et vignettes (spec refonte, D2) ---------------------------
// Quatre tuiles (extérieur, caméra, perception, visage) : une seule est
// « principale » (grande), les autres sont des vignettes. Promouvoir = changer
// une classe CSS, jamais recharger un flux. Le choix est mémorisé ; s'il porte
// sur une tuile que le serveur masque (pas d'extérieur sur le vrai robot,
// perception non annoncée), on retombe sur l'extérieur puis la caméra.
const CLE_VUE_PRINCIPALE = "sceneVuePrincipale";
const VUES_PAR_DEFAUT = ["exterieur", "camera"];

function majVuePrincipale() {
  const tuiles = [...document.querySelectorAll("#scene-media .scene-tuile")];
  const tuile = (vue) => tuiles.find((t) => t.dataset.vue === vue && !t.hidden);
  const voulue = localStorage.getItem(CLE_VUE_PRINCIPALE);
  const choisie = [voulue, ...VUES_PAR_DEFAUT].map(tuile).find(Boolean);
  tuiles.forEach((t) => t.classList.toggle("principale", t === choisie));
}

function installerVues() {
  $("scene-media").addEventListener("click", (event) => {
    // Les boutons (⟳, ⚙) et le formulaire du visage gardent leur propre rôle.
    if (event.target.closest("button, form, input")) {
      return;
    }
    const t = event.target.closest(".scene-tuile");
    if (!t || t.classList.contains("principale")) {
      return;
    }
    localStorage.setItem(CLE_VUE_PRINCIPALE, t.dataset.vue);
    majVuePrincipale();
  });
}

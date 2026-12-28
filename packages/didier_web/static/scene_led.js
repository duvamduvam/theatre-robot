"use strict";
/*
 * Bandes LED (aperçu, lot I0 : horloge et peinture, le dessin est dans lumieres.js) et
 * bugs joués (GET /api/bugs-joues).
 * Découpé de scene.js (L5-7c, D11) ; carte des fichiers et ordre de chargement en tête de scene.js.
 */

// --- Bandes LED (lot I0) : ce que le ruban afficherait ---------------------------------
// Le pont tient le MODÈLE (didier_web/apercu_lumieres.py : quelle brique, depuis quand) ;
// lumieres.js dit à quoi ressemble la brique. Ici : recaler l'horloge et peindre ~30 i/s,
// seulement onglet visible. La luminosité réelle du ruban (0,05 au repos) n'est PAS appliquée
// à l'écran (tout serait noir) : la légende la donne si un message l'a changée.
const LUMIERES_PERIODE_MS = 33;
const lumieres = { instant: null, recuA: 0, toiles: [], dernierePeinture: 0 };

function recevoirLumieres(instant) {
  lumieres.instant = instant;
  lumieres.recuA = performance.now();
  const bandes = instant.bandes || [];
  const conteneur = $("scene-lumieres-bandes");
  if (lumieres.toiles.length !== bandes.length) {
    conteneur.replaceChildren();
    lumieres.toiles = bandes.map((bande) => {
      const toile = document.createElement("canvas");
      toile.width = bande.leds;
      toile.height = 1;
      toile.title = "bande " + bande.nom + " (" + bande.leds + " LED)";
      conteneur.appendChild(toile);
      return toile;
    });
  }
  const morceaux = [instant.sequence || "inconnue"];
  if (instant.brique) {
    morceaux.push(instant.brique + " (" + (instant.methode || "méthode inconnue") + ")");
  }
  if (instant.luminosite !== null && instant.luminosite !== undefined) {
    morceaux.push("luminosité " + instant.luminosite);
  }
  $("scene-lumieres-legende").textContent = "lumières : " + morceaux.join(" · ");
}

function peindreLumieres(maintenant) {
  requestAnimationFrame(peindreLumieres);
  const instant = lumieres.instant;
  if (!instant || document.hidden || maintenant - lumieres.dernierePeinture < LUMIERES_PERIODE_MS) {
    return;
  }
  lumieres.dernierePeinture = maintenant;
  const tMs = instant.depuis_ms + (maintenant - lumieres.recuA);
  (instant.bandes || []).forEach((bande, k) => {
    const toile = lumieres.toiles[k];
    if (!toile) {
      return;
    }
    const pixels = lumPixels(instant.methode, instant.rgb, tMs, bande.leds);
    const ctx = toile.getContext("2d");
    const image = ctx.createImageData(bande.leds, 1);
    pixels.forEach(([r, g, b], i) => {
      image.data.set([r, g, b, 255], 4 * i);
    });
    ctx.putImageData(image, 0, 0);
  });
}

liaison.surLumieres = recevoirLumieres;

// --- Bugs joués (lot I0) : jeu manuel pour le visuel de David ----------------------------
// Liste lue sur GET /api/bugs-joues (bugs ACCEPTÉS par le contrat, refusés avec raisons) ;
// chaque bouton publie `animation` <id> (bouton catalogue). Aucun sélecteur ici (lot I1).
// Les danses (bug.danse) ont leur onglet, « Chorégraphies » ; le reste leur est commun.
// Sous chaque bug, l'avis de David (lot B2 bis) : « Garder » / « À refaire » et une note, envoyés
// par le type avis_bug (sim seulement). L'état affiché vient du REGISTRE relu, jamais du clic.
const BUG_NOTE_MAX = 120;   // bugs_joues.NOTE_MAX_CHARS (égalité gravée par test)
const AVIS_LIBELLES = { garder: "garder", a_refaire: "à refaire" };
// Noms affichés (les ids sont sans accent) ; un bug absent d'ici montre son id.
const NOMS_BUGS = { begaiement: "Bégaiement", coupure: "Coupure", court_circuit: "Court-circuit",
                    danse_reality: "Reality", danse_staying_alive: "Stayin' Alive",
                    faux_redemarrage: "Faux redémarrage", mise_a_jour: "Mise à jour",
                    tete_figee: "Tête figée", tic: "Tic" };
const avisBugs = {};        // id -> { carte, etat, note, saisie, lu }

async function lireBugs() {
  const reponse = await fetch(urlHttp("/api/bugs-joues"), { cache: "no-store" });
  if (!reponse.ok) {
    throw new Error("HTTP " + reponse.status);
  }
  return reponse.json();
}

function creerAvisBug(bug, btn) {
  const element = (balise, classe) => {
    const e = document.createElement(balise);
    e.className = classe;
    return e;
  };
  const carte = element("div", "bug-carte");
  const etat = element("span", "bug-etat");
  const note = element("textarea", "bug-note");
  note.rows = 1;
  note.maxLength = BUG_NOTE_MAX;
  note.placeholder = "note";
  const saisie = element("div", "bug-saisie");
  Object.entries({ garder: "Garder", a_refaire: "À refaire" }).forEach(([valeur, libelle]) => {
    const bouton = element("button", "bug-avis");
    bouton.type = "button";
    bouton.textContent = libelle;
    bouton.addEventListener("click", () => {
      if (!state.isWriter) {
        return;
      }
      state.attenteAck.avis_bug = bouton;
      state.dernierBouton = bouton;
      envoyer({ type: "avis_bug", id: nouvelIdEdition(), name: "bugs-joues/" + bug.id,
                avis: valeur, note: note.value.trim() });
    });
    saisie.appendChild(bouton);
  });
  [etat, note, saisie].forEach((e) => { e.dataset.config = ""; });   // rangés derrière ⚙
  [btn, etat, note, saisie].forEach((e) => carte.appendChild(e));
  avisBugs[bug.id] = { carte: carte, etat: etat, note: note, saisie: saisie, lu: undefined };
  return carte;
}

function afficherAvisBugs(inventaire) {
  if (inventaire.avis_erreur) {
    logErreur("avis sur les bugs illisibles : " + inventaire.avis_erreur);
  }
  inventaire.acceptes.forEach((bug) => {
    const vue = avisBugs[bug.id];
    const lu = JSON.stringify([bug.avis, Boolean(inventaire.avis_erreur)]);
    if (!vue || vue.lu === lu) {
      return;   // rien de neuf : une note en cours de frappe reste
    }
    vue.lu = lu;
    const vu = bug.avis ? AVIS_LIBELLES[bug.avis.valeur] : "pas encore vu";
    vue.etat.textContent = inventaire.avis_erreur ? "avis illisible" : vu;
    vue.carte.dataset.avis = bug.avis ? bug.avis.valeur : "";
    vue.note.value = bug.avis ? bug.avis.note : "";
  });
}

// Boutons : en sim seulement (hello.validation_sim), inertes en lecture seule. La note reste lisible.
function majAvisBugs() {
  $("bugs-main").hidden = state.isWriter;
  $("danses-main").hidden = state.isWriter;
  Object.values(avisBugs).forEach((vue) => {
    vue.saisie.hidden = !state.validationSim;
    vue.note.readOnly = !state.validationSim || !state.isWriter;
    Array.from(vue.saisie.children).forEach((b) => { b.disabled = !state.isWriter; });
  });
}

// Verdict de la porte sim sur un bug : avis enregistré, ou bug modifié puis rejoué (l'avis est tombé).
async function surVerdictBug(v) {
  if (v === null || typeof v !== "object" || !String(v.name).startsWith("bugs-joues/")) {
    return;
  }
  if (v.code === "erreur_ecriture" || v.code === "avis_invalide") {
    logErreur("avis sur " + v.name + " non enregistré : " + (v.detail || []).join(" ; "));
  }
  try {
    afficherAvisBugs(await lireBugs());
  } catch (e) {
    logErreur("avis sur les bugs illisibles : " + e.message);
  }
}

async function installerBugs() {
  [$("bugs-couper"), $("danses-couper")].forEach((couper) => couper.addEventListener("click", () => {
    if (state.isWriter) {
      envoyerSaisie("animation", false, couper);
      envoyerCmd("audio", "stop");   // un son qui déborde de sa séquence finie (B2a)
    }
  }));
  let inventaire;
  try {
    inventaire = await lireBugs();
  } catch (e) {
    logErreur("liste des bugs joués illisible : " + e.message);
    return;
  }
  inventaire.acceptes.forEach((bug) => {
    const btn = creerBoutonCatalogue("animation", bug.id, NOMS_BUGS[bug.id] || bug.id.replaceAll("_", " "));
    btn.title = bug.desc + " — " + bug.duree_s + " s"
        + (bug.danse ? " ; danse, en simulation seulement" : bug.apres_protocole_camera ? " ; vrai robot : après le protocole caméra" : "")
        + (bug.direction ? " ; ensuite : « " + bug.direction + " »" : "");
    btn.disabled = !state.isWriter;
    $(bug.danse ? "groupe-danses" : "groupe-bugs").appendChild(creerAvisBug(bug, btn));
  });
  afficherAvisBugs(inventaire);
  majAvisBugs();
  const refus = $("bugs-refuses");
  refus.hidden = inventaire.refuses.length === 0;
  refus.textContent = inventaire.refuses.map((r) => "refusé : " + r.chemin + " — " + r.erreurs.join(" ; ")).join("\n");
}

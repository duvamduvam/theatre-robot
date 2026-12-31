"use strict";
/*
 * Onglets du panneau de droite (27/12) : un seul sujet à la fois à côté de la scène. Un bloc
 * porte data-onglet (un ou plusieurs noms) et ne paraît que dans ces onglets ; `hidden` garde la
 * priorité (sim seulement, flux absents). Le choix est mémorisé.
 * ⚙ (28/12, demande de David) : fermé, il ne reste que Jouer, Bugs et Chorégraphies, et sous
 * ces deux-là que les gros boutons ; ouvert, tout ce qui porte data-config paraît (réglages, coulisses, technique, avis).
 * Ce qui bouge dans un onglet fermé se voit quand même : pastille « non lu » sur Jouer, et corps
 * sûr en alerte dit sous l'image. AFFICHAGE SEUL : rien ici n'envoie de commande.
 */

const CLE_ONGLET = "sceneOnglet";
const CLE_CONFIG = "sceneConfig";

function montrerConfig(ouverte) {
  document.body.classList.toggle("config-ouverte", ouverte);
  $("scene-config").setAttribute("aria-pressed", String(ouverte));
  localStorage.setItem(CLE_CONFIG, ouverte ? "1" : "");
}

function choisirOnglet(nom) {
  if (boutonOnglet(nom).hasAttribute("data-config")) {
    montrerConfig(true);   // « → voir » du corps sûr, bouton Audio du bandeau
  }
  document.querySelectorAll("#scene-onglets [role=tab]").forEach((b) => {
    const choisi = b.dataset.ongletCible === nom;
    b.setAttribute("aria-selected", String(choisi));
    if (choisi) {
      b.classList.remove("onglet-neuf");
    }
  });
  document.querySelectorAll("[data-onglet]").forEach((bloc) => {
    bloc.classList.toggle("onglet-ferme", !bloc.dataset.onglet.split(" ").includes(nom));
  });
  localStorage.setItem(CLE_ONGLET, nom);
  if (nom === "jouer") {
    $("scene-fil").scrollTop = $("scene-fil").scrollHeight;   // fermé, le fil n'a pas pu suivre
  }
}

function boutonOnglet(nom) {
  return document.querySelector('#scene-onglets button[data-onglet-cible="' + nom + '"]');
}

function suivreCorpsSur() {
  const badge = $("corps-sur-etat");
  const alerte = badge.classList.contains("badge-alerte");
  $("scene-alerte-corps").hidden = !alerte;
  $("scene-alerte-corps").textContent = alerte ? "Corps sûr : " + badge.textContent + " → voir" : "";
  boutonOnglet("reglages").classList.toggle("onglet-alerte", alerte);
  $("scene-config").classList.toggle("onglet-alerte", alerte);
}

function installerOnglets() {
  const boutons = [...document.querySelectorAll("#scene-onglets [role=tab]")];
  boutons.forEach((b) => b.addEventListener("click", () => choisirOnglet(b.dataset.ongletCible)));
  const ouverte = localStorage.getItem(CLE_CONFIG) === "1";
  montrerConfig(ouverte);
  const memorise = boutons.find((b) => b.dataset.ongletCible === localStorage.getItem(CLE_ONGLET));
  choisirOnglet(memorise && (ouverte || !memorise.hasAttribute("data-config")) ? memorise.dataset.ongletCible : "jouer");
  $("scene-config").addEventListener("click", () => {
    const ouvrir = !document.body.classList.contains("config-ouverte");
    const courant = document.querySelector("#scene-onglets [aria-selected=true]");
    montrerConfig(ouvrir);
    if (!ouvrir && courant.hasAttribute("data-config")) {
      choisirOnglet("jouer");
    }
  });

  new MutationObserver(() => {
    const jouer = boutonOnglet("jouer");
    jouer.classList.toggle("onglet-neuf", jouer.getAttribute("aria-selected") !== "true");
  }).observe($("scene-fil"), { childList: true });
  // Le badge du corps sûr est jugé par scene_corps.js : on le recopie, on ne rejuge rien.
  new MutationObserver(suivreCorpsSur).observe($("corps-sur-etat"),
    { attributes: true, attributeFilter: ["class"], childList: true });
  $("scene-alerte-corps").addEventListener("click", () => choisirOnglet("reglages"));
  // « Audio » du bandeau ouvre son détail (scene_audio.js) : montrer l'onglet où il vit.
  $("audio-bandeau").addEventListener("click", () => choisirOnglet("technique"));
}

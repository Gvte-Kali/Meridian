---
title: Simulateur libre
layout: default
nav_order: 2
permalink: /simulateur/
---

# Simulateur libre CTO / PEA

Calculez le prix de vente nécessaire pour atteindre votre objectif de bénéfice, frais compris. Aucun compte, aucune installation : les calculs restent dans votre navigateur.

<style>
.free-sim-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:1rem}
#free-sim label{display:flex;flex-direction:column;gap:.35rem;font-weight:600}
#free-sim input,#free-sim select{width:100%;box-sizing:border-box;padding:.65rem;border:1px solid #777;border-radius:6px;background:#27262b;color:#fff;font:inherit}
#free-sim small{font-weight:400;opacity:.85}
#free-sim fieldset{border:1px solid #666;border-radius:8px;padding:1rem;margin:1rem 0}
#free-sim button{margin:.25rem}
.sim-card{border:1px solid #666;border-top:4px solid #68b7ff;border-radius:8px;padding:1rem}
.sim-card strong{display:block;font-size:1.6rem;color:#91caff}
#sim-error{color:#ffb36b}
#sim-result[hidden]{display:none}
</style>

<form id="free-sim">
<fieldset><legend>Position achetée</legend>
<div class="free-sim-grid">
<label>Type de compte<select name="envelope"><option>CTO</option><option>PEA</option></select></label>
<label>Nombre de titres<input name="held" data-label="Nombre de titres" inputmode="decimal" required placeholder="0,5"></label>
<label>Prix d’acquisition moyen (€)<input name="buy" data-label="Prix d’acquisition moyen" inputmode="decimal" required placeholder="100"></label>
<label>Frais d’achat totaux (€)<input name="entry" data-label="Frais d’achat" inputmode="decimal" required value="0"></label>
<label>Cours de référence (€)<input name="quote" data-label="Cours" inputmode="decimal" placeholder="Facultatif"></label>
</div></fieldset>
<fieldset><legend>Objectif de vente</legend><div class="free-sim-grid">
<label>Quantité à vendre<input name="sold" data-label="Quantité vendue" inputmode="decimal" value="100"></label>
<label>Unité<select name="sold_unit"><option value="percent">% des titres</option><option value="titles">Titres</option></select></label>
</div><div aria-label="Quantités prédéfinies"><button class="btn" type="button" data-sim-pct="25">25 %</button><button class="btn" type="button" data-sim-pct="50">50 %</button><button class="btn" type="button" data-sim-pct="75">75 %</button><button class="btn" type="button" data-sim-pct="100">100 %</button></div>
<div class="free-sim-grid">
<label>Bénéfice souhaité après frais<input name="goal" data-label="Bénéfice" inputmode="decimal" value="0" required></label>
<label>Unité du bénéfice<select name="unit"><option value="eur">€</option><option value="percent">% du capital vendu</option></select></label>
<label>Objectif fiscal<select name="goal_tax"><option value="before">Avant impôts</option><option value="after">Après impôts</option></select></label>
</div></fieldset>
<details><summary>Paramètres avancés</summary><div class="free-sim-grid">
<label>Arrondi indicatif (€/titre)<input name="tick" data-label="Arrondi" inputmode="decimal" value="0.01" required><small>Convention de calcul, pas de marché non vérifié.</small></label>
<label>Marge de sécurité (€)<input name="margin" data-label="Marge" inputmode="decimal" value="0.50" required><small>Ajoutée au bénéfice total avant impôts.</small></label>
</div></details>
<p><button class="btn btn-primary" type="submit">Calculer</button> <button class="btn" id="sim-example" type="button">Charger un exemple</button></p>
<p id="sim-error" role="alert"></p>
</form>
<noscript>Activez JavaScript pour utiliser le simulateur.</noscript>
<section id="sim-result" hidden aria-live="polite">
<h2>Résultat de la simulation</h2>
<div class="free-sim-grid"><div class="sim-card">Prix de vente cible / titre<strong id="sim-target"></strong></div><div class="sim-card">Bénéfice net estimé<strong id="sim-net"></strong></div><div class="sim-card">Seuil de rentabilité / titre<strong id="sim-breakEven"></strong></div><div class="sim-card">Premier prix profitable / titre<strong id="sim-profitable"></strong></div></div>
<table><tbody>
<tr><th scope="row">PRU frais inclus</th><td id="sim-pru"></td></tr>
<tr><th scope="row">Coût de la fraction vendue</th><td id="sim-basis"></td></tr>
<tr><th scope="row">Titres vendus</th><td id="sim-sold"></td></tr>
<tr><th scope="row">Titres restants</th><td id="sim-remaining"></td></tr>
<tr><th scope="row">Produit brut de vente</th><td id="sim-gross"></td></tr>
<tr><th scope="row">Frais de vente</th><td id="sim-fees"></td></tr>
<tr><th scope="row">Liquidités après frais</th><td id="sim-liquid"></td></tr>
<tr><th scope="row">Bénéfice avant impôts</th><td id="sim-profit"></td></tr>
<tr><th scope="row">Impôts estimés</th><td id="sim-tax"></td></tr>
<tr><th scope="row">Rendement net</th><td id="sim-return"></td></tr>
<tr><th scope="row">Gain au cours de référence (avant impôts)</th><td id="sim-current"></td></tr>
<tr><th scope="row">Prix pour récupérer le capital initial</th><td id="sim-recover"></td></tr>
</tbody></table></section>

## Hypothèses et limites

- CTO : frais de vente de 1 € et fiscalité forfaitaire estimée à 31,4 %, selon les hypothèses du moteur Meridian.
- PEA : frais de vente limités au plus petit montant entre 1 € et 0,5 % du produit de vente ; pas d’impôt simulé lors d’une vente interne au PEA. Les retraits et leur fiscalité ne sont pas simulés.
- Calcul indicatif en euros, sans cours en direct, sans ordre automatique et sans prise en compte des situations fiscales individuelles. Les résultats peuvent présenter des écarts d’arrondi avec le moteur Python.

<script src="{{ '/assets/js/free-simulator.js' | relative_url }}" defer></script>

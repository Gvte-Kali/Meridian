import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");

const url = process.env.MERIDIAN_WEB_URL || "http://127.0.0.1:8088";
const password = process.env.MERIDIAN_TEST_PASSWORD;
const setupCode = process.env.MERIDIAN_TEST_SETUP;
assert(password && setupCode, "Use only an isolated Meridian test installation.");
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || undefined,
  headless: true,
  args: ["--no-sandbox"],
});
const ticker = "QA" + Date.now().toString().slice(-8);
const account = "meridian-smoke";
const portfolio = "Recette " + ticker;
const errors = [];
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  page.setDefaultTimeout(10000);
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(url + "/watchlist");
  await page.getByRole("heading", { name: /First-time setup|Sign in|Premier démarrage|Connexion/ }).waitFor();
  if (await page.locator('[name="code"]').count()) {
    await page.locator('select[name="language"]').selectOption("fr");
    await page.locator('form[action="/language"] button').click();
    await page.getByLabel("Code d’installation").fill(setupCode);
    await page.getByLabel("Identifiant").fill(account);
    await page.getByLabel("Mot de passe").fill(password);
    await page.getByRole("button", { name: "Créer le compte" }).click();
  }
  await page.locator('[name="username"]').fill(account);
  await page.locator('[name="password"]').fill(password);
  await page.locator('form[action="/login"] button').click();
  await page.goto(url + "/system");
  await page.locator('select[name="language"]').selectOption("fr");
  await page.locator('form[action="/language"] button').click();
  const freshBrowser = await browser.newPage();
  await freshBrowser.goto(url + "/login");
  assert.equal(await freshBrowser.locator("html").getAttribute("lang"), "fr");
  await freshBrowser.close();
  await page.goto(url + "/dashboard");
  await page.getByRole("heading", { name: "Tableau de bord" }).waitFor();

  await page.getByRole("link", { name: "Ajouter un instrument" }).click();
  await page.locator('[name="name"]').fill("Scénario de recette");
  await page.getByLabel("Ticker").fill(ticker);
  await page.getByLabel("Place (MIC)").fill("XPAR");
  await page.getByLabel("Devise", { exact: true }).last().fill("EUR");
  await page.getByLabel("Source figurant dans le CSV").fill("qa_csv");
  await page.getByLabel("J’ai vérifié la place, le symbole et la devise.").check();
  await page.getByRole("button", { name: "Ajouter à la watchlist" }).click();
  await page.getByRole("link", { name: ticker, exact: true }).waitFor();
  await page.getByLabel("Fichier CSV").setInputFiles({
    name: "recette.csv", mimeType: "text/csv", buffer: Buffer.from(
      "source,ticker,venue,currency,day,open,high,low,close,volume\n" +
      `qa_csv,${ticker},XPAR,EUR,2025-01-03,10,12,9,11,100\n` +
      `qa_csv,${ticker},XPAR,EUR,2025-01-06,11,13,10,12,110\n`),
  });
  await page.getByRole("button", { name: "Importer les cours" }).click();
  await page.getByRole("link", { name: ticker, exact: true }).click();
  await page.getByRole("heading", { name: "Scénario de recette" }).waitFor();
  await page.getByRole("link", { name: "Synthèse express" }).waitFor();
  await page.getByText("Données insuffisantes", { exact: true }).waitFor();
  await page.getByRole("link", { name: "Analyse approfondie" }).click();
  await page.getByRole("img", { name: `Clôtures enregistrées pour ${ticker}` }).waitFor();
  await page.getByRole("heading", { name: "Sources et méthodologie" }).waitFor();
  const researchLink = await page.getByRole("link", { name: "Exporter en JSON" }).getAttribute("href");
  const research = await page.request.get(url + researchLink);
  assert.equal(research.status(), 200);
  assert.equal((await research.json()).includes_position, false);
  assert.match(await page.locator("main").innerText(), /\+9,09 %/);

  await page.getByRole("link", { name: "Portefeuilles", exact: true }).click();
  await page.locator('form[action="/action/portfolio"] [name="name"]').fill(portfolio);
  await page.getByRole("button", { name: "Créer le portefeuille" }).click();
  const ordinary = page.locator('form[action="/action/operation"]');
  await ordinary.locator('select[name=portfolio]').selectOption({ label: portfolio });
  await ordinary.locator('select[name=instrument]').selectOption({ label: ticker + " · XPAR" });
  await ordinary.locator('[name="quantity"]').fill("1.5");
  await page.getByLabel("Prix unitaire ou dividende brut total").fill("10");
  await page.getByRole("button", { name: "Enregistrer l’opération" }).click();
  await page.getByRole("heading", { name: portfolio + " · PEA" }).waitFor();
  const result = page.getByRole("row").filter({ hasText: ticker }).first();
  assert.match(await result.innerText(), /18,00/);

  for (const pageName of ["compare", "providers", "automation", "reports", "system", "demo", "stock-intelligence", "intelligence-feed", "intelligence-alerts"]) {
    const response = await page.goto(url + "/" + pageName);
    assert.equal(response.status(), 200, pageName);
  }
  await page.goto(url + "/reports");
  await page.getByRole("button", { name: "Générer le rapport" }).click();
  await page.getByText("Matin ·").waitFor();
  await page.goto(url + "/portfolios");
  const opening = page.locator('form[action="/action/opening-position"]');
  await opening.locator('[name="portfolio"]').selectOption({ label: portfolio });
  await opening.locator('[name="isin"]').fill("FR0000120271");
  await opening.locator('[name="instrument"]').selectOption("");
  await opening.locator('[name="quantity"]').fill("10,25");
  await opening.locator('[name="price"]').fill("39,50");
  await opening.locator('[name="name"]').fill("Position de recette");
  await opening.locator('[name="ticker"]').fill(ticker + "O");
  await opening.locator('[name="venue"]').fill("XPAR");
  await opening.locator('[name="currency"]').fill("EUR");
  await opening.locator('[name="confirmed"]').check();
  await opening.locator('button').click();
  const holding = page.getByRole("row").filter({ hasText: "FR0000120271" }).filter({ hasText: ticker + "O" });
  assert.match(await holding.innerText(), /10\.25/);
  assert.match(await holding.innerText(), /39,50 EUR/);
  assert.match(await holding.innerText(), /404,88/);
  const instrumentId = await opening.locator("select[name=instrument] option")
    .filter({ hasText: ticker + "O" }).getAttribute("value");
  const openingPortfolioId = await opening.locator("select[name=portfolio] option")
    .filter({ hasText: portfolio }).getAttribute("value");
  const csrf = await opening.locator('input[name="csrf"]').getAttribute("value");
  const duplicate = await page.request.post(url + "/action/opening-position", { form: {
    csrf, portfolio: openingPortfolioId, instrument: instrumentId, isin: "FR0000120271",
    quantity: "10.25", price: "39.50", day: "2025-01-03",
  } });
  assert.equal(duplicate.status(), 422);
  assert.match(await duplicate.text(), /a déjà des opérations/);
  const predating = await page.request.post(url + "/action/operation", { form: {
    csrf, portfolio: openingPortfolioId, instrument: instrumentId, kind: "buy",
    quantity: "1", price: "39.50", day: "2025-01-02",
  } });
  assert.equal(predating.status(), 422);
  assert.match(await predating.text(), /antérieure à la position initiale/);

  await page.goto(url + "/portfolios");
  await page.locator('form[action="/action/portfolio"] [name="name"]').fill("CTO " + ticker);
  await page.locator('form[action="/action/portfolio"] select[name="kind"]').selectOption("CTO");
  await page.getByRole("button", { name: "Créer le portefeuille" }).click();
  await page.goto(url + "/trade-republic");
  const [header, ...entries] = readFileSync(new URL("fixtures/trade_republic_fr.csv", import.meta.url), "utf8").trimEnd().split("\n");
  const alias = "Synthese " + ticker;
  const uniqueEntries = entries.map((row,index) =>
    row.replace(/00000000-0000-4000-8000-[0-9]{12}/, `00000000-0000-4000-8000-${ticker.slice(2)}${String(index+1).padStart(4,"0")}`)
  );
  async function preview(records) {
    await page.getByLabel("Alias privé du compte").fill(alias);
    await page.locator('[name="pea_portfolio"]').selectOption({ label: portfolio + " · PEA" });
    await page.locator('[name="default_portfolio"]').selectOption({ label: "CTO " + ticker + " · CTO" });
    await page.getByLabel("CSV Trade Republic").setInputFiles({
      name: "test-tr.csv", mimeType: "text/csv", buffer: Buffer.from([header, ...records].join("\n")),
    });
    await page.getByRole("button", { name: "Prévisualiser le relevé" }).click();
    await page.getByRole("heading", { name: "Aperçu de l’import" }).waitFor();
    assert(!(await page.locator("main").innerText()).includes("PRIVATE-FAKE"));
  }
  async function validate() {
    await page.getByRole("button", { name: "Valider l’import" }).click();
    await page.goto(url + "/trade-republic?account=" + encodeURIComponent(alias));
    await page.getByRole("heading", { name: "Couverture de l’historique" }).waitFor();
  }
  await preview([uniqueEntries[0], uniqueEntries[1], uniqueEntries[3], uniqueEntries[4], uniqueEntries[5]]);
  await validate();
  assert.match(await page.locator("main").innerText(), /0\.6234567891/);
  await preview(uniqueEntries.slice(2));
  assert.match(await page.locator("main").innerText(), /3 déjà enregistrée/);
  await validate();
  assert.match(await page.locator("main").innerText(), /13\.96/);
  await preview(uniqueEntries);
  assert.match(await page.locator("main").innerText(), /10 déjà enregistrée/);
  await validate();
  const batches = page.locator(".activity").filter({ hasText: alias });
  assert.equal(await batches.count(), 3);
  page.once("dialog", dialog => dialog.accept());
  await batches.first().getByRole("button", { name: "Annuler l’import" }).click();
  await page.goto(url + "/trade-republic?account=" + encodeURIComponent(alias));
  assert.match(await page.locator("main").innerText(), /13\.96/);
  await preview([uniqueEntries[0].replace('"59.05"', '"59.06"')]);
  assert.match(await page.locator("main").innerText(), /1 conflit/);
  assert.equal(await page.getByRole("button", { name: "Valider l’import" }).count(), 0);
  page.once("dialog", dialog => dialog.accept());
  await page.locator(".activity").filter({ hasText: alias }).last().getByRole("button", { name: "Annuler l’import" }).click();
  await page.goto(url + "/trade-republic?account=" + encodeURIComponent(alias));
  assert.match(await page.locator("main").innerText(), /Acquisitions manquantes/);
  await page.goto(url + "/profitability");
  const profit = page.locator("#profitability-form");
  await profit.locator('[name="buy_price"]').fill("10");
  await profit.locator('[name="sell_price"]').fill("12");
  await profit.locator('[name="quantity"]').fill("10");
  await profit.locator('[name="buy_fixed"]').fill("1");
  await profit.locator('[name="sell_fixed"]').fill("1");
  await profit.getByRole("button", {name:"Calculer",exact:true}).click();
  await page.locator("#calc-output").getByText("18,00", {exact:true}).first().waitFor();
  await profit.locator('[name="name"]').fill("Simulation " + ticker);
  await profit.getByRole("button", {name:"Enregistrer la simulation"}).click();
  await page.getByRole("link", {name:"Simulation " + ticker}).waitFor();
  await page.goto(url + "/profiles");
  const newProfile = "Profil " + ticker;
  await page.locator('form[action="/action/profile"]').first().locator('[name="name"]').fill(newProfile);
  await page.getByRole("button", {name:"Créer un profil"}).click();
  const chooser = page.locator('form[action="/profile-selection"]');
  await chooser.locator("select").selectOption({label:newProfile});
  await chooser.locator("button").click();
  await page.goto(url + "/portfolios");
  assert.equal(await page.getByRole("heading",{name:portfolio + " · PEA"}).count(),0);
  await page.goto(url + "/profitability");
  assert.equal(await page.getByRole("link",{name:"Simulation " + ticker}).count(),0);
  await chooser.locator("select").selectOption({label:"Meridian"});
  await chooser.locator("button").click();
  await page.goto(url + "/profiles");
  const sourceTransfer = page.locator('form[action="/action/profile-archive"]');
  await sourceTransfer.locator("..").locator("summary").click();
  const transferPassword = "synthetic-transfer-password";
  await sourceTransfer.locator('[name="password"]').fill(transferPassword);
  await sourceTransfer.locator('[name="confirmation"]').fill(transferPassword);
  const transferDownload = page.waitForEvent("download");
  await sourceTransfer.locator("button").click();
  const transferFile = readFileSync(await (await transferDownload).path());
  assert.equal(transferFile.subarray(0,8).toString(), "MERIDIAN");
  const previewTransfer = page.locator('form[action="/action/profile-preview"]');
  await previewTransfer.locator("..").locator("summary").click();
  await previewTransfer.locator('[name="file"]').setInputFiles({
      name:"synthetic-profile.meridian",mimeType:"application/octet-stream",buffer:transferFile,
  });
  await previewTransfer.locator('[name="password"]').fill(transferPassword);
  await previewTransfer.locator("button").click();
  assert.equal((await page.locator('form[action="/action/profile-import"] input[name="digest"]').getAttribute("value")).length,64);

  await page.goto(url + "/backup");
  await page.locator('[name="password"]').fill("synthetic-browser-archive-password");
  await page.locator('[name="confirmation"]').fill("synthetic-browser-archive-password");
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Télécharger l’archive" }).click();
  const download = await downloadPromise;
  const encrypted = readFileSync(await download.path());
  assert.equal(encrypted.subarray(0,8).toString(), "MERIDIAN");
  assert(!encrypted.includes(Buffer.from(alias)));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(url + "/dashboard");
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await page.goto(url + "/system");
  await page.locator('select[name="language"]').selectOption("en");
  await page.getByRole("button", { name: "Enregistrer la langue" }).click();
  await page.getByRole("heading", { name: "Settings" }).waitFor();
  await page.goto(url + "/dashboard");
  await page.getByRole("heading", { name: "Dashboard" }).waitFor();
  assert.equal(await page.locator("html").getAttribute("lang"), "en");
  await page.getByRole("button", { name: "Sign out" }).click();
  await page.goto(url + "/portfolios");
  await page.getByRole("heading", { name: "Sign in" }).waitFor();
  assert.deepEqual(errors, []);
  console.log("Chromium : création du compte, import, analyse, portefeuille, pages, rapport, Trade Republic avec chevauchement et annulation, mobile et logout.");
} finally {
  await browser.close();
}

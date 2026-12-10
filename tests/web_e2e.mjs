import assert from "node:assert/strict";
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
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(url + "/watchlist");
  await page.getByRole("heading", { name: /Premier démarrage|Connexion/ }).waitFor();
  if (await page.getByLabel("Code d’installation").count()) {
    await page.getByLabel("Code d’installation").fill(setupCode);
    await page.getByLabel("Identifiant").fill(account);
    await page.getByLabel("Mot de passe").fill(password);
    await page.getByRole("button", { name: "Créer le compte" }).click();
  }
  await page.getByLabel("Identifiant").fill(account);
  await page.getByLabel("Mot de passe").fill(password);
  await page.getByRole("button", { name: "Se connecter" }).click();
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
  await page.getByRole("img", { name: `Clôtures enregistrées pour ${ticker}` }).waitFor();
  assert.match(await page.locator("main").innerText(), /\+9,09 %/);

  await page.getByRole("link", { name: "Portefeuilles", exact: true }).click();
  await page.getByLabel("Nom", { exact: true }).fill(portfolio);
  await page.getByRole("button", { name: "Créer le portefeuille" }).click();
  await page.getByLabel("Portefeuille", { exact: true }).selectOption({ label: portfolio });
  await page.getByLabel("Instrument", { exact: true }).selectOption({ label: ticker + " · XPAR" });
  await page.getByLabel("Quantité").fill("1.5");
  await page.getByLabel("Prix unitaire ou dividende brut total").fill("10");
  await page.getByRole("button", { name: "Enregistrer l’opération" }).click();
  await page.getByRole("heading", { name: portfolio + " · PEA" }).waitFor();
  const result = page.getByRole("row").filter({ hasText: ticker });
  assert.match(await result.innerText(), /18,00/);

  for (const pageName of ["compare", "providers", "automation", "reports", "system", "demo"]) {
    const response = await page.goto(url + "/" + pageName);
    assert.equal(response.status(), 200, pageName);
  }
  await page.goto(url + "/reports");
  await page.getByRole("button", { name: "Générer le rapport" }).click();
  await page.getByText("Matin ·").waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(url + "/dashboard");
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await page.getByRole("button", { name: "Se déconnecter" }).click();
  await page.goto(url + "/portfolios");
  await page.getByRole("heading", { name: "Connexion" }).waitFor();
  assert.deepEqual(errors, []);
  console.log("Chromium : création du compte, import, analyse, portefeuille, pages, rapport, mobile et logout.");
} finally {
  await browser.close();
}

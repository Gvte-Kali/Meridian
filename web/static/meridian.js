"use strict";

for (const form of document.querySelectorAll("form[data-confirm]")) {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
}

const filters = [...document.querySelectorAll("[data-watch-filters] [data-filter]")];
const rows = [...document.querySelectorAll("[data-watch] tbody tr[data-search]")];
for (const control of filters) {
  control.addEventListener("input", () => {
    for (const row of rows) {
      row.hidden = !filters.every((field) => {
        const name = field.dataset.filter;
        const expected = field.value.trim().toLocaleLowerCase(document.documentElement.lang);
        const value = row.dataset[name].toLocaleLowerCase(document.documentElement.lang);
        return !expected || (name === "search" ? value.includes(expected) : value === expected);
      });
    }
  });
}

function draw(canvas) {
  const values = JSON.parse(canvas.dataset.series).map(([day, price]) => [Date.parse(day), price]);
  if (values.length < 2) return;
  const ratio = window.devicePixelRatio || 1;
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!width || !height) return;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const xStart = 50;
  const xEnd = width - 10;
  const yStart = 12;
  const yEnd = height - 12;
  const floor = Math.min(...values.map((entry) => entry[1]));
  const ceiling = Math.max(...values.map((entry) => entry[1]));
  const padding = Math.max((ceiling - floor) * .08, ceiling * .002);
  const low = floor - padding;
  const high = ceiling + padding;
  const first = values[0][0];
  const last = values.at(-1)[0];
  const x = (day) => xStart + (day - first) / (last - first || 1) * (xEnd - xStart);
  const y = (price) => yEnd - (price - low) / (high - low) * (yEnd - yStart);
  const label = new Intl.NumberFormat(document.documentElement.lang, { maximumFractionDigits: 2, notation: "compact" });
  ctx.font = "11px system-ui";
  ctx.textBaseline = "middle";
  for (let i = 0; i <= 4; i += 1) {
    const price = low + (high - low) * i / 4;
    ctx.beginPath();
    ctx.strokeStyle = "#2a384c";
    ctx.moveTo(xStart, y(price));
    ctx.lineTo(xEnd, y(price));
    ctx.stroke();
    ctx.fillStyle = "#a9b5c8";
    ctx.fillText(label.format(price), 0, y(price));
  }
  ctx.beginPath();
  values.forEach(([day, price], index) => {
    if (index === 0) ctx.moveTo(x(day), y(price));
    else ctx.lineTo(x(day), y(price));
  });
  const border = new Path2D();
  values.forEach(([day, price], index) => {
    if (index === 0) border.moveTo(x(day), y(price));
    else border.lineTo(x(day), y(price));
  });
  ctx.lineTo(xEnd, yEnd);
  ctx.lineTo(xStart, yEnd);
  ctx.closePath();
  const fill = ctx.createLinearGradient(0, yStart, 0, yEnd);
  fill.addColorStop(0, "rgba(109,230,186,.25)");
  fill.addColorStop(1, "rgba(109,230,186,0)");
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = "#6de6ba";
  ctx.lineWidth = 2;
  ctx.stroke(border);
}
for (const chart of document.querySelectorAll("canvas[data-series]")) {
  new ResizeObserver(() => draw(chart)).observe(chart);
}

const openingForm = document.querySelector("#opening-position form");
if (openingForm) {
  const isin = openingForm.elements.namedItem("isin");
  const listing = openingForm.elements.namedItem("instrument");
  const details = openingForm.querySelector("details");
  isin.addEventListener("input", () => {
    const exact = isin.value.trim().toUpperCase();
    const matches = [...listing.options].filter((option) => option.dataset.isin === exact);
    for (const option of listing.options) {
      option.hidden = Boolean(option.value && exact && option.dataset.isin !== exact);
    }
    if (listing.selectedOptions[0]?.hidden) listing.value = "";
    if (matches.length === 1) listing.value = matches[0].value;
    details.open = !listing.value;
  });
  listing.addEventListener("change", () => {
    const option = listing.selectedOptions[0];
    if (option?.dataset.isin) isin.value = option.dataset.isin;
    details.open = !listing.value;
  });
}

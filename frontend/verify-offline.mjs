// Exercise the built application in the same DOM emulator used by unit tests.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { JSDOM } from "jsdom";
const html = await readFile("dist/Stratium.html", "utf8");
const requests = [];
const dom = new JSDOM(html, {
  url: "file:///Stratium.html",
  runScripts: "outside-only",
  pretendToBeVisual: true,
});
const { window } = dom;
const doc = window.document;
window.fetch = async (path) => {
  requests.push(path);
  throw Error("offline");
};
assert.equal(doc.querySelectorAll("script[src],link[href],img[src]").length, 0);
window.eval(doc.querySelector("script[type=module]").textContent);
async function check(expected) {
  for (let i = 0; i < 100; i++) {
    if (doc.querySelector("main")?.textContent.includes(expected)) return;
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
  throw Error("Missing " + expected);
}
await check("₹1,08,771.87");
doc.querySelector(".tour-start").click();
for (const heading of [
  "Compare the two paths",
  "Trace a purchase",
  "Replay the next open",
  "Change the rule",
  "Test each factor",
  "Check the target",
  "Report the loss",
]) {
  await check(heading);
  const next = [...doc.querySelectorAll(".tour button")].find((el) =>
    ["Next →", "Finish"].includes(el.textContent),
  );
  next.click();
}
await check("Portfolio mix");
for (const [label, expected] of [
  ["Decisions", "HDFCBANK"],
  ["Research", "10.28%"],
  ["Market replay", "746"],
  ["Performance", "Monthly returns"],
  ["Overview", "Portfolio mix"],
  ["Net Worth", "Realized net"],
  ["Allocation", "Allocation methods"],
  ["Risk Centre", "Skipped entries"],
  ["Research Lab", "Forward outcomes"],
  ["Scanner", "Closing signals"],
  ["Timeline", "Realized trades"],
  ["Factor Lab", "Equal factor weights"],
  ["Factor impact", "Excluded factor"],
  ["Challenge", "Challenge an entry"],
  ["Validation", "491 shared sessions"],
  ["Release", "Final evaluation · blocked"],
]) {
  const button = [...doc.querySelectorAll("nav button")].find(
    (el) => el.getAttribute("aria-label") === label,
  );
  if (button.closest("details")) button.closest("details").open = true;
  button.click();
  await check(expected);
}
for (const [title, expected] of [
  ["Composition", "Target allocation"],
  ["Net worth flow", "Asset classes"],
  ["Income dashboard", "₹26,117.42"],
  ["Income flow", "Monthly pace"],
  ["Overview", "Portfolio mix"],
]) {
  doc.querySelector('.frail [title="' + title + '"]').click();
  await check(expected);
}
assert.deepEqual(requests, []);
window.close();
console.log("Historical views and portfolio screens passed. No fetch requests.");

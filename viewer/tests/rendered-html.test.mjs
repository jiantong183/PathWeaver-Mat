import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

async function render() {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  const { default: worker } = await import(workerUrl.href);
  return worker.fetch(
    new Request("http://localhost/", { headers: { accept: "text/html" } }),
    { ASSETS: { fetch: async () => new Response("Not found", { status: 404 }) } },
    { waitUntil() {}, passThroughOnException() {} },
  );
}

test("renders the PathWeaver-Mat evidence workspace", async () => {
  const response = await render();
  assert.equal(response.status, 200);
  const html = await response.text();
  assert.match(html, /<title>PathWeaver-Mat 证据链工作台<\/title>/);
  assert.match(html, /当前科学问题/);
  assert.match(html, /solid_electrolyte_ion_migration/);
  assert.match(html, /可回查证据/);
  assert.match(html, /Research Gap/i);
  assert.match(html, /PDF 全文/);
  assert.doesNotMatch(html, /codex-preview|Your site is taking shape|react-loading-skeleton/i);
});

test("ships an auditable static data snapshot", async () => {
  const data = JSON.parse(await readFile(new URL("../app/data/evidence-data.json", import.meta.url), "utf8"));
  assert.equal(data.papers.length, 14);
  assert.equal(data.evidence.length, 22);
  assert.equal(data.facts.length, 19);
  assert.equal(data.gaps.length, 1);
  assert.equal(data.metrics.pdfEvidence, 6);
  assert.equal(data.profileId, "solid_electrolyte_ion_migration");
  assert.equal(data.audit.factEvidenceLinksComplete, true);
  assert.equal(data.audit.gapEvidenceLinksComplete, true);
});

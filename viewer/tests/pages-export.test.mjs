import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import test from "node:test";

const outputRoot = new URL("../dist/client/", import.meta.url);

test("exports a self-contained GitHub Pages artifact", async () => {
  const html = await readFile(new URL("index.html", outputRoot), "utf8");
  assert.match(html, /<title>PathWeaver-Mat 证据链工作台<\/title>/);
  assert.match(html, /当前科学问题/);
  assert.match(html, /Research Gap/i);
  assert.doesNotMatch(html, /SCIVERSE_TOKEN|api[_-]?key/i);
  await access(new URL(".nojekyll", outputRoot));

  const assetUrls = [
    ...html.matchAll(/(?:href|src)="([^"]*\/_next\/[^"]+)"/g),
  ].map((match) => match[1]);
  assert.ok(assetUrls.length >= 4, "expected CSS and JavaScript assets");

  for (const assetUrl of new Set(assetUrls)) {
    const relative = assetUrl.slice(assetUrl.indexOf("/_next/") + 1);
    await access(new URL(relative, outputRoot));
  }

  const clientScripts = assetUrls.filter((url) => url.endsWith(".js"));
  assert.ok(clientScripts.length >= 2, "expected hydrated client scripts");
});

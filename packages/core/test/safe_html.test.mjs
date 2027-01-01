import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, it } from "node:test";

import { cssColor, jsArg, markup, setMarkup } from "../../../web/safe_html.js";

const page = readFileSync(new URL("../../../web/index.html", import.meta.url), "utf8");
const attack = `<img src=x onerror="alert(1)">`;

describe("Web page escapes untrusted text", () => {
  it("escapes values but keeps nested markup and arrays", () => {
    const out = String(markup`<p title="${attack}">${[markup`<b>${attack}</b>`, "a & b"]}${null}</p>`);
    assert.ok(!out.includes("<img"));
    assert.ok(out.includes("<b>&lt;img"));
    assert.ok(out.endsWith("a &amp; b</p>"));
    assert.ok(!/title="[^"]*"[^>]/.test(out));
  });

  it("shows plain strings as text", () => {
    const el = { innerHTML: "" };
    setMarkup(el, attack);
    assert.ok(!el.innerHTML.includes("<"));
  });

  it("keeps handler arguments inside one string literal", () => {
    const id = `x');alert(1);('"`;
    const attr = String(markup`${jsArg(id)}`).replace(/&quot;/g, '"').replace(/&#39;/g, "'");
    assert.equal(JSON.parse(attr), id);
  });

  it("rejects colors that carry extra CSS", () => {
    for (const ok of ["#3b82f6", "red", "rgba(1, 2, 3, 0.5)"]) assert.equal(cssColor(ok), ok);
    for (const bad of ["red;position:fixed", "url(https://example.org)", undefined + ";"]) {
      assert.equal(cssColor(bad), "#64748b");
    }
  });

  it("index.html only builds HTML through the escaping helpers", () => {
    assert.doesNotMatch(page, /\.(?:innerHTML|outerHTML)\s*\+?=|insertAdjacentHTML|document\.write/);
    assert.doesNotMatch(page, /(?<!markup)`\s*<[a-z!]/i, "HTML template without the markup tag");
    assert.doesNotMatch(page, /\bon[a-z]+="[^"]*'\$\{/, "use jsArg() for handler arguments");
  });
});

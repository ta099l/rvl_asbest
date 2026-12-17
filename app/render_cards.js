// Render lab line cards with the page's own functions (app/static/index.html), outside the browser.
// Used by app/test_lab_page.py (debug mode off and on) and to make static screenshots with Details open.
//   node app/render_cards.js <view.json> <debug: on|off> [<theme: light|dark> <out.html>]
// No copy of the card code: the functions are read from index.html each time.
const fs = require("fs");
const path = require("path");
const page = fs.readFileSync(path.join(__dirname, "static", "index.html"), "utf8");

function grab(name) {                       // a top-level `function name(...)` or `const name = ...;` from the page
  const fn = page.match(new RegExp(`\\nfunction ${name}\\([\\s\\S]*?\\n}\\n`));
  if (fn) return fn[0];
  const c = page.match(new RegExp(`\\nconst ${name} = [\\s\\S]*?;\\n`));
  if (c) return c[0];
  throw new Error(`not found in index.html: ${name}`);
}

const [viewFile, debugArg, theme, out] = process.argv.slice(2);
const view = JSON.parse(fs.readFileSync(viewFile, "utf8"));
const code = ["esc", "localTime", "STATUS", "STATUS_LABEL", "FIND_SHORT", "decisionText", "prop"].map(grab).join("\n");
const render = new Function("S", "reopened", "debugMode", `${code}; return (x) => prop(x);`);
const card = render(view, new Set(), debugArg === "on");
const html = view.report.rows.map(card).join("\n");

if (!out) {                                 // for the tests: the visible text of every card, one card per line
  const text = (h) => h.replace(/<option[\s\S]*?<\/option>/g, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
  process.stdout.write(JSON.stringify(view.report.rows.map((x, i) => text(card(x)))));
} else {                                    // a static page with the page's styles and Details open
  const css = page.match(/<style>([\s\S]*?)<\/style>/)[1];
  fs.writeFileSync(out, `<!doctype html><html data-theme="${theme}"><head><meta charset="utf-8"><style>${css}
    body { padding: 24px; } .prop { max-width: 720px; }</style></head><body>${html.replace(/<details class="line-details">/g, '<details class="line-details" open>')}</body></html>`);
}

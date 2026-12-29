"""Render the public Max dependency comparison as a standalone HTML page."""
from html import escape
import re


SOURCE = "https://github.com/allenplay7/horizon-infinity"
INSTALL = f"{SOURCE}/blob/main/registry/README.md#launcher-editions"
TEST = f"{SOURCE}/blob/main/registry/max-tab.md"
REASONS = {
    "unlisted": "Project is absent from the public catalog",
    "version": "Required version is absent from the public catalog",
    "sha256": "Public archive has a different checksum",
    "kind": "Public project has a different package type",
    "game": "Public release targets a different game or API",
    "dependency": "Required dependency is incompatible with the Max pins",
}


def label(value, fallback="—"):
    return escape(str(value)) if value is not None else fallback


def edition_card(edition):
    return f"""<article class="edition">
      <h3>{label(edition["name"])}</h3>
      <p class="edition-release">{label(edition["version"], "No public release")}</p>
      <p>{label(edition["count"], "Unknown")} client packages</p>
    </article>"""


def dependency_row(entry):
    current = entry["current"]
    reason = entry["reason"]
    differs = current is not None and current != entry["required"]
    if reason:
        status = '<span class="status missing">Missing exact pin</span>'
        detail = REASONS.get(reason, "Exact public pin is unavailable")
    else:
        status = '<span class="status matched">Exact match</span>'
        detail = "Different first-listed release" if differs else ""
    key = "required" if entry["signing_key_registered"] else "none"
    key_label = "Registered owner key" if key == "required" else "—"
    kind = {"mod": "Mod", "native-mod": "Native mod"}.get(entry["kind"], "Package")
    name = label(entry.get("name") or entry["id"])
    return f"""<tr data-state="{"missing" if reason else "matched"}" data-other="{int(differs)}">
      <th scope="row">{name}<small>{label(entry["id"])}</small></th>
      <td>{kind}</td>
      <td>{label(entry["required"])}</td>
      <td>{label(current, "Unlisted")}</td>
      <td>{status}<small>{detail}</small></td>
      <td>{key_label}</td>
    </tr>"""


def spotlight(files, identifier, title):
    item = files.get(identifier)
    if item is None:
        return ""
    status = "Exact public match" if not item["reason"] else "Exact public release pending"
    return f"""<article class="spotlight">
      <h3>{title}</h3><p>{status} · {label(item["required"])}</p>
    </article>"""


def render(report):
    """Return escaped HTML from the supplied, already verified report."""
    editions = report["editions"]
    files = report["files"]
    by_id = {entry["id"]: entry for entry in files}
    public_max = next((edition for edition in editions if edition["id"] == report["id"]), {})
    missing = report["expected"] - report["matched"]
    if report["public_ready"]:
        headline = "Max 119 is available in Modpacks"
        explanation = "The full candidate and its exact package pins are in the public catalog."
    else:
        headline = "Max 119 is a private catalog test"
        explanation = "The 119-package build can be tested through Horizon Launcher with a private catalog. Check the public edition counts below before importing."
    digest = report.get("index_sha256")
    snapshot = digest if isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest) else "Unavailable"
    rows = "".join(dependency_row(entry) for entry in files)
    cards = "".join(edition_card(edition) for edition in editions)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Horizon Infinity Max public Modpacks and exact package availability.">
  <title>Max 119 registry status | Horizon Infinity</title>
  <style>{CSS}</style>
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header><nav aria-label="Site"><a href="index.html">Horizon Infinity</a><a href="atlas.html">Quest Atlas</a><a href="{SOURCE}">Source on GitHub</a></nav></header>
  <main id="main">
    <section class="hero" aria-labelledby="page-title">
      <h1 id="page-title">Max 119 registry status</h1>
      <p class="lead">{headline}</p>
      <p>{explanation}</p>
      <ul class="metrics" aria-label="Registry summary">
        <li><span>{label(public_max.get("count"), "—")}</span>Public Max client packages<small>{label(public_max.get("version"), "No public release")}</small></li>
        <li><span>{label(report["matched"])} of {label(report["expected"])}</span>Exact public pins<small>Candidate {label(report["candidate"])}</small></li>
        <li><span>{label(missing)}</span>Missing exact public pins</li>
      </ul>
    </section>
    <section aria-labelledby="editions-title">
      <div class="section-header"><h2 id="editions-title">Public Modpacks editions</h2><a href="{INSTALL}">Launcher install guide</a></div>
      <div class="grid">{cards}</div>
    </section>
    <section aria-labelledby="integration-title">
      <div class="section-header"><h2 id="integration-title">Recipe viewer and block tooltips</h2><a href="{TEST}">Max 119 test guide</a></div>
      <div class="grid">{spotlight(by_id, "jei_hzn", "JEI")}{spotlight(by_id, "jade_horizon", "Jade")}</div>
    </section>
    <section aria-labelledby="lock-title">
      <h2 id="lock-title">Candidate package pins</h2>
      <p>An exact match checks the required version and archive checksum. First-listed releases may target a different game or SDK.</p>
      <div id="filters" class="filters" hidden>
        <div><label for="query">Search packages</label><input type="search" id="query" placeholder="Name, ID or version" aria-controls="package-rows"></div>
        <div><label for="filter">Show</label><select id="filter" aria-controls="package-rows">
          <option value="all">All packages</option>
          <option value="matched">Exact public matches</option>
          <option value="missing">Missing exact pins</option>
          <option value="other">Different first-listed version</option>
        </select></div>
      </div>
      <p id="results" role="status">{len(files)} packages shown</p>
      <div class="scroll" role="region" aria-label="Candidate package pins table" tabindex="0">
        <table>
          <caption class="sr-only">Max candidate packages and their exact public registry status</caption>
          <thead><tr><th scope="col">Package</th><th scope="col">Type</th><th scope="col">Required</th><th scope="col">First listed</th><th scope="col">Registry status</th><th scope="col">Signing</th></tr></thead>
          <tbody id="package-rows">{rows}</tbody>
        </table>
      </div>
    </section>
  </main>
  <footer>Public catalog index SHA-256 <code>{snapshot}</code></footer>
  <script>{SCRIPT}</script>
</body>
</html>
"""


CSS = """
[hidden]{display:none!important}
:root{color-scheme:dark;--surface:#182638;--canvas:#111b29;--ink:#eff5ff;--muted:#b8c8dc;--line:#4b627c;--link:#8cead6}
*{box-sizing:border-box}
body{margin:0;background:var(--canvas);color:var(--ink);font:1rem/1.55 system-ui,sans-serif}
header,main,footer{width:min(100% - 2rem,72rem);margin-inline:auto}
header nav,.section-header{display:flex;align-items:baseline;justify-content:space-between;gap:.75rem;flex-wrap:wrap}
header{padding-block:1.25rem;border-bottom:1px solid var(--line)}
a{color:var(--link);text-underline-offset:.2em}
a:hover{text-decoration-thickness:2px}
:focus-visible{outline:3px solid #ffdd83;outline-offset:3px}
.skip{position:absolute;inset:1rem auto auto 1rem;z-index:1;background:var(--canvas);padding:.65rem;transform:translateY(-180%)}
.skip:focus{transform:none}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.hero{padding-block:clamp(1.5rem,5vw,4rem) 0}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(2rem,5vw,4rem);line-height:1.1;letter-spacing:-.035em}
h2{font-size:clamp(1.25rem,3vw,1.7rem);line-height:1.2}
h3{font-size:1rem}
.lead{font-size:1.25rem;color:var(--link);font-weight:650;margin-top:.85rem}
p{color:var(--muted);margin-top:.375rem}
section{margin-bottom:2.25rem}
.metrics,.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,13rem),1fr));gap:.75rem;margin:1rem 0 0;padding:0}
.metrics li,.edition,.spotlight{background:var(--surface);border:1px solid var(--line);border-radius:.75rem;padding:1rem;list-style:none}
.metrics span{display:block;font-weight:750;font-size:1.85rem;line-height:1.1;margin-bottom:.45rem}
small{display:block;color:var(--muted);font-size:.85rem;overflow-wrap:anywhere}
.edition-release{font-variant-numeric:tabular-nums;color:var(--ink)}
.filters{display:grid;grid-template-columns: minmax(0,2fr) minmax(0,1fr);gap:.75rem;margin:1.1rem 0 .6rem}
label{display:block;font-weight:650;margin-bottom:.25rem}
input,select{width:100%;min-height:2.75rem;font:inherit;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:.375rem;padding:.45rem .65rem}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:.65rem;margin-top:.6rem}
table{border-collapse:collapse;width:100%;min-width:45rem;text-align:left}
thead{background:var(--surface)}
th,td{padding:.65rem .75rem;border-bottom:1px solid var(--line);vertical-align:top}
tbody tr:last-child>*{border-bottom:0}
tbody th{width:24%}
td,th{overflow-wrap:anywhere}
.status{font-weight:650}
.matched{color:var(--link)}
.missing{color:#ffdc8e}
footer{border-top:1px solid var(--line);padding-block:1rem 2rem;color:var(--muted);font-size:.875rem}
footer code{overflow-wrap:anywhere}
@media(max-width:38rem){.filters{grid-template-columns:1fr}}
"""


SCRIPT = r"""
const query = document.getElementById("query");
const filter = document.getElementById("filter");
const results = document.getElementById("results");
const rows = [...document.querySelectorAll("#package-rows tr")];
function update() {
  const words = query.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
  let count = 0;
  for (const row of rows) {
    const text = row.textContent.toLowerCase();
    const status = filter.value;
    const shown = (status === "all" || row.dataset.state === status ||
      (status === "other" && row.dataset.other === "1")) &&
      words.every(word => text.includes(word));
    row.hidden = !shown;
    if (shown) count++;
  }
  results.textContent = count ? `${count} of ${rows.length} packages shown` : "No packages match.";
}
document.getElementById("filters").hidden = false;
query.addEventListener("input", update);
filter.addEventListener("change", update);
"""

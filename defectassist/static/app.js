"use strict";
const $ = id => document.getElementById(id);
const CLARIFY = "Needs clarification";
let current = null;

// All model text goes through textContent, so it can never run as HTML.
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function value(tag, text) {
  const node = el(tag);
  node.append(text === CLARIFY ? el("span", text, "unclear") : text);
  return node;
}
function list(tag, items) {
  const node = el(tag);
  items.forEach(item => node.append(value("li", item)));
  return node;
}
function block(title, content) {
  const node = el("div");
  node.append(el("h2", title), content);
  return node;
}
function download(name, text, type) {
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([text], {type}));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
function button(text, action) {
  const node = el("button", text);
  node.addEventListener("click", action);
  return node;
}

function render() {
  const r = current.report, root = $("report");
  root.replaceChildren(el("h2", r.title));
  const actions = el("div", undefined, "actions");
  actions.append(
    button("Export Markdown", () => download("defect-report.md", current.markdown, "text/markdown")),
    button("Export JSON", () => download("defect-report.json", JSON.stringify(r, null, 2), "application/json")));
  root.append(actions);
  r.privacy_warnings.forEach(w => root.append(el("p", w, "warning")));

  const ratings = el("div", undefined, "two");
  for (const name of ["severity", "priority"]) {
    const box = el("div", undefined, "rating");
    box.append(el("span", `Suggested ${name}: `), value("strong", r[name]), value("p", r[name + "_reason"]));
    ratings.append(box);
  }
  root.append(ratings, block("Steps to reproduce", list("ol", r.steps_to_reproduce)));

  const results = el("div", undefined, "two");
  results.append(block("Expected result", value("p", r.expected_result)),
                 block("Actual result", value("p", r.actual_result)));
  const facts = el("dl", undefined, "facts");
  for (const name of ["environment", "version", "frequency"])
    facts.append(el("dt", name[0].toUpperCase() + name.slice(1)), value("dd", r[name]));
  root.append(results, block("Context", facts));

  const gaps = el("div", undefined, "two");
  gaps.append(
    block("Missing information", r.missing_information.length ? list("ul", r.missing_information.map(m => m.question)) : el("p", "None detected")),
    block("Ambiguities", r.ambiguities.length ? list("ul", r.ambiguities) : el("p", "None detected")));
  root.append(gaps);

  const checks = el("ul", undefined, "checks");
  r.checklist.forEach(c => checks.append(el("li", (c.passed ? "✓ " : "✗ Not met: ") + c.item, c.passed ? "" : "no")));
  root.append(block(`Quality checklist: ${r.completeness.passed} of ${r.completeness.total}`, checks),
              el("p", "Measures completeness, not whether the report is correct.", "meta"));
  if (r.removed_by_guardrail.length)
    root.append(block("Removed AI text", list("ul", r.removed_by_guardrail.map(x => `${x.field.replaceAll("_", " ")}: "${x.text}" (${x.reason})`))));
  root.append(el("p", `${r.generation.model}, ${r.generation.seconds}s. AI-assisted draft: review before filing.`, "meta"));
  $("empty").hidden = true;
  root.hidden = false;
}

$("generate").addEventListener("click", async () => {
  $("generate").disabled = true;
  $("status").textContent = "Generating with the local model. This can take a minute.";
  try {
    const response = await fetch("/api/report", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({notes: $("notes").value})});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    current = data;
    render();
    $("status").textContent = "Report ready.";
  } catch (error) {
    $("status").textContent = error.message;
  } finally {
    $("generate").disabled = false;
  }
});

fetch("/api/samples").then(r => r.json()).then(samples => samples.forEach(s =>
  $("samples").append(button(s.name, () => { $("notes").value = s.notes; $("notes").focus(); }))));
fetch("/api/health").then(r => r.json()).then(h => {
  $("health").textContent = h.available ? `${h.model} ready` : `${h.model} not found. Start Ollama, then run: ollama pull ${h.model}`;
}).catch(() => { $("health").textContent = "Server unavailable"; });

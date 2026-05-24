const examples = {
  double: `## DESCRIPTION
## Setting up double integrals
## ENDDESCRIPTION

#:% name = Double Integral
#:% type = Sample
#:% subject = Multivariable Calculus
#:% categories = [double integral]
DOCUMENT();
loadMacros('PGstandard.pl', 'PGML.pl', 'parserMultiAnswer.pl', 'PGcourse.pl');
$a = random(1, 5, 1);
$b = $a + random(1, 4, 1);
$c = random(1, 5, 1);
$d = $c + random(1, 4, 1);
$f = Formula('x * y');
$V = Formula("($b^2-$a^2) * ($d^2-$c^2) / 4");
$multians = MultiAnswer($f)->with(singleResult => 1, checker => sub { return 1; });
BEGIN_PGML
Set up a double integral in rectangular coordinates for calculating the volume
of the solid under [\`f(x,y) = [$f]\`] over [\`[$a] \\leq x \\leq [$b]\`] and [\`[$c] \\leq y \\leq [$d]\`].

Volume = [_]{$V}{10}
END_PGML
ENDDOCUMENT();`,
  vector: `## DESCRIPTION
## Parametric equations: parametric curve in space
## ENDDESCRIPTION

#:% name = Vector Parametric Function
#:% type = Sample
#:% subject = parametric
DOCUMENT();
loadMacros('PGstandard.pl', 'PGML.pl', 'parserVectorUtils.pl', 'parserMultiAnswer.pl', 'PGcourse.pl');
Context('Vector2D');
$a = random(2, 5);
$Q = Point($a, $a**2);
$multians = MultiAnswer(Vector("<t,t**2>"), 0, $a)->with(singleResult => 1, checker => sub { return 1; });
BEGIN_PGML
Find a vector parametric equation for the parabola [\`y = x^2\`] from the origin
to the point [\`[$Q]\`] using [\`t\`] as a parameter.

[\`\\vec{r}(t) =\`] [_]{$multians}{10}
for [___]{$multians} [\`\\leq t \\leq\`] [___]{$multians}.
END_PGML
ENDDOCUMENT();`,
};

const input = document.getElementById("pg-input");
const convertButton = document.getElementById("btn-convert");
const clearButton = document.getElementById("btn-clear");
const exampleButton = document.getElementById("btn-example");
const copyButton = document.getElementById("btn-copy");
const tabJson = document.getElementById("btn-tab-json");
const tabPreview = document.getElementById("btn-tab-preview");
const outputJson = document.getElementById("output-json");
const outputPreview = document.getElementById("output-preview");
const notesPanel = document.getElementById("notes-panel");
const notesList = document.getElementById("notes-list");

let converted = null;
let exampleKey = "double";

document.addEventListener("DOMContentLoaded", initConverter);

function initConverter() {
  addExampleButtons();
  convertButton.addEventListener("click", convertPg);
  clearButton.addEventListener("click", clearAll);
  exampleButton.addEventListener("click", () => {
    input.value = examples[exampleKey];
    exampleKey = exampleKey === "double" ? "vector" : "double";
  });
  copyButton.addEventListener("click", copyJson);
  tabJson.addEventListener("click", () => showTab("json"));
  tabPreview.addEventListener("click", () => showTab("preview"));
}

function addExampleButtons() {
  const actions = exampleButton.parentElement;
  const doubleBtn = document.createElement("button");
  doubleBtn.className = "btn-small";
  doubleBtn.type = "button";
  doubleBtn.textContent = "Double integral";
  doubleBtn.addEventListener("click", () => { input.value = examples.double; });

  const vectorBtn = document.createElement("button");
  vectorBtn.className = "btn-small";
  vectorBtn.type = "button";
  vectorBtn.textContent = "Vector";
  vectorBtn.addEventListener("click", () => { input.value = examples.vector; });

  actions.insertBefore(doubleBtn, exampleButton);
  actions.insertBefore(vectorBtn, exampleButton);
}

async function convertPg() {
  const pgCode = input.value.trim();
  if (!pgCode) {
    renderError("Paste PG code or load an example first.");
    return;
  }

  convertButton.classList.add("loading");
  convertButton.disabled = true;
  document.getElementById("convert-label").textContent = "Converting...";

  try {
    converted = await fetchJson("/api/convert", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pg_code: pgCode }),
    });
    renderJson(converted);
    renderPreview(converted);
    renderNotes(converted);
    copyButton.style.display = "inline-block";
    showTab("json");
  } catch (error) {
    renderError(error.message);
  } finally {
    convertButton.classList.remove("loading");
    convertButton.disabled = false;
    document.getElementById("convert-label").textContent = "Convert to JSON ->";
  }
}

function renderJson(data) {
  outputJson.innerHTML = `<pre>${syntaxHighlight(JSON.stringify(data, null, 2))}</pre>`;
}

function renderPreview(data) {
  outputPreview.innerHTML = `
    <article class="problem-card preview-card">
      <div class="problem-card-header">
        <div class="problem-chips">
          <span class="chip chip-course">${escapeHtml(data.course)}</span>
          <span class="chip chip-topic">${escapeHtml(data.topic)}</span>
          <span class="chip chip-${escapeHtml(data.difficulty)}">${escapeHtml(data.difficulty)}</span>
          ${data.requires_manual_review ? `<span class="chip chip-medium">manual review</span>` : ""}
        </div>
      </div>
      <div class="problem-question">${formatText(data.template || "No question text detected.")}</div>
      <div class="problem-pg-note">${escapeHtml(data.pg_source || "uploaded.pg")}</div>
      <div class="answer-section">
        <span class="answer-prefix">${escapeHtml(data.answer_prefix || "Answer =")}</span>
        <input class="answer-input" disabled placeholder="${escapeHtml(data.answer_sympy || data.answer_formula || "manual review")}">
      </div>
    </article>`;
  typesetMath();
}

function renderNotes(data) {
  const notes = data.conversion_notes || [];
  notesPanel.style.display = "block";
  notesList.innerHTML = [
    data.requires_manual_review ? "Warning: This conversion requires manual review before adding it to the live bank." : "OK: No manual review flag was set.",
    ...notes,
  ].map((note) => `<div class="note-item ${note.toLowerCase().includes("warning") ? "warn" : ""}">${escapeHtml(note)}</div>`).join("");
}

function clearAll() {
  input.value = "";
  converted = null;
  copyButton.style.display = "none";
  notesPanel.style.display = "none";
  outputJson.innerHTML = `<div class="output-placeholder"><div class="placeholder-icon">{ }</div><p>Converted JSON will appear here</p></div>`;
  outputPreview.innerHTML = `<div class="preview-placeholder"><p>Rendered problem preview will appear here after conversion.</p></div>`;
  showTab("json");
}

async function copyJson() {
  if (!converted) return;
  await navigator.clipboard.writeText(JSON.stringify(converted, null, 2));
  copyButton.textContent = "Copied";
  setTimeout(() => { copyButton.textContent = "Copy JSON"; }, 1200);
}

function showTab(tab) {
  outputJson.style.display = tab === "json" ? "block" : "none";
  outputPreview.style.display = tab === "preview" ? "block" : "none";
  tabJson.classList.toggle("active", tab === "json");
  tabPreview.classList.toggle("active", tab === "preview");
}

function renderError(message) {
  outputJson.innerHTML = `<div class="feedback-box wrong"><span class="feedback-icon">!</span><span>${escapeHtml(message)}</span></div>`;
  showTab("json");
}

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed: ${response.status}`);
  return data;
}

function syntaxHighlight(json) {
  return escapeHtml(json).replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, (match) => {
    let cls = "json-num";
    if (/^"/.test(match)) cls = /:$/.test(match) ? "json-key" : "json-str";
    else if (/true|false/.test(match)) cls = "json-bool";
    else if (/null/.test(match)) cls = "json-null";
    return `<span class="${cls}">${match}</span>`;
  });
}

function formatText(value) {
  return escapeHtml(value || "").replace(/\n/g, "<br>");
}

function escapeHtml(value) {
  return String(value || "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

function typesetMath() {
  if (window.MathJax?.typesetPromise) window.MathJax.typesetPromise();
}

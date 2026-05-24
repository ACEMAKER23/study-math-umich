const state = {
  courses: {},
  problems: [],
  current: null,
  selectedCourse: "",
  selectedTopic: "",
  hintIndex: 0,
  stats: { correct: 0, attempts: 0, streak: 0 },
};

const $ = (id) => document.getElementById(id);

document.addEventListener("DOMContentLoaded", init);

async function init() {
  await loadCourses();
  const params = new URLSearchParams(window.location.search);
  const problemId = params.get("problem");
  const course = params.get("course");

  renderCourses();

  if (problemId) {
    const all = await fetchJson("/api/problems");
    const selected = all.find((p) => p.id === problemId);
    if (selected) {
      state.selectedCourse = selected.course;
      state.selectedTopic = selected.topic;
      renderCourses();
      renderTopics();
      await loadProblems();
      await loadProblem(problemId);
      return;
    }
  }

  if (course && state.courses[course]) {
    state.selectedCourse = course;
    renderCourses();
    renderTopics();
    await loadProblems();
  }
}

async function loadCourses() {
  state.courses = await fetchJson("/api/courses");
}

async function loadProblems() {
  if (!state.selectedCourse) return;
  const params = new URLSearchParams({ course: state.selectedCourse });
  if (state.selectedTopic) params.set("topic", state.selectedTopic);
  state.problems = await fetchJson(`/api/problems?${params.toString()}`);

  if (!state.problems.length) {
    $("problem-area").innerHTML = `<div class="welcome-state"><h2>No problems found</h2><p>Choose another topic from the sidebar.</p></div>`;
    return;
  }

  await loadProblem(state.problems[0].id);
}

async function loadProblem(problemId, seed = randomSeed()) {
  const problem = await fetchJson(`/api/problem/${encodeURIComponent(problemId)}?seed=${seed}`);
  state.current = problem;
  state.hintIndex = 0;
  renderProblem();
}

function renderCourses() {
  const list = $("course-list");
  list.innerHTML = "";
  Object.keys(state.courses).forEach((course, index) => {
    const btn = document.createElement("button");
    btn.className = `filter-btn ${course === state.selectedCourse ? "active" : ""}`;
    btn.innerHTML = `<span class="filter-dot ${["dot-navy", "dot-maize", "dot-green"][index % 3]}"></span><span>${escapeHtml(courseLabel(course))}</span>`;
    btn.addEventListener("click", async () => {
      state.selectedCourse = course;
      state.selectedTopic = "";
      renderCourses();
      renderTopics();
      await loadProblems();
    });
    list.appendChild(btn);
  });
}

function renderTopics() {
  const section = $("topic-section");
  const list = $("topic-list");
  list.innerHTML = "";
  if (!state.selectedCourse) {
    section.style.display = "none";
    return;
  }
  section.style.display = "block";

  const allBtn = document.createElement("button");
  allBtn.className = `filter-btn ${state.selectedTopic === "" ? "active" : ""}`;
  allBtn.textContent = "All topics";
  allBtn.addEventListener("click", async () => {
    state.selectedTopic = "";
    renderTopics();
    await loadProblems();
  });
  list.appendChild(allBtn);

  state.courses[state.selectedCourse].forEach((topic) => {
    const btn = document.createElement("button");
    btn.className = `filter-btn ${topic === state.selectedTopic ? "active" : ""}`;
    btn.textContent = topic;
    btn.addEventListener("click", async () => {
      state.selectedTopic = topic;
      renderTopics();
      await loadProblems();
    });
    list.appendChild(btn);
  });
}

function renderProblem() {
  const p = state.current;
  $("problem-area").innerHTML = `
    <article class="problem-card">
      <div class="problem-card-header">
        <div class="problem-chips">
          <span class="chip chip-course">${escapeHtml(p.course)}</span>
          <span class="chip chip-topic">${escapeHtml(p.topic)}</span>
          <span class="chip chip-${escapeHtml(p.difficulty)}">${escapeHtml(p.difficulty)}</span>
          <span class="chip chip-pg">seed ${p.seed}</span>
        </div>
        <div class="problem-actions">
          <button class="btn-new-version" id="btn-new-version" type="button">New version</button>
        </div>
      </div>
      <div class="problem-question">${formatText(p.question)}</div>
      <div class="problem-pg-note">${escapeHtml(p.pg_source || "Problem source unavailable")}</div>
      <label class="source-toggle"><input type="checkbox" id="toggle-source"> Show original PG source</label>
      <pre class="pg-source" id="pg-source" hidden>${escapeHtml(p.pg_raw || "")}</pre>
      <section class="answer-section">
        <div class="answer-label-row">Enter your answer.</div>
        <div class="answer-input-row">
          <span class="answer-prefix">${escapeHtml(p.answer_prefix || "Answer =")}</span>
          <input id="answer-input" class="answer-input" autocomplete="off" spellcheck="false">
          <button id="btn-check" class="btn-check" type="button">Check</button>
          <button id="btn-hint" class="btn-hint" type="button">Hint</button>
        </div>
        <div id="feedback-area"></div>
        <div id="hint-area"></div>
      </section>
      <button id="btn-next" class="btn-next" type="button">Next problem</button>
    </article>`;

  $("btn-check").addEventListener("click", checkAnswer);
  $("answer-input").addEventListener("keydown", (event) => {
    if (event.key === "Enter") checkAnswer();
  });
  $("btn-hint").addEventListener("click", showHint);
  $("btn-next").addEventListener("click", nextProblem);
  $("btn-new-version").addEventListener("click", () => loadProblem(p.id));
  $("toggle-source").addEventListener("change", (event) => {
    $("pg-source").hidden = !event.target.checked;
  });
  typesetMath();
}

async function checkAnswer() {
  const input = $("answer-input");
  const answer = input.value.trim();
  if (!answer) {
    renderFeedback(false, "Enter an answer before checking.");
    return;
  }

  const result = await fetchJson("/api/check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      problem_id: state.current.id,
      seed: state.current.seed,
      answer,
    }),
  });

  state.stats.attempts += 1;
  if (result.correct) {
    state.stats.correct += 1;
    state.stats.streak += 1;
    input.classList.add("correct-input");
    input.classList.remove("wrong-input");
  } else {
    state.stats.streak = 0;
    input.classList.add("wrong-input");
    input.classList.remove("correct-input");
  }
  updateStats();
  renderFeedback(result.correct, `${result.feedback} Correct answer: ${result.correct_answer}`);
}

function renderFeedback(correct, message) {
  $("feedback-area").innerHTML = `
    <div class="feedback-box ${correct ? "correct" : "wrong"}">
      <span class="feedback-icon">${correct ? "OK" : "!"}</span>
      <span>${escapeHtml(message)}</span>
    </div>`;
  typesetMath();
}

function showHint() {
  const hints = state.current.hints || [];
  if (!hints.length) {
    $("hint-area").innerHTML = `<div class="hint-box"><div class="hint-title">Hint</div>No hints are available for this problem.</div>`;
    return;
  }
  const hint = hints[Math.min(state.hintIndex, hints.length - 1)];
  state.hintIndex = Math.min(state.hintIndex + 1, hints.length);
  $("hint-area").innerHTML = `<div class="hint-box"><div class="hint-title">Hint ${state.hintIndex} of ${hints.length}</div>${formatText(hint)}</div>`;
  typesetMath();
}

async function nextProblem() {
  if (!state.problems.length) return;
  const index = state.problems.findIndex((p) => p.id === state.current.id);
  const next = state.problems[(index + 1) % state.problems.length];
  await loadProblem(next.id);
}

function updateStats() {
  $("stat-correct").textContent = state.stats.correct;
  $("stat-attempts").textContent = state.stats.attempts;
  $("stat-streak").textContent = state.stats.streak;
  $("stat-pct").textContent = state.stats.attempts ? `${Math.round((state.stats.correct / state.stats.attempts) * 100)}%` : "-";
}

function courseLabel(course) {
  const names = { "Math 105": "Math 105 - Pre-Calculus", "Math 115": "Math 115 - Calculus I", "Math 215": "Math 215 - Calculus III" };
  return names[course] || course;
}

function randomSeed() {
  return Math.floor(Math.random() * 99999) + 1;
}

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed: ${response.status}`);
  return data;
}

function formatText(value) {
  return escapeHtml(value || "").replace(/\n/g, "<br>");
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

function typesetMath() {
  if (window.MathJax?.typesetPromise) window.MathJax.typesetPromise();
}

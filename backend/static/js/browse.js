let allProblems = [];
let courses = {};
const renderedQuestions = new Map();

const courseSelect = document.getElementById("filter-course");
const topicSelect = document.getElementById("filter-topic");
const difficultySelect = document.getElementById("filter-difficulty");
const grid = document.getElementById("problem-grid");

document.addEventListener("DOMContentLoaded", initBrowse);

async function initBrowse() {
  [courses, allProblems] = await Promise.all([fetchJson("/api/courses"), fetchJson("/api/problems")]);
  await loadRenderedQuestions();
  populateCourses();
  populateTopics();
  renderProblems();

  courseSelect.addEventListener("change", () => {
    populateTopics();
    renderProblems();
  });
  topicSelect.addEventListener("change", renderProblems);
  difficultySelect.addEventListener("change", renderProblems);
}

async function loadRenderedQuestions() {
  const rendered = await Promise.all(allProblems.map(async (problem) => {
    const seed = stableSeed(problem.id);
    const instance = await fetchJson(`/api/problem/${encodeURIComponent(problem.id)}?seed=${seed}`);
    return [problem.id, instance.question];
  }));
  rendered.forEach(([id, question]) => renderedQuestions.set(id, question));
}

function populateCourses() {
  Object.keys(courses).forEach((course) => {
    const option = document.createElement("option");
    option.value = course;
    option.textContent = courseLabel(course);
    courseSelect.appendChild(option);
  });
}

function populateTopics() {
  const selectedCourse = courseSelect.value;
  topicSelect.innerHTML = `<option value="">All topics</option>`;
  const topics = selectedCourse
    ? courses[selectedCourse] || []
    : Array.from(new Set(allProblems.map((p) => p.topic))).sort();
  topics.forEach((topic) => {
    const option = document.createElement("option");
    option.value = topic;
    option.textContent = topic;
    topicSelect.appendChild(option);
  });
}

function renderProblems() {
  const selectedCourse = courseSelect.value;
  const selectedTopic = topicSelect.value;
  const selectedDifficulty = difficultySelect.value;
  const filtered = allProblems.filter((p) => {
    if (selectedCourse && p.course !== selectedCourse) return false;
    if (selectedTopic && p.topic !== selectedTopic) return false;
    if (selectedDifficulty && p.difficulty !== selectedDifficulty) return false;
    return true;
  });

  if (!filtered.length) {
    grid.innerHTML = `<div class="loading-state">No problems match these filters.</div>`;
    return;
  }

  grid.innerHTML = filtered.map((p) => `
    <article class="problem-tile">
      <div class="tile-header">
        <span class="chip chip-course">${escapeHtml(p.course)}</span>
        <span class="chip chip-topic">${escapeHtml(p.topic)}</span>
        <span class="chip chip-${escapeHtml(p.difficulty)}">${escapeHtml(p.difficulty)}</span>
      </div>
      <div class="tile-question">${formatText(renderedQuestions.get(p.id) || p.preview)}</div>
      <div class="tile-footer">
        <span class="tile-source">${escapeHtml(p.pg_source || p.id)}</span>
        <a class="tile-action" href="/practice?problem=${encodeURIComponent(p.id)}">Practice</a>
      </div>
    </article>`).join("");
  typesetMath();
}

async function fetchJson(url) {
  const response = await fetch(url);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed: ${response.status}`);
  return data;
}

function courseLabel(course) {
  const names = { "Math 105": "Math 105 - Pre-Calculus", "Math 115": "Math 115 - Calculus I", "Math 215": "Math 215 - Calculus III" };
  return names[course] || course;
}

function stableSeed(value) {
  let hash = 0;
  for (let i = 0; i < value.length; i += 1) {
    hash = (hash * 31 + value.charCodeAt(i)) % 99991;
  }
  return hash + 1;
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

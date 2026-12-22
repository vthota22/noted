const state = { notes: [], filter: "all", query: "", sort: "rank", rank: 3, color: "butter", editingId: null, deletingId: null };
const rankDescriptions = { 1: "Just a little spark", 2: "On the back burner", 3: "Worth remembering", 4: "Keep it close", 5: "Front & center" };
const elements = {
  form: document.querySelector("#note-form"), title: document.querySelector("#note-title"), content: document.querySelector("#note-content"),
  rank: document.querySelector("#note-rank"), color: document.querySelector("#note-color"), rankDescription: document.querySelector("#rank-description"),
  grid: document.querySelector("#notes-grid"), loading: document.querySelector("#loading-state"), empty: document.querySelector("#empty-state"),
  count: document.querySelector("#note-count"), search: document.querySelector("#note-search"), sort: document.querySelector("#note-sort"),
  formHeading: document.querySelector("#form-heading"), submitLabel: document.querySelector("#submit-label"), cancelEdit: document.querySelector("#cancel-edit"),
  error: document.querySelector("#form-error"), template: document.querySelector("#note-template"), toast: document.querySelector("#toast"),
  dialog: document.querySelector("#delete-dialog"), confirmDelete: document.querySelector("#confirm-delete"),
};
let searchTimer;
let toastTimer;
let loadSequence = 0;

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.error || "Something went wrong. Please try again.");
  return payload;
}

async function loadNotes() {
  const sequence = ++loadSequence;
  const params = new URLSearchParams({ sort: state.sort });
  if (state.query) params.set("q", state.query);
  if (state.filter !== "all") params.set("rank", state.filter);
  try {
    const payload = await api(`/api/notes?${params}`);
    if (sequence !== loadSequence) return;
    state.notes = payload.notes;
    renderNotes();
  } catch (error) {
    if (sequence !== loadSequence) return;
    elements.loading.hidden = true;
    elements.grid.hidden = true;
    showEmpty("Notes are taking a moment.", "Refresh the page to try loading them again.", "Try again", () => window.location.reload());
    showToast(error.message, true);
  }
}

function renderNotes() {
  elements.loading.hidden = true;
  elements.grid.replaceChildren();
  elements.count.textContent = `${state.notes.length} ${state.notes.length === 1 ? "note" : "notes"}`;
  const isFiltered = Boolean(state.query || state.filter !== "all");
  if (!state.notes.length) {
    elements.grid.hidden = true;
    if (isFiltered) showEmpty("No notes found.", "Try a different search or clear your filters.", "Clear filters", clearFilters);
    else showEmpty("A fresh page. All yours.", "Your first note is only a thought away.", "Write your first note", focusComposer);
    return;
  }
  elements.empty.hidden = true;
  elements.grid.hidden = false;
  for (const note of state.notes) {
    const card = elements.template.content.firstElementChild.cloneNode(true);
    card.classList.add(note.color);
    card.dataset.id = note.id;
    card.querySelector(".card-rank").textContent = `Rank ${note.rank} / 5`;
    card.querySelector(".card-title").textContent = note.title;
    card.querySelector(".card-content").textContent = note.content;
    card.querySelector(".card-date").textContent = formatDate(note.updated_at);
    card.querySelector(".card-rank-label").textContent = rankDescriptions[note.rank];
    card.querySelector(".edit-note").setAttribute("aria-label", `Edit ${note.title}`);
    card.querySelector(".delete-note").setAttribute("aria-label", `Delete ${note.title}`);
    card.querySelector(".edit-note").addEventListener("click", () => editNote(note));
    card.querySelector(".delete-note").addEventListener("click", () => requestDelete(note.id));
    elements.grid.append(card);
  }
}

function showEmpty(title, copy, action, handler) {
  document.querySelector("#empty-title").textContent = title;
  document.querySelector("#empty-copy").textContent = copy;
  const button = document.querySelector("#empty-action");
  button.firstChild.textContent = `${action} `;
  button.replaceWith(button.cloneNode(true));
  document.querySelector("#empty-action").addEventListener("click", handler);
  elements.empty.hidden = false;
}

function formatDate(value) {
  const date = new Date(value);
  const now = new Date();
  const sameYear = date.getFullYear() === now.getFullYear();
  const formatted = new Intl.DateTimeFormat("en", { month: "short", day: "numeric", ...(sameYear ? {} : { year: "numeric" }) }).format(date);
  return date.toDateString() === now.toDateString() ? `Updated today` : `Updated ${formatted}`;
}

function chooseRank(rank) {
  state.rank = rank;
  elements.rank.value = rank;
  elements.rankDescription.textContent = rankDescriptions[rank];
  document.querySelectorAll("[data-rank]").forEach((button) => {
    const selected = Number(button.dataset.rank) === rank;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", selected);
  });
}

function chooseColor(color) {
  state.color = color;
  elements.color.value = color;
  document.querySelectorAll("[data-color]").forEach((button) => {
    const selected = button.dataset.color === color;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", selected);
  });
}

function resetForm() {
  state.editingId = null;
  elements.form.reset();
  elements.formHeading.innerHTML = '<span class="little-star">✳</span> What\'s on your mind?';
  elements.submitLabel.textContent = "Add note";
  elements.cancelEdit.hidden = true;
  elements.error.hidden = true;
  chooseRank(3);
  chooseColor("butter");
}

function editNote(note) {
  state.editingId = note.id;
  elements.title.value = note.title;
  elements.content.value = note.content;
  chooseRank(note.rank);
  chooseColor(note.color);
  elements.formHeading.innerHTML = '<span class="little-star">✳</span> Give your thought a little polish.';
  elements.submitLabel.textContent = "Save changes";
  elements.cancelEdit.hidden = false;
  elements.error.hidden = true;
  elements.form.scrollIntoView({ behavior: "smooth", block: "center" });
  window.setTimeout(() => elements.title.focus(), 400);
}

function focusComposer() {
  elements.form.scrollIntoView({ behavior: "smooth", block: "center" });
  window.setTimeout(() => elements.title.focus(), 400);
}

elements.form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const title = elements.title.value.trim();
  const content = elements.content.value.trim();
  if (!title || !content) {
    elements.error.textContent = !title ? "Give your note a title first." : "Add a little detail to your note.";
    elements.error.hidden = false;
    return;
  }
  const submit = elements.form.querySelector("button[type=submit]");
  submit.disabled = true;
  elements.submitLabel.textContent = state.editingId ? "Saving…" : "Adding…";
  elements.error.hidden = true;
  const isEditing = state.editingId !== null;
  try {
    await api(isEditing ? `/api/notes/${state.editingId}` : "/api/notes", {
      method: isEditing ? "PATCH" : "POST",
      body: JSON.stringify({ title, content, rank: state.rank, color: state.color }),
    });
    resetForm();
    await loadNotes();
    showToast(isEditing ? "Your note has been updated." : "One more good thought, safely noted.");
  } catch (error) {
    elements.error.textContent = error.message;
    elements.error.hidden = false;
  } finally {
    submit.disabled = false;
    elements.submitLabel.textContent = state.editingId ? "Save changes" : "Add note";
  }
});

function requestDelete(noteId) {
  state.deletingId = noteId;
  elements.dialog.showModal();
}

elements.dialog.addEventListener("close", async () => {
  if (elements.dialog.returnValue !== "confirm" || state.deletingId === null) return;
  const noteId = state.deletingId;
  state.deletingId = null;
  try {
    await api(`/api/notes/${noteId}`, { method: "DELETE" });
    if (state.editingId === noteId) resetForm();
    await loadNotes();
    showToast("Note deleted. A little more room to think.");
  } catch (error) {
    showToast(error.message, true);
  }
});

function clearFilters() {
  state.filter = "all";
  state.query = "";
  elements.search.value = "";
  document.querySelectorAll("[data-filter]").forEach((button) => {
    const active = button.dataset.filter === "all";
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", active);
  });
  loadNotes();
}

document.querySelectorAll("[data-rank]").forEach((button) => button.addEventListener("click", () => chooseRank(Number(button.dataset.rank))));
document.querySelectorAll("[data-color]").forEach((button) => button.addEventListener("click", () => chooseColor(button.dataset.color)));
document.querySelectorAll("[data-filter]").forEach((button) => button.addEventListener("click", () => {
  state.filter = button.dataset.filter;
  document.querySelectorAll("[data-filter]").forEach((filterButton) => {
    const active = filterButton === button;
    filterButton.classList.toggle("active", active);
    filterButton.setAttribute("aria-pressed", active);
  });
  loadNotes();
}));
elements.search.addEventListener("input", () => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(() => { state.query = elements.search.value.trim(); loadNotes(); }, 250);
});
elements.sort.addEventListener("change", () => { state.sort = elements.sort.value; loadNotes(); });
elements.cancelEdit.addEventListener("click", resetForm);

function showToast(message, isError = false) {
  window.clearTimeout(toastTimer);
  elements.toast.textContent = message;
  elements.toast.classList.toggle("error", isError);
  elements.toast.classList.add("visible");
  toastTimer = window.setTimeout(() => elements.toast.classList.remove("visible"), 4000);
}

loadNotes();

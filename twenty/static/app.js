import { request } from "./common.js";

const find = (id) => document.getElementById(id);
const form = find("move");
const input = find("text");
let game;
let busy = false;

function render(view) {
  game = view;
  find("game").hidden = !game;
  if (!game) return;
  find("category").textContent = game.category;
  find("count").textContent = `${game.used} / ${game.max} moves used`;
  find("progress").max = game.max;
  find("progress").value = game.used;
  const hangman = find("hangman");
  const partsVisible = Math.min(6, Math.floor(game.used / 3));
  hangman.dataset.status = game.status;

  hangman.querySelectorAll(".hangman-part").forEach((part, index) => {
    part.classList.toggle("visible", index < partsVisible);
  });
  form.hidden = game.status !== "playing";
  find("hint").hidden = !game.hint_ready;
  const result = find("result");
  result.hidden = game.status === "playing";
  result.textContent = result.hidden ? "" :
    `${game.status === "won" ? "You won!" : "Game over."} The secret was ${game.answer}.`;
  const entries = game.history.map((entry) => {
    const row = document.createElement("li");
    row.textContent = entry.text ? `${entry.text} → ${entry.reply}` : entry.reply;
    return row;
  });
  find("history").replaceChildren(...entries);
}

async function update(action, clearInput = false) {
  if (busy) return;
  busy = true;
  const controls = [...document.querySelectorAll("button, input")];
  controls.forEach((control) => { control.disabled = true; });
  const error = find("error");
  error.hidden = true;
  try {
    render(await action());
    if (clearInput) input.value = "";
  } catch (failure) {
    error.textContent = failure.message;
    error.hidden = false;
  } finally {
    busy = false;
    controls.forEach((control) => { control.disabled = false; });
    if (game?.status === "playing") input.focus();
  }
}

find("new").addEventListener("click", () => update(() => request("/games", "POST"), true));
find("hint").addEventListener("click", () => update(() => request(`/games/${game.id}/hint`, "POST")));
form.addEventListener("submit", (event) => {
  event.preventDefault();
  const action = event.submitter?.value || "ask";
  update(() => request(`/games/${game.id}/${action}`, "POST", { text: input.value }), true);
});

update(() => request("/games/latest"));

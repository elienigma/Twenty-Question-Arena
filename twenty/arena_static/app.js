const element = (id) => document.getElementById(id);
const battle = element("battle");
const effects = element("effects");
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
let player = null;
let round = null;
let registering = false;
let busy = false;
let effectsTimer;

async function api(path, data) {
  const options = data === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  };
  const response = await fetch(`/api${path}`, options);
  const body = await response.json();
  if (!response.ok) {
    const error = new Error(typeof body.detail === "string" ? body.detail : "Check the form fields and try again.");
    error.status = response.status;
    throw error;
  }
  return body;
}

async function run(task) {
  if (busy) return;
  busy = true;
  const controls = Array.from(document.querySelectorAll("button, input")).filter((control) => !control.closest("dialog"));
  controls.forEach((control) => { control.disabled = true; });
  const error = element("error");
  error.hidden = true;
  try {
    await task();
  } catch (failure) {
    if (failure.status === 401 && player) showGate();
    if (failure.status === 428) await openSetup();
    error.textContent = failure.message;
    error.hidden = false;
  } finally {
    controls.forEach((control) => { control.disabled = false; });
    busy = false;
  }
}

function authMode(createAccount) {
  registering = createAccount;
  element("auth-title").textContent = registering ? "Create an account" : "Sign in";
  element("auth-submit").textContent = registering ? "Create account" : "Sign in";
  element("toggle-auth").textContent = registering ? "Back to sign in" : "Create an account";
  element("register-help").hidden = !registering;
  element("register-email").hidden = !registering;
  const password = element("auth-password");
  password.minLength = registering ? 12 : 1;
  password.autocomplete = registering ? "new-password" : "current-password";
  password.value = "";
}

function showGate() {
  player = null;
  round = null;
  clearEffects();
  element("dashboard").hidden = true;
  element("logout").hidden = true;
  element("gate").hidden = false;
  element("auth").reset();
  element("move").reset();
  element("rename").reset();
  element("password").reset();
  element("account-message").textContent = "";
  authMode(false);
}

function showPlayer(view) {
  player = view;
  element("username").textContent = view.username;
  element("player-id").textContent = view.player_id;
  element("gate").hidden = true;
  element("dashboard").hidden = false;
  element("logout").hidden = false;
}

async function loadLeaderboard() {
  const rankings = await api("/leaderboard");
  const rows = rankings.map((entry) => {
    const row = document.createElement("li");
    const name = document.createElement("span");
    const score = document.createElement("strong");
    name.textContent = entry.username;
    score.textContent = entry.best_score;
    row.append(name, score);
    return row;
  });
  if (!rows.length) {
    const empty = document.createElement("li");
    empty.textContent = "No winning scores yet.";
    rows.push(empty);
  }
  element("leaderboard").replaceChildren(...rows);
}

function clearEffects() {
  clearTimeout(effectsTimer);
  effects.replaceChildren();
}

function celebrate() {
  if (reducedMotion.matches) return;
  const colors = ["#ff858f", "#8ff6de", "#ffd280", "#c3a0ff"];
  for (let index = 0; index < 64; index += 1) {
    const particle = document.createElement("span");
    const burst = Math.floor(index / 16);
    const angle = (index % 16) * Math.PI / 8;
    const distance = 42 + (index % 5) * 11;
    particle.className = "spark";
    particle.style.setProperty("--left", `${23 + (burst % 3) * 25}%`);
    particle.style.setProperty("--top", `${30 + (burst % 2) * 19}%`);
    particle.style.setProperty("--dx", `${Math.cos(angle) * distance}px`);
    particle.style.setProperty("--dy", `${Math.sin(angle) * distance}px`);
    particle.style.setProperty("--color", colors[(index + burst) % colors.length]);
    particle.style.setProperty("--delay", `${0.65 + burst * 0.52}s`);
    effects.append(particle);
  }
  for (let index = 0; index < 7; index += 1) {
    const balloon = document.createElement("span");
    balloon.className = "balloon";
    balloon.style.setProperty("--left", `${11 + index * 13}%`);
    balloon.style.setProperty("--color", colors[index % colors.length]);
    balloon.style.setProperty("--delay", `${0.65 + index * 0.22}s`);
    effects.append(balloon);
  }
  effectsTimer = setTimeout(clearEffects, 6200);
}

function render(view, action) {
  const previous = round;
  round = view;
  const hit = action === "guess" && view.hits > (previous?.hits ?? 0);
  const won = action === "guess" && view.status === "won";
  battle.dataset.action = "";
  if (hit || won) {
    void battle.offsetWidth;
    battle.dataset.action = won ? "victory" : "hit";
  }
  battle.dataset.status = view?.status || "waiting";
  element("round").hidden = !view;
  element("start").hidden = view?.status === "playing";
  element("start").textContent = view ? "New duel" : "Start duel";
  const message = element("battle-message");
  if (!view) {
    message.textContent = "Start a duel to get your category.";
    return;
  }
  element("category").textContent = view.category;
  element("count").textContent = `${view.used} / ${view.max} moves`;
  element("hits").textContent = `Hits taken: ${view.hits}`;
  element("progress").max = view.max;
  element("progress").value = view.used;
  element("move").hidden = view.status !== "playing";
  element("hint").hidden = !view.hint_ready;
  if (view.status === "won") {
    message.textContent = `Victory! It was ${view.answer}. Score: ${view.score}.`;
  } else if (view.status === "lost") {
    message.textContent = `Defeat. The secret was ${view.answer}.`;
  } else if (hit) {
    message.textContent = "Wrong guess. Your fighter took a hit!";
  } else {
    message.textContent = view.history.at(-1)?.reply || "Ask a question or take a guess.";
  }
  const rows = view.history.map((entry) => {
    const row = document.createElement("li");
    row.textContent = entry.text ? `${entry.text} → ${entry.reply}` : entry.reply;
    return row;
  });
  element("history").replaceChildren(...rows);
  if (won) celebrate();
}

async function resume(view) {
  showPlayer(view);
  render(await api("/round"));
  await loadLeaderboard();
}

element("toggle-auth").addEventListener("click", () => authMode(!registering));
element("auth").addEventListener("submit", (event) => {
  event.preventDefault();
  const fields = Object.fromEntries(new FormData(event.currentTarget));
  run(async () => {
    const view = await api(registering ? "/register" : "/login", fields);
    element("auth").reset();
    await resume(view);
  });
});

element("logout").addEventListener("click", () => run(async () => {
  await api("/logout", {});
  showGate();
}));

element("start").addEventListener("click", () => run(async () => {
  clearEffects();
  render(await api("/round", {}));
}));

function submitMove(action, text) {
  return run(async () => {
    const view = await api(`/round/${round.id}/move`, { action, text });
    render(view, action);
    if (text) element("move").reset();
    if (view.status === "won") await loadLeaderboard();
  });
}

element("move").addEventListener("submit", (event) => {
  event.preventDefault();
  submitMove(event.submitter?.value || "ask", element("text").value);
});

element("hint").addEventListener("click", () => submitMove("hint", ""));

element("rename").addEventListener("submit", (event) => {
  event.preventDefault();
  run(async () => {
    showPlayer(await api("/account/username", { username: element("rename").elements.username.value }));
    element("rename").reset();
    element("account-message").textContent = "Username saved.";
    await loadLeaderboard();
  });
});

element("password").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  run(async () => {
    await api("/account/password", {
      current_password: form.elements.current_password.value,
      new_password: form.elements.new_password.value,
    });
    form.reset();
    element("account-message").textContent = "Password changed. Other sessions were signed out.";
  });
});

const setupDialog = element("setup-dialog");
const setupForm = element("setup-form");
let setupTicket = "";
let setupStatus;

function enableSave(enabled) {
  element("save-key").disabled = !enabled;
  element("skip-email").disabled = !enabled;
}

async function openSetup() {
  setupStatus = await api("/setup/status");
  setupForm.reset();
  setupForm.elements.model.value = setupStatus.model;
  setupForm.elements.key.placeholder = setupStatus.has_key ? `••••${setupStatus.last_four}` : "";
  setupTicket = "";
  enableSave(false);
  element("close-setup").hidden = setupStatus.required;
  element("setup-status").textContent = "";
  if (!setupDialog.open) setupDialog.showModal();
}

setupDialog.addEventListener("cancel", (event) => {
  if (setupStatus.required) event.preventDefault();
});
element("setup-button").onclick = () => run(openSetup);
element("close-setup").onclick = () => setupDialog.close();
setupForm.addEventListener("input", (event) => {
  if (["key", "model"].includes(event.target.name)) {
    setupTicket = "";
    enableSave(false);
  }
});

function keyFields() {
  return { key: setupForm.elements.key.value, model: setupForm.elements.model.value };
}

function mailFields() {
  const fields = setupForm.elements;
  return { address: fields.address.value, password: fields.mailPassword.value,
    host: fields.host.value, port: Number(fields.port.value), security: fields.security.value };
}

async function setupAction(button, action) {
  button.disabled = true;
  const status = element("setup-status");
  status.textContent = "Working…";
  try {
    await action(status);
  } catch (failure) {
    status.textContent = failure.message;
  } finally {
    button.disabled = false;
  }
}

element("test-key").onclick = (event) => setupAction(event.currentTarget, async (status) => {
  const submitted = keyFields();
  enableSave(false);
  setupTicket = "";
  const result = await api("/setup/test-key", submitted);
  if (submitted.key !== keyFields().key || submitted.model !== keyFields().model) return;
  setupTicket = result.ticket;
  enableSave(true);
  status.textContent = "Key verified.";
});

element("test-email").onclick = (event) => setupAction(event.currentTarget, async (status) => {
  await api("/setup/test-email", mailFields());
  status.textContent = "Test email sent.";
});

async function saveSetup(button, skipEmail) {
  await setupAction(button, async () => {
    const mail = mailFields();
    await api("/setup/save", { ...keyFields(), ticket: setupTicket,
      mail: mail.address || mail.password ? mail : null, skip_email: skipEmail });
    setupForm.reset();
    setupTicket = "";
    setupDialog.close();
    await initialize();
  });
}
setupForm.addEventListener("submit", (event) => {
  event.preventDefault();
  if (setupTicket) saveSetup(element("save-key"), false);
});
element("skip-email").onclick = (event) => {
  if (setupTicket) saveSetup(event.currentTarget, true);
};

element("forgot").onclick = () => run(async () => {
  const username = element("auth").elements.username.value;
  if (!username) {
    element("forgot-status").textContent = "Enter your username first.";
    return;
  }
  await api("/forgot", { username });
  element("forgot-status").textContent = "If this account has an email, a reset link will be sent.";
});

element("account-email").addEventListener("submit", (event) => {
  event.preventDefault();
  const email = event.currentTarget.elements.email.value;
  run(async () => {
    await api("/account/email", { email });
    element("account-message").textContent = email ? "Account email saved." : "Account email removed.";
  });
});

const resetToken = new URLSearchParams(location.hash.slice(1)).get("reset");
element("reset-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = element("reset-status");
  try {
    await api("/reset", { token: resetToken, password: event.currentTarget.elements.password.value });
    history.replaceState({}, "", location.pathname);
    element("reset-dialog").close();
    showGate();
    element("forgot-status").textContent = "Password updated. Sign in with your new password.";
  } catch (failure) {
    status.textContent = failure.message;
  }
});

async function initialize() {
  setupStatus = await api("/setup/status");
  element("forgot").hidden = !setupStatus.email_enabled;
  element("forgot-status").textContent = setupStatus.email_enabled ? "" : "Password reset is off. Add an email in Settings.";
  if (setupStatus.required) {
    showGate();
    await openSetup();
    return;
  }
  if (resetToken) {
    showGate();
    element("reset-dialog").showModal();
    return;
  }
  try {
    await resume(await api("/me"));
  } catch (error) {
    if (error.status !== 401) throw error;
    showGate();
  }
}

run(initialize);

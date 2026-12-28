"use strict";
let meta, me = null, conversation = null;

// ---------- comptes ----------
function remembered() {
  try { return JSON.parse(localStorage.getItem("accounts")) || []; } catch { return []; }
}
function remember(name, remove) {
  try {
    const list = remembered().filter((n) => n !== name);
    if (!remove) list.unshift(name);
    localStorage.setItem("accounts", JSON.stringify(list.slice(0, 5)));
  } catch { /* stockage indisponible */ }
}
function signedIn(user, justCreated = false) {
  me = user; conversation = null; remember(user.username);
  if (justCreated) toast("Compte créé : bienvenue " + user.username + " !");
  $("nav").hidden = false;
  $("who").replaceChildren(
    h("strong", {}, me.username),
    h("button", { onclick: () => signOut() }, "Changer de compte"));
  show("chat");
}
async function signOut() {
  await api("logout", "POST", {}); me = null; conversation = null; authScreen();
}
function authScreen(tab = "login", prefill = "") {
  $("nav").hidden = true; $("who").replaceChildren();
  const tabs = h("div", { class: "tabs", role: "tablist" },
    h("button", { role: "tab", class: tab === "login" ? "on" : "", onclick: () => authScreen("login") }, "Se connecter"),
    h("button", { role: "tab", class: tab === "register" ? "on" : "", onclick: () => authScreen("register") }, "Créer un compte"));
  const name = h("input", { placeholder: "Nom d'utilisateur", value: prefill, autocomplete: "username", required: true, maxlength: 30 });
  const pass = h("input", { placeholder: "Mot de passe", type: "password", required: true });
  const error = h("div", { class: "bad", role: "alert", hidden: true });
  const fail = (text) => { error.textContent = text; error.hidden = false; };
  let form;
  if (tab === "login") {
    pass.autocomplete = "current-password";
    const known = remembered();
    form = h("form", { onsubmit: async (e) => {
      e.preventDefault(); error.hidden = true;
      try { signedIn(await api("login", "POST", { username: name.value, password: pass.value })); }
      catch (err) { fail(err.message); }
    } },
      h("h2", {}, "Bon retour"),
      h("p", { class: "muted" }, "Reprenez vos conversations et vos recommandations."),
      known.length ? h("div", {}, h("div", { class: "muted" }, "Comptes utilisés sur cet appareil"),
        h("div", { class: "row" }, known.map((n) => h("button", { type: "button", onclick: () => { name.value = n; pass.focus(); } }, n)))) : null,
      name, pass, error,
      h("button", { class: "primary wide" }, "Se connecter"),
      h("p", { class: "muted center" }, "Pas encore de compte ? ", h("a", { href: "#", onclick: (e) => { e.preventDefault(); authScreen("register", name.value); } }, "Créer un compte")));
    if (prefill) setTimeout(() => pass.focus());
  } else {
    pass.autocomplete = "new-password"; pass.placeholder = "Mot de passe (6 caractères minimum)";
    const again = h("input", { placeholder: "Confirmer le mot de passe", type: "password", autocomplete: "new-password", required: true });
    const level = levelSelect("");
    const interests = chips([]);
    form = h("form", { onsubmit: async (e) => {
      e.preventDefault(); error.hidden = true;
      if (pass.value.length < 6) return fail("Le mot de passe doit contenir au moins 6 caractères.");
      if (pass.value !== again.value) return fail("Les deux mots de passe ne sont pas identiques.");
      try { signedIn(await api("register", "POST", { username: name.value, password: pass.value, level: level.value, interests: interests.values() }), true); }
      catch (err) { fail(err.message); }
    } },
      h("h2", {}, "Créer votre compte"),
      h("p", { class: "muted" }, "Gratuit, sans e-mail. Votre profil sert à mieux vous recommander des cours dès la première question."),
      name, pass, again,
      h("label", {}, "Votre niveau (facultatif)", level),
      h("details", {}, h("summary", {}, "Vos centres d'intérêt (facultatif)"), interests),
      error,
      h("button", { class: "primary wide" }, "Créer mon compte"),
      h("p", { class: "muted center" }, "Déjà inscrit ? ", h("a", { href: "#", onclick: (e) => { e.preventDefault(); authScreen("login", name.value); } }, "Se connecter")));
  }
  $("main").replaceChildren(h("div", { class: "landing" },
    h("section", { class: "hero" },
      h("h1", {}, "Trouvez vos prochains cours du MIT en quelques échanges"),
      h("p", {}, `Une conversation, pas un formulaire : parlez avec vos mots, l'assistant en déduit vos préférences et choisit lui-même la question la plus utile parmi ${meta.courses} cours.`),
      h("ol", {}, h("li", {}, "Décrivez ce que vous cherchez (intérêts, niveau, objectifs)."),
        h("li", {}, "Répondez librement : chaque réponse oriente la question suivante."),
        h("li", {}, "Recevez 5 cours, chacun expliqué."))),
    h("div", { class: "card auth " + tab }, tabs, form)));
}

// ---------- assistant ----------
function courseCard(c, rank) {
  return h("div", { class: "course" },
    h("strong", {}, `${rank}. ${c.id} · ${c.name}`),
    h("div", { class: "muted" }, [c.level === "G" ? "Graduate" : "Undergraduate", c.terms.join(", "),
      c.hours ? c.hours + " h/semaine" : null, c.rating ? "note " + c.rating + "/7" : null].filter(Boolean).join(" · ")),
    c.matches.length ? h("div", { class: "ok" }, "Pourquoi ce cours : " + c.matches.join(", ")) : null,
    c.conflicts.length ? h("div", { class: "bad" }, "Moins adapté sur : " + c.conflicts.join(", ")) : null,
    h("details", {}, h("summary", {}, "Description"), h("p", {}, c.description),
      c.prereqs ? h("p", { class: "muted" }, "Prérequis : " + c.prereqs) : null));
}
async function newConversation() {
  conversation = await api("conversations", "POST", {});
  drawChat();
}
async function send(payload) {
  document.querySelectorAll("#main button").forEach((b) => (b.disabled = true));
  try { conversation = await api(`conversations/${conversation.id}/message`, "POST", payload); }
  finally { drawChat(); }
}
function understoodPanel(state) {
  const items = state.understood || [];
  return h("aside", { class: "card side" }, h("h3", {}, "Ce que j'ai compris"),
    items.length ? h("ul", { class: "tags" }, items.map((u) =>
      h("li", { class: u.value === "no" ? "neg" : "pos" }, (u.value === "no" ? "Pas : " : "") + u.text + (u.weight < 0.7 ? " (plutôt)" : ""))))
      : h("p", { class: "muted" }, "Rien pour l'instant. Parlez-moi de vous : je note ici ce que je retiens, et ma prochaine question en tient compte."));
}
function drawChat() {
  if (!conversation) {
    return $("main").replaceChildren(h("div", { class: "card welcome" },
      h("h2", {}, "Trouvez vos prochains cours"),
      h("p", {}, `Décrivez ce que vous aimez, répondez avec vos propres mots et recevez 5 cours choisis parmi ${meta.courses} cours du MIT.`),
      h("button", { class: "primary", onclick: newConversation }, "Commencer")));
  }
  const { state } = conversation;
  const messages = h("div", { class: "messages" }, state.messages.map((m) =>
    h("div", { class: "msg " + (m.role === "user" ? "user" : "") + (m.courses ? " wide" : "") },
      m.text, m.why ? h("div", { class: "why" }, m.why) : null, m.courses ? m.courses.map((c, i) => courseCard(c, i + 1)) : null)));
  const input = h("input", { placeholder: state.describing ? "Ex. : je suis en licence, j'aime la robotique, je veux un cours avec des projets…"
    : state.pending ? "Répondez avec vos mots…" : "Votre message…", style: "flex:1", maxlength: 500, autocomplete: "off" });
  const suggest = !state.describing && state.pending && state.suggestions?.length
    ? h("div", { class: "suggest" }, h("span", { class: "muted" }, "Idées de réponse :"), state.suggestions.map((t) =>
        h("button", { type: "button", onclick: () => { input.value = t; input.focus(); } }, t))) : null;
  let actions = [];
  if (state.describing) actions = [h("button", { onclick: () => send({ action: "skip_description" }) }, "Passer aux questions")];
  else if (state.pending) actions = [h("button", { onclick: () => send({ text: "peu importe" }) }, "Pas de préférence"),
    h("button", { onclick: () => send({ action: "recommend" }) }, "Voir mes recommandations")];
  else if (state.can_refine) actions = [h("button", { onclick: () => send({ action: "refine" }) }, "Affiner avec une question de plus")];
  $("main").replaceChildren(h("div", { class: "grid chatgrid" }, h("div", { class: "card chat" },
    h("div", { class: "row" }, h("strong", { style: "flex:1" }, "Votre assistant"), h("button", { onclick: newConversation }, "Nouvelle conversation")),
    messages, suggest, h("div", { class: "row" }, actions),
    h("form", { class: "row", onsubmit: (e) => { e.preventDefault(); if (input.value.trim()) send({ text: input.value }); } },
      input, h("button", { class: "primary" }, "Envoyer"))), understoodPanel(state)));
  messages.scrollTop = messages.scrollHeight;
  const last = messages.lastElementChild;
  if (last?.classList.contains("wide")) messages.scrollTop = last.offsetTop - messages.offsetTop;
  if (!state.done) input.focus();
}

// ---------- profil ----------
function chips(selected = []) {
  const box = h("div", { class: "chips" }, meta.questions.filter((q) => q.kind === "topic").map((q) =>
    h("label", {}, h("input", { type: "checkbox", value: q.id, checked: selected.includes(q.id) }), q.label.replace(/^(l'|le |la |les )/, ""))));
  box.values = () => [...box.querySelectorAll("input:checked")].map((i) => i.value);
  return box;
}
const levelSelect = (value) => h("select", {}, [["", "Indifférent"], ["U", "Undergraduate (licence)"], ["G", "Graduate (master / doctorat)"]]
  .map(([v, l]) => h("option", { value: v, selected: v === value }, l)));

function profileView() {
  const p = me.profile, interests = chips(p.interests), skills = chips(p.skills), level = levelSelect(p.level);
  const goals = h("textarea", { rows: 3, maxlength: 500, placeholder: "Ex. : build machine learning systems for healthcare (en anglais de préférence)" }, p.goals || "");
  $("main").replaceChildren(h("div", { class: "card" }, h("h2", {}, "Mon profil"),
    h("p", { class: "muted" }, "Ces informations orientent vos prochaines recommandations."),
    h("h3", {}, "Intérêts"), interests, h("h3", {}, "Compétences acquises"), skills,
    h("div", { class: "row" }, h("label", {}, "Niveau", level)),
    h("label", {}, "Objectifs (de préférence en anglais, la langue des cours)", goals),
    h("div", { class: "row" }, h("button", { class: "primary", onclick: async () => {
      me.profile = await api("profile", "PUT", { interests: interests.values(), skills: skills.values(), level: level.value, goals: goals.value });
      conversation = null; toast("Profil enregistré");
    } }, "Enregistrer"),
    h("button", { onclick: async () => {
      if (!confirm("Supprimer définitivement ce compte et ses données ?")) return;
      await api("account", "DELETE", {}); remember(me.username, true); me = null; conversation = null; authScreen();
    } }, "Supprimer mon compte"))));
}

async function historyView() {
  const list = await api("conversations");
  $("main").replaceChildren(h("div", { class: "card" }, h("h2", {}, "Historique"),
    list.length ? null : h("p", { class: "muted" }, "Aucune conversation."),
    list.map((c) => h("div", { class: "course row" },
      h("div", { style: "flex:1" }, h("strong", {}, c.title), h("div", { class: "muted" },
        `${c.created} UTC · ${c.questions} question(s) · ${c.done ? "terminée" : "en cours"}`)),
      h("button", { onclick: async () => { conversation = await api("conversations/" + c.id); show("chat"); } }, "Ouvrir"),
      h("button", { onclick: async () => { await api("conversations/" + c.id, "DELETE", {}); if (conversation?.id === c.id) conversation = null; historyView(); } }, "Supprimer")))));
}

function show(name) {
  document.querySelectorAll("#nav button").forEach((b) => b.classList.toggle("on", b.dataset.view === name));
  ({ chat: drawChat, profile: profileView, history: historyView })[name]();
}
(async () => {
  meta = await (await fetch("/api/meta")).json();
  $("nav").addEventListener("click", (e) => e.target.dataset.view && show(e.target.dataset.view));
  const res = await fetch("/api/me");
  if (res.ok) signedIn(await res.json()); else authScreen();
})();

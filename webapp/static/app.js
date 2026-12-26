"use strict";
// Aucune donnée n'est insérée avec innerHTML : tout passe par des nœuds texte (pas d'injection HTML).
let meta, me = null, conversation = null, view = "chat";
const $ = (id) => document.getElementById(id);

function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.flat(Infinity).filter((c) => c != null && c !== false));
  return node;
}
function toast(text) {
  $("toast").textContent = text; $("toast").hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => ($("toast").hidden = true), 4000);
}
async function api(path, method = "GET", data) {
  const res = await fetch("/api/" + path, {
    method, headers: data ? { "Content-Type": "application/json" } : {},
    body: data ? JSON.stringify(data) : undefined,
  });
  const out = await res.json().catch(() => ({}));
  if (!res.ok) { toast(out.error || "Erreur " + res.status); throw new Error(out.error); }
  return out;
}
const pct = (x) => (100 * x).toFixed(x < 0.1 ? 1 : 0) + " %";
const ANSWER = { yes: "oui", no: "non", skip: "peu importe" };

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
function signedIn(user) {
  me = user; conversation = null; remember(user.username);
  $("nav").hidden = false;
  $("who").replaceChildren(
    h("span", { class: "muted" }, meta.llm.label), h("strong", {}, me.username),
    h("button", { onclick: () => signOut() }, "Changer de compte"));
  show("chat");
}
async function signOut() {
  await api("logout", "POST", {}); me = null; conversation = null; authScreen();
}
function authScreen(prefill = "") {
  $("nav").hidden = true; $("who").replaceChildren();
  const name = h("input", { placeholder: "Nom d'utilisateur", value: prefill, autocomplete: "username" });
  const pass = h("input", { placeholder: "Mot de passe (6 caractères min.)", type: "password", autocomplete: "current-password" });
  const send = async (route) => signedIn(await api(route, "POST", { username: name.value, password: pass.value }));
  $("main").replaceChildren(h("div", { class: "card auth" },
    h("h2", {}, "Connexion"),
    remembered().length ? h("div", { class: "row" }, remembered().map((n) =>
      h("button", { onclick: () => { name.value = n; pass.focus(); } }, n))) : null,
    h("form", { onsubmit: (e) => { e.preventDefault(); send("login"); } }, name, pass,
      h("div", { class: "row" }, h("button", { class: "primary" }, "Se connecter"),
        h("button", { type: "button", onclick: () => send("register") }, "Créer un compte")))));
}

// ---------- assistant ----------
function courseCard(c, rank) {
  return h("div", { class: "course" },
    h("strong", {}, `${rank}. ${c.id} · ${c.name}`),
    h("div", { class: "muted" }, [c.level === "G" ? "Graduate" : "Undergraduate", c.terms.join(", "),
      c.hours ? c.hours + " h/semaine" : null, c.rating ? "note " + c.rating + "/7" : null,
      "probabilité " + pct(c.probability)].filter(Boolean).join(" · ")),
    c.matches.length ? h("div", { class: "ok" }, "✓ Correspond : " + c.matches.join(", ")) : null,
    c.conflicts.length ? h("div", { class: "bad" }, "✗ Écarts : " + c.conflicts.join(", ")) : null,
    h("details", {}, h("summary", {}, "Description"), h("p", {}, c.description),
      c.prereqs ? h("p", { class: "muted" }, "Prérequis : " + c.prereqs) : null));
}
async function newConversation(options) {
  conversation = await api("conversations", "POST", options);
  drawChat();
}
async function send(payload) {
  document.querySelectorAll("#main button").forEach((b) => (b.disabled = true));
  try { conversation = await api(`conversations/${conversation.id}/message`, "POST", payload); }
  finally { drawChat(); }
}
function drawChat() {
  const strategy = h("select", {}, Object.entries(meta.strategies).map(([k, v]) =>
    h("option", { value: k, selected: k === (conversation?.state.strategy || "eig") }, v)));
  const max = h("input", { type: "number", min: 1, max: 30, value: conversation ? conversation.state.max_questions : 10 });
  const tau = h("input", { type: "number", min: 0.05, max: 1.01, step: 0.05, value: conversation ? conversation.state.threshold : 0.6 });
  const controls = h("div", { class: "card row" },
    h("label", {}, "Stratégie", strategy), h("label", {}, "Questions max.", max), h("label", {}, "Seuil d'arrêt (masse top-5)", tau),
    h("button", { class: "primary", onclick: () => newConversation({ strategy: strategy.value, max_questions: +max.value, threshold: +tau.value }) }, "Nouvelle conversation"));
  if (!conversation) return $("main").replaceChildren(controls);

  const { state, inspect } = conversation;
  const messages = h("div", { class: "messages" }, state.messages.map((m) =>
    h("div", { class: "msg " + (m.role === "user" ? "user" : "") + (m.courses ? " wide" : "") },
      m.text, m.courses ? m.courses.map((c, i) => courseCard(c, i + 1)) : null)));
  const input = h("input", { placeholder: "Votre réponse ou votre besoin…", style: "flex:1", maxlength: 500 });
  const chat = h("div", { class: "card" }, messages,
    h("div", { class: "row" }, state.pending
      ? [["Oui", "oui"], ["Non", "non"], ["Peu importe", "peu importe"]].map(([l, t]) => h("button", { onclick: () => send({ text: t }) }, l)).concat(
        h("button", { onclick: () => send({ action: "recommend" }) }, "Recommander maintenant"))
      : h("button", { onclick: () => send({ action: "more" }) }, "D'autres questions")),
    h("form", { class: "row", onsubmit: (e) => { e.preventDefault(); if (input.value.trim()) send({ text: input.value }); } },
      input, h("button", { class: "primary" }, "Envoyer")));
  const behind = h("aside", { class: "card" },
    h("h3", {}, "Dans les coulisses"),
    h("p", { class: "muted" }, `Questions : ${inspect.questions} · entropie : ${inspect.entropy.toFixed(2)} bits · masse top-5 : ${pct(inspect.top5_mass)}`),
    inspect.candidates.length ? [h("strong", {}, "Questions candidates"),
      inspect.candidates.map((c) => h("div", { class: "muted" }, `${c.label} : score ${c.score.toFixed(4)}, P(oui) ${pct(c.p_yes)}`))] : null,
    h("p", {}, h("strong", {}, "Classement actuel")),
    inspect.top.map((t) => h("div", {}, h("div", { class: "muted" }, `${t.id} ${t.name} (${pct(t.p)})`),
      h("div", { class: "bar" }, h("i", { style: `width:${100 * t.p / (inspect.top[0].p || 1)}%` })))));
  $("main").replaceChildren(controls, h("div", { class: "grid" }, chat, behind));
  messages.scrollTop = messages.scrollHeight;
  const last = messages.lastElementChild;
  if (last?.classList.contains("wide")) messages.scrollTop = last.offsetTop - messages.offsetTop;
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
    h("p", { class: "muted" }, "Le profil fixe les probabilités de départ (démarrage à froid). Il s'applique aux nouvelles conversations."),
    h("h3", {}, "Intérêts"), interests, h("h3", {}, "Compétences acquises"), skills,
    h("div", { class: "row" }, h("label", {}, "Niveau", level)),
    h("label", {}, "Objectifs (comparés aux descriptions par similarité TF-IDF)", goals),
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
        `${c.created} UTC · ${c.strategy} · ${c.questions} question(s) · ${c.done ? "terminée" : "en cours"}`)),
      h("button", { onclick: async () => { conversation = await api("conversations/" + c.id); show("chat"); } }, "Ouvrir"),
      h("button", { onclick: async () => { await api("conversations/" + c.id, "DELETE", {}); if (conversation?.id === c.id) conversation = null; historyView(); } }, "Supprimer")))));
}

// ---------- simulation et évaluation ----------
function paramInputs() {
  const make = (label, value, step) => { const i = h("input", { type: "number", value, step, min: 0 }); return [h("label", {}, label, i), i]; };
  const fields = { seed: make("Graine", 42, 1), max_questions: make("Questions max.", 10, 1), threshold: make("Seuil d'arrêt", 0.6, 0.05),
    noise: make("Bruit (réponse inversée)", 0.05, 0.01), skip: make("« Je ne sais pas »", 0.05, 0.01) };
  return { row: h("div", { class: "row" }, Object.values(fields).map((f) => f[0])),
    values: () => Object.fromEntries(Object.entries(fields).map(([k, f]) => [k, +f[1].value])) };
}
function table(head, rows) {
  return h("div", { class: "scroll" }, h("table", {}, h("tr", {}, head.map((x) => h("th", {}, x))),
    rows.map((r) => h("tr", {}, r.map((x) => h("td", {}, String(x)))))));
}
async function simView() {
  const list = await api("sim-profiles");
  const name = h("input", { placeholder: "Nom du faux utilisateur", maxlength: 40 });
  const interests = chips(), skills = chips(), level = levelSelect("");
  const prefs = meta.questions.map((q) => {
    const s = h("select", { "data-id": q.id }, [["", "—"], ["yes", "oui"], ["no", "non"], ["skip", "ne sait pas"]].map(([v, l]) => h("option", { value: v }, l)));
    return [h("label", {}, q.label, s), s];
  });
  let target = "";
  const chosen = h("span", { class: "muted" }, "Automatique (déduit des préférences)");
  const results = h("div", {});
  const found = h("div", { class: "row" });
  const search = h("input", { placeholder: "Chercher un cours cible (titre ou numéro)", oninput: async () => {
    if (search.value.length < 2) return;
    const hits = await api("courses?q=" + encodeURIComponent(search.value));
    found.replaceChildren(...hits.slice(0, 6).map((c) => h("button", { type: "button", onclick: () => {
      target = c.id; chosen.textContent = `${c.id} · ${c.name}`; found.replaceChildren(); } }, `${c.id} ${c.name}`)));
  } });
  const params = paramInputs();
  async function runProfile(p) {
    results.replaceChildren(h("p", {}, "Simulation en cours…"));
    const runs = await api(`sim-profiles/${p.id}/run`, "POST", params.values());
    results.replaceChildren(h("div", { class: "card" }, h("h3", {}, `${p.name} : cible ${runs[0].target} · ${runs[0].target_name}`),
      table(["Stratégie", "Questions", "Rang de la cible", "Hit@5", "NDCG@5"], runs.map((r) =>
        [meta.strategies[r.strategy], r.questions, r.rank, r.hit5, r.ndcg5.toFixed(3)])),
      runs.map((r) => h("details", {}, h("summary", {}, "Dialogue · " + meta.strategies[r.strategy]),
        table(["Question", "Réponse", "Rang", "Entropie"], r.transcript.map((t) => [t.question, ANSWER[t.answer], t.rank, t.entropy])),
        h("p", { class: "muted" }, "Top 5 : " + r.top5.map((c) => `${c.id} ${c.name}`).join(" | "))))));
  }
  $("main").replaceChildren(
    h("div", { class: "card" }, h("h2", {}, "Profils simulés"), params.row,
      list.length ? null : h("p", { class: "muted" }, "Créez un premier faux utilisateur ci-dessous."),
      list.map((p) => h("div", { class: "course row" }, h("strong", { style: "flex:1" }, p.name),
        h("button", { class: "primary", onclick: () => runProfile(p) }, "Comparer les 4 stratégies"),
        h("button", { onclick: async () => { await api("sim-profiles/" + p.id, "DELETE", {}); simView(); } }, "Supprimer")))),
    results,
    h("div", { class: "card" }, h("h3", {}, "Nouveau faux utilisateur"), name,
      h("h4", {}, "Intérêts déclarés"), interests, h("h4", {}, "Compétences"), skills,
      h("div", { class: "row" }, h("label", {}, "Niveau", level)),
      h("details", {}, h("summary", {}, "Ses réponses aux questions (facultatif)"),
        h("p", { class: "muted" }, "Sans réponse définie (—), elle est déduite du cours cible."), h("div", { class: "row" }, prefs.map((x) => x[0]))),
      h("h4", {}, "Cours cible"), search, found, chosen,
      h("div", { class: "row" }, h("button", { class: "primary", onclick: async () => {
        await api("sim-profiles", "POST", { name: name.value, interests: interests.values(), skills: skills.values(), level: level.value, target,
          preferences: Object.fromEntries(prefs.filter(([, s]) => s.value).map(([, s]) => [s.dataset.id, s.value])) });
        simView();
      } }, "Créer le profil"))));
}

const COLORS = { random: "#98a2b3", uncertainty: "#f79009", eig: "#4f46e5", eri: "#12b76a" };
function chart(results) {
  const NS = "http://www.w3.org/2000/svg", W = 720, H = 300, L = 45, B = 35;
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const add = (tag, attrs, text) => { const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text != null) n.textContent = text; svg.append(n); };
  const len = results.eig.curve.length - 1;
  const x = (i) => L + (i * (W - L - 10)) / len, y = (v) => 10 + (1 - v) * (H - B - 10);
  for (let v = 0; v <= 1; v += 0.25) {
    add("line", { x1: L, x2: W - 10, y1: y(v), y2: y(v), stroke: "#e3e6ef" });
    add("text", { x: 6, y: y(v) + 4, "font-size": 11, fill: "#667085" }, v.toFixed(2));
  }
  for (let i = 0; i <= len; i += len > 15 ? 2 : 1) add("text", { x: x(i), y: H - 18, "font-size": 11, "text-anchor": "middle", fill: "#667085" }, i);
  add("text", { x: W / 2, y: H - 3, "font-size": 12, "text-anchor": "middle", fill: "#667085" }, "Nombre de questions posées");
  for (const [s, r] of Object.entries(results))
    add("polyline", { points: r.curve.map((v, i) => `${x(i)},${y(v)}`).join(" "), fill: "none", stroke: COLORS[s], "stroke-width": 2.5 });
  return svg;
}
function evalView() {
  const n = h("input", { type: "number", value: 100, min: 5, max: 500 });
  const source = h("select", {}, h("option", { value: "random" }, "Profils aléatoires"), h("option", { value: "mine" }, "Mes profils simulés"));
  const params = paramInputs(), out = h("div", {});
  const go = h("button", { class: "primary", onclick: async () => {
    go.disabled = true; out.replaceChildren(h("p", {}, "Expérience en cours…"));
    try {
      const r = await api("evaluate", "POST", { ...params.values(), n: +n.value, source: source.value });
      const rows = Object.entries(r.results).map(([s, m]) => [meta.strategies[s], m.questions.toFixed(2), m.hit5.toFixed(3),
        m.ndcg5.toFixed(3), m.recovery.toFixed(3), m.median_rank, m.ms_per_question.toFixed(2)]);
      const csv = ["strategie,questions,hit5,ndcg5,recuperation10,rang_median,ms_par_question"]
        .concat(Object.entries(r.results).map(([s, m]) => [s, m.questions, m.hit5, m.ndcg5, m.recovery, m.median_rank, m.ms_per_question].join(","))).join("\n");
      out.replaceChildren(h("div", { class: "card" }, h("h3", {}, `Résultats sur ${r.n} profils (graine ${r.params.seed})`),
        table(["Stratégie", "Questions", "Hit@5", "NDCG@5", "Récupération@10", "Rang médian", "ms / question"], rows),
        h("h3", {}, "Hit@5 selon le nombre de questions"), chart(r.results),
        h("p", {}, Object.keys(r.results).map((s) => h("span", { style: `color:${COLORS[s]};margin-right:14px` }, "● " + meta.strategies[s]))),
        h("a", { href: "data:text/csv;charset=utf-8," + encodeURIComponent(csv), download: "evaluation.csv" }, "Télécharger le CSV")));
    } catch { out.replaceChildren(); } finally { go.disabled = false; }
  } }, "Lancer l'expérience");
  $("main").replaceChildren(h("div", { class: "card" }, h("h2", {}, "Évaluation"),
    h("p", { class: "muted" }, "Mêmes profils, mêmes cibles et mêmes réponses pour les quatre stratégies. Seuil 1.01 = budget fixe de questions."),
    h("div", { class: "row" }, h("label", {}, "Source", source), h("label", {}, "Nombre (aléatoires)", n)), params.row, go), out);
}
function helpView() {
  const block = (title, ...lines) => h("div", { class: "card" }, h("h3", {}, title), lines.map((l) => h("p", {}, l)));
  $("main").replaceChildren(
    block("1. Représentation des cours (Content-Based)", `Chaque cours MIT (${meta.courses} au total) est décrit par ${meta.questions.length} caractéristiques f(c, q) entre 0 et 1, tirées du titre, de la description et des champs du catalogue.`),
    block("2. Croyance et mise à jour (Bayes)", "p(c) est la probabilité que le cours c soit celui que vous cherchez. Le profil donne la distribution de départ.",
      "P(oui | c, q) = 0,1 + 0,8 × f(c, q). Après une réponse : p'(c) ∝ p(c) × P(réponse | c, q). « Peu importe » ne change rien."),
    block("3. Choix de la question (Active Learning)", "Random : au hasard (référence).",
      "Uncertainty : la question dont P(oui) = Σ p(c) P(oui | c, q) est la plus proche de 0,5.",
      "EIG : H(p) − Σ P(r) H(p | r), la baisse moyenne d'entropie sur les cours.",
      "ERI : Σ P(r) M(p | r) − M(p), où M est la somme des 5 plus grandes probabilités."),
    block("4. Arrêt", "Le dialogue s'arrête au nombre maximal de questions, ou quand la masse du top-5 atteint le seuil."),
    block("5. Rôle du LLM", "Il reformule la question choisie et interprète les réponses libres. Il ne choisit ni les questions ni les cours."),
    block("Mesures", "Hit@5 : la cible est dans les 5 premiers. Récupération@10 : dans les 10 premiers.",
      "NDCG@5 : qualité de l'ordre, avec pertinence 1 pour la cible et la similarité TF-IDF (si ≥ 0,2) pour les cours proches."));
}
function show(name) {
  view = name;
  document.querySelectorAll("#nav button").forEach((b) => b.classList.toggle("on", b.dataset.view === name));
  ({ chat: drawChat, profile: profileView, history: historyView, sim: simView, eval: evalView, help: helpView })[name]();
}
(async () => {
  meta = await (await fetch("/api/meta")).json();
  $("nav").addEventListener("click", (e) => e.target.dataset.view && show(e.target.dataset.view));
  const res = await fetch("/api/me");
  if (res.ok) signedIn(await res.json()); else authScreen();
})();

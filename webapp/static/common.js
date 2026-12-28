"use strict";
// Aucune donnée n'est insérée avec innerHTML : tout passe par des nœuds texte (pas d'injection HTML).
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

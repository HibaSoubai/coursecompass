"""Compare la compréhension par règles et par LLM -> results/nlu_<mode>.json

python scripts/compare_nlu.py            règles seules
python scripts/compare_nlu.py --llm      ajoute le LLM configuré dans .env (appels réels)
"""
import argparse, json, sys, time, zlib
from dataclasses import replace
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from recsys import simulate
from recsys.catalog import Catalog
from recsys.policy import dialogue_config
from recsys.stopping import StoppingConfig
from webapp import llm, nlu
from run import load_env

LABELS = ("yes", "no", "skip", "unclear")

def rules_predict(text):
    return nlu.parse_answer(text) or "unclear"       # non compris = demande de précision

def llm_predict(text, question, questions, pause):
    for attempt in range(3):
        time.sleep(pause if attempt == 0 else 20 * attempt)
        found = llm.understand(text, question["text"], questions)
        if found:
            return found["answer"] or "unclear"
    raise SystemExit("Le LLM ne répond pas (clé, quota ou réseau). Aucun résultat LLM n'est enregistré.")

def classification(data, predict):
    confusion = {a: {b: 0 for b in LABELS} for a in LABELS}
    predictions, start = {}, time.perf_counter()
    for row in data:
        predictions[row["text"]] = predict(row["text"])
        confusion[row["label"]][predictions[row["text"]]] += 1
    ms = 1000 * (time.perf_counter() - start) / len(data)
    correct = sum(confusion[l][l] for l in LABELS)
    return {"accuracy": correct / len(data), "n": len(data), "ms_per_message": ms, "confusion": confusion}, predictions

def dialogues(catalog, data, predictions, seeds, n):
    """Dialogues complets : l'utilisateur simulé écrit une phrase du jeu de TEST au lieu de cliquer."""
    cfg = dialogue_config()
    stop = StoppingConfig(**cfg["stopping"])
    bank = {l: [r["text"] for r in data if r["label"] == l] for l in LABELS}
    per_seed = []
    for seed in seeds:
        rows = []
        for p in simulate.random_profiles(catalog, n, seed, "semantic"):
            seen = {"ok": 0, "total": 0}
            def channel(value, question, turn):
                rng = np.random.default_rng(zlib.crc32(f"{p['name']}|{question['id']}".encode()))
                got = predictions[str(rng.choice(bank[value]))]
                seen["total"] += 1
                seen["ok"] += got == value
                if got == "unclear":          # clarification : un tour de plus, puis réponse claire
                    return value, 1
                return got, 0
            t = simulate.trajectory(catalog, p, cfg["policy"], catalog.index[p["target"]], seed, stop.max_questions,
                                    simulator="semantic", channel=channel)
            r = simulate.outcome(t, stop)
            used = r["questions"]
            r["accuracy"] = seen["ok"] / seen["total"] if seen["total"] else 1.0
            rows.append(r)
        per_seed.append({k: float(np.mean([r[k] for r in rows])) for k in ("accuracy", "turns", "questions", "hit5", "ndcg5", "recall10")})
    return {k: {"mean": float(np.mean([s[k] for s in per_seed])), "std": float(np.std([s[k] for s in per_seed], ddof=1))}
            for k in per_seed[0]}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--pause", type=float, default=2.5, help="secondes entre deux appels (quota gratuit)")
    args = ap.parse_args()
    load_env()
    data = json.loads((ROOT / "data/nlu_eval.json").read_text(encoding="utf-8"))["test"]
    catalog = Catalog()
    question = catalog.questions[catalog.qindex["robotics"]]
    modes = {"rules": rules_predict}
    if args.llm:
        if not llm.status()["enabled"]:
            raise SystemExit("Aucun LLM configuré : ajoutez une clé dans .env")
        modes["llm"] = lambda t: llm_predict(t, question, catalog.questions, args.pause)
    for mode, predict in modes.items():
        stats, predictions = classification(data, predict)
        out = {"mode": mode, "provider": llm.status()["label"] if mode == "llm" else "règles",
               "date": time.strftime("%Y-%m-%d"), "interpretation": stats,
               "dialogues": dialogues(catalog, data, predictions, range(10), 100)}
        (ROOT / "results" / f"nlu_{mode}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        print(mode, out["provider"], "| exactitude", round(stats["accuracy"], 3),
              "|", {k: round(v["mean"], 3) for k, v in out["dialogues"].items()})

if __name__ == "__main__":
    main()

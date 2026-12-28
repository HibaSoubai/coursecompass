"""Expériences contrôlées -> results/experiment.json, results/report.md et config/dialogue.json.

1. Graines de DÉVELOPPEMENT : choix de la politique et de la règle d'arrêt.
2. Graines de TEST (jamais utilisées pour choisir) : résultats, écarts-types, tests statistiques.

python scripts/experiment.py            (environ 10 à 20 minutes)
python scripts/experiment.py --quick    (vérification rapide, n'écrase pas les résultats)
"""
import argparse, itertools, json, sys, tempfile, time
from dataclasses import replace
from pathlib import Path
import numpy as np
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from recsys import policy, simulate
from recsys.catalog import Catalog
from recsys.stopping import StoppingConfig

BUDGETS, NOISE, SKIP = (5, 10, 15), 0.05, 0.05
APP_BUDGET, MAX_HIT_LOSS = 10, 0.02
METRICS = ("questions", "hit5", "ndcg5", "recall10", "stopped_early", "ms_dialogue")

def candidates():
    """Règles d'arrêt et seuils comparés."""
    yield StoppingConfig("fixed")
    for m in (3, 5):
        for mass in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
            yield StoppingConfig("confidence", min_questions=m, mass=mass)
        for turns, overlap in itertools.product((2, 3), (4, 5)):
            yield StoppingConfig("stability", min_questions=m, turns=turns, overlap=overlap)
        for turns, change in itertools.product((1, 2), (0.05, 0.1, 0.2)):
            yield StoppingConfig("plateau", min_questions=m, turns=turns, change=change)
        for mass, turns in itertools.product((0.3, 0.4, 0.5), (1, 2)):
            yield StoppingConfig("combined", min_questions=m, mass=mass, turns=turns, overlap=4)

def simulate_all(catalog, seeds, n):
    out = {}
    for sim in simulate.SIMULATORS:
        for seed in seeds:
            profiles = simulate.random_profiles(catalog, n, seed, sim)
            for s in policy.STRATEGIES:
                out[sim, seed, s] = [simulate.trajectory(catalog, p, s, catalog.index[p["target"]], seed,
                                     max(BUDGETS), NOISE, SKIP, sim) for p in profiles]
            print(f"  simulateur {sim}, graine {seed} terminé", flush=True)
    return out

def per_seed(trajs, sim, seeds, strategy, config):
    """Moyenne de chaque métrique, une valeur par graine."""
    rows = [[simulate.outcome(t, config) for t in trajs[sim, seed, strategy]] for seed in seeds]
    return {m: np.array([np.mean([r[m] for r in seed_rows]) for seed_rows in rows]) for m in METRICS}

def summarize(values):
    return {m: {"mean": float(v.mean()), "std": float(v.std(ddof=1)) if len(v) > 1 else 0.0} for m, v in values.items()}

def holm(pvalues):
    order, adjusted, running = np.argsort(pvalues), np.empty(len(pvalues)), 0.0
    for rank, i in enumerate(order):
        running = max(running, (len(pvalues) - rank) * pvalues[i])
        adjusted[i] = min(running, 1.0)
    return adjusted.tolist()

def p_value(a, b):
    return 1.0 if np.allclose(a, b) else float(wilcoxon(a, b).pvalue)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    dev_seeds, test_seeds, n = (([100], [0, 1], 10) if args.quick else (list(range(100, 105)), list(range(10)), 100))
    out_dir = Path(tempfile.mkdtemp()) if args.quick else ROOT
    start = time.time()
    catalog = Catalog()

    print("Développement"); dev = simulate_all(catalog, dev_seeds, n)
    # Politique par défaut : meilleur Hit@5 moyen (deux simulateurs, trois budgets), hors Random.
    score = {s: float(np.mean([per_seed(dev, sim, dev_seeds, s, StoppingConfig(max_questions=b))["hit5"].mean()
                               for sim in simulate.SIMULATORS for b in BUDGETS])) for s in policy.STRATEGIES[1:]}
    chosen = max(score, key=score.get)

    # Règle d'arrêt : le moins de questions, sans perdre plus de 2 points de Hit@5 sur AUCUN simulateur.
    def dev_eval(cfg):
        return {sim: per_seed(dev, sim, dev_seeds, chosen, replace(cfg, max_questions=APP_BUDGET)) for sim in simulate.SIMULATORS}
    fixed = dev_eval(StoppingConfig())
    grid = []
    for cfg in candidates():
        r = dev_eval(cfg)
        grid.append({"config": replace(cfg, max_questions=APP_BUDGET).to_dict(),
                     "questions": float(np.mean([r[s]["questions"].mean() for s in r])),
                     "hit_loss": {s: float(fixed[s]["hit5"].mean() - r[s]["hit5"].mean()) for s in r},
                     "stopped_early": float(np.mean([r[s]["stopped_early"].mean() for s in r]))})
    allowed = [g for g in grid if max(g["hit_loss"].values()) <= MAX_HIT_LOSS]
    best = min(allowed, key=lambda g: g["questions"])
    rule = StoppingConfig(**best["config"])

    print("Test"); test = simulate_all(catalog, test_seeds, n)
    results, tests, equal_quality, calibration = [], [], [], []
    for sim, budget in itertools.product(simulate.SIMULATORS, BUDGETS):
        values = {}
        for s in policy.STRATEGIES:
            for name, cfg in (("fixed", StoppingConfig(max_questions=budget)), ("adaptive", replace(rule, max_questions=budget))):
                v = per_seed(test, sim, test_seeds, s, cfg)
                values[s, name] = v
                row = {"simulator": sim, "budget": budget, "strategy": s, "stopping": name, **summarize(v)}
                row["turn_reduction_pct"] = 100 * (1 - row["questions"]["mean"] / budget)
                results.append(row)
        for metric in ("hit5", "ndcg5"):
            pairs = list(itertools.combinations(policy.STRATEGIES, 2))
            raw = [p_value(values[a, "fixed"][metric], values[b, "fixed"][metric]) for a, b in pairs]
            for (a, b), p, adj in zip(pairs, raw, holm(raw)):
                diff = float(values[b, "fixed"][metric].mean() - values[a, "fixed"][metric].mean())
                tests.append({"simulator": sim, "budget": budget, "metric": metric, "a": a, "b": b,
                              "b_minus_a": diff, "p": p, "p_holm": adj})
        # À qualité égale : combien de questions pour atteindre le Hit@5 de Random avec tout le budget ?
        goal = values["random", "fixed"]["hit5"].mean()
        for s in policy.STRATEGIES[1:]:
            needed = next((k for k in range(budget + 1)
                           if per_seed(test, sim, test_seeds, s, StoppingConfig(max_questions=k))["hit5"].mean() >= goal), None)
            equal_quality.append({"simulator": sim, "budget": budget, "strategy": s, "random_hit5": float(goal),
                                  "questions": needed, "reduction_pct": None if needed is None else 100 * (1 - needed / budget)})
    # Calibration : la « confiance » du modèle correspond-elle au Hit@5 observé ?
    for sim in simulate.SIMULATORS:
        points = [(t["history"][k]["mass"], t["steps"][k]["rank"] <= 5)
                  for seed in test_seeds for t in test[sim, seed, chosen] for k in range(3, len(t["history"]))]
        for low in (0.0, 0.2, 0.4, 0.6, 0.8):
            hits = [h for m, h in points if low <= m < low + 0.2 or (low == 0.8 and m >= 1.0)]
            calibration.append({"simulator": sim, "bin": f"{low:.1f}-{low + 0.2:.1f}", "n": len(hits),
                                "hit5": float(np.mean(hits)) if hits else None})

    meta = {"courses": len(catalog), "dev_seeds": dev_seeds, "test_seeds": test_seeds, "profiles_per_seed": n,
            "noise": NOISE, "skip": SKIP, "policy": chosen, "policy_dev_hit5": score, "rule": rule.to_dict(),
            "max_hit_loss": MAX_HIT_LOSS, "duration_s": round(time.time() - start)}
    for d in ("results", "config"):
        (out_dir / d).mkdir(exist_ok=True)
    (out_dir / "results/experiment.json").write_text(json.dumps(
        {"meta": meta, "results": results, "tests": tests, "equal_quality": equal_quality,
         "calibration": calibration, "stopping_grid_dev": grid}, indent=1), encoding="utf-8")
    (out_dir / "config/dialogue.json").write_text(json.dumps(
        {"policy": chosen, "stopping": rule.to_dict()}, indent=1), encoding="utf-8")

    md = ["# Résultats des expériences (fichier généré par scripts/experiment.py, ne pas modifier)", "",
          "```json", json.dumps(meta, indent=1), "```", ""]
    for sim, budget in itertools.product(simulate.SIMULATORS, BUDGETS):
        md += [f"## Simulateur {sim}, budget {budget}", "",
               "| Stratégie | Arrêt | Questions | Réduction % | Hit@5 | NDCG@5 | Recall@10 | Taux d'arrêt | ms/dialogue |",
               "|---|---|---|---|---|---|---|---|---|"]
        for r in results:
            if r["simulator"] == sim and r["budget"] == budget:
                f = lambda m, d=3: f"{r[m]['mean']:.{d}f} ± {r[m]['std']:.{d}f}"
                md.append(f"| {r['strategy']} | {r['stopping']} | {f('questions', 2)} | {r['turn_reduction_pct']:.1f} | {f('hit5')} | "
                          f"{f('ndcg5')} | {f('recall10')} | {f('stopped_early')} | {f('ms_dialogue', 1)} |")
        md.append("")
    (out_dir / "results/report.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(meta, indent=1), "\nÉcrit dans", out_dir)

if __name__ == "__main__":
    main()

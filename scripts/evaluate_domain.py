"""Ancienne sélection (ERI sur tout le banc) contre sélection adaptée au domaine (celle de l'application).

python scripts/evaluate_domain.py      (quelques minutes, graines 5 à 9 : non utilisées pour les réglages)
"""
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from recsys import engine, policy, simulate
from recsys.catalog import Catalog

def main():
    cat = Catalog()
    main_q = [j for j, q in enumerate(cat.questions) if not q.get("parent")]
    generic = {j for j, q in enumerate(cat.questions) if q["kind"] != "topic"}
    for sim in simulate.SIMULATORS:
        cases = [(seed, p) for seed in range(5, 10) for p in simulate.random_profiles(cat, 100, seed, sim)]
        for name in ("ancienne", "domaine"):
            hits, share, seqs, counts = {5: [], 10: []}, [], [], []
            for seed, pr in cases:
                target, s, posed, liked, rejected = cat.index[pr["target"]], engine.Session(cat, pr), [], list(pr["interests"]), set()
                for n in range(10 if name == "ancienne" else policy.DOMAIN_DEFAULTS["max_questions"]):
                    if name == "ancienne":
                        sub = set(range(len(cat.questions))) - set(main_q)
                        j = policy.select_question(s.p, cat.F, s.asked | sub, "eri")
                    else:
                        cfg = policy.DOMAIN_DEFAULTS
                        order = policy.adaptive_order(s.p, cat.F, cat.questions, s.asked, "eri", posed, liked, rejected,
                                                      pr["level"], domain_questions=cfg["domain_questions"],
                                                      max_attributes=cfg["max_attributes"])
                        if not order:
                            break
                        j = order[0]
                        if n >= cfg["min_questions"] and policy.expected_change(s.p, cat.F[:, j]) < cfg["stop_gain"]:
                            break
                    q = cat.questions[j]
                    value = simulate.simulated_answer(cat, pr, target, j, seed, 0.05, 0.05, sim)
                    weight = 1.0
                    if name != "ancienne":
                        if q["kind"] == "attribute":
                            weight = policy.DOMAIN_DEFAULTS["attribute_weight"]
                        elif value == "yes":
                            weight = policy.DOMAIN_DEFAULTS["taste_weight"]
                    s.answer(q["id"], value, weight=weight)
                    posed.append(q["id"])
                    if q["kind"] == "topic" and value == "yes":
                        liked.append(q["id"])
                    elif q["kind"] == "topic" and value == "no":
                        rejected.add(q["id"])
                    if n + 1 in hits:
                        hits[n + 1].append(simulate.rank_of(s.p, target) <= 5)
                for k in hits:
                    if len(posed) < k:
                        hits[k].append(simulate.rank_of(s.p, target) <= 5)
                counts.append(len(posed))
                share.append(np.mean([cat.qindex[i] in generic for i in posed]))
                seqs.append((tuple(pr["interests"]), set(posed)))
            rng, overlap = np.random.default_rng(0), []
            while len(overlap) < 3000:
                a, b = rng.choice(len(seqs), 2, replace=False)
                if seqs[a][0] != seqs[b][0]:
                    overlap.append(len(seqs[a][1] & seqs[b][1]) / len(seqs[a][1] | seqs[b][1]))
            print(f"{sim:9s} {name:10s} questions {np.mean(counts):.1f} | Hit@5 final {np.mean(hits[10]):.3f} | "
                  f"questions générales {np.mean(share):.0%} | communes entre domaines {np.mean(overlap):.0%}", flush=True)

if __name__ == "__main__":
    main()

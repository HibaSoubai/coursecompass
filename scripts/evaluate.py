"""Évaluation en ligne de commande : python scripts/evaluate.py --profiles 200"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from recsys.catalog import Catalog
from recsys import simulate

a = argparse.ArgumentParser()
a.add_argument("--profiles", type=int, default=200); a.add_argument("--seed", type=int, default=42)
a.add_argument("--max-questions", type=int, default=10); a.add_argument("--threshold", type=float, default=0.6)
a.add_argument("--noise", type=float, default=0.05); a.add_argument("--skip", type=float, default=0.05)
args = a.parse_args()
cat = Catalog()
res = simulate.evaluate(cat, simulate.random_profiles(cat, args.profiles, args.seed), seed=args.seed,
                        max_questions=args.max_questions, threshold=args.threshold, noise=args.noise, skip=args.skip)
print(f"{len(cat)} cours, {len(cat.questions)} questions, {args.profiles} profils, graine {args.seed}")
print(f"{'stratégie':12} {'questions':>9} {'Hit@5':>6} {'NDCG@5':>7} {'récup@10':>9} {'rang méd.':>9} {'ms/q':>6}")
for s, r in res.items():
    print(f"{s:12} {r['questions']:9.2f} {r['hit5']:6.3f} {r['ndcg5']:7.3f} {r['recovery']:9.3f} {r['median_rank']:9.0f} {r['ms_per_question']:6.2f}")
    print("   Hit@5 après 0..n questions :", " ".join(f"{v:.2f}" for v in r["curve"]))

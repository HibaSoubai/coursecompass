"""Construit data/catalog.json.gz à partir des fichiers publics de Hydrant (MIT SIPB).

Usage : git clone --depth 1 https://github.com/sipb/hydrant
        python scripts/build_catalog.py hydrant/public
"""
import gzip, json, re, sys
from pathlib import Path

# Du plus ancien au plus récent : la version la plus récente d'un cours l'emporte.
TERMS = ["s23", "f23", "s24", "f24", "m25", "i25", "s25", "f25", "m26", "i26", "s26", "f26"]
RECENT = {"s25", "m25", "f25", "i26", "s26", "m26", "f26"}
# Entrées qui ne sont pas de vrais cours à recommander.
NOISE = re.compile(r"special (subject|studies|seminar|problems)|thesis|independent (study|research|inquiry)|"
                   r"^undergraduate research|research (problems|in )|practical training|internship|"
                   r"teaching |^reading|industrial practice", re.I)

def main(public_dir):
    merged, seen_recent = {}, set()
    for term in TERMS:
        path = Path(public_dir) / f"{term}.json"
        if not path.exists():
            continue
        classes = json.loads(path.read_text(encoding="utf-8"))["classes"]
        merged.update(classes)
        if term in RECENT:
            seen_recent.update(classes)

    courses, seen = [], set()
    for number in sorted(merged):
        c = merged[number]
        name, desc = c.get("name", "").strip(), c.get("description", "").strip()
        if number not in seen_recent or len(desc) < 120 or NOISE.search(name):
            continue
        key = (name.lower(), desc[:200])  # cours co-listés sous plusieurs numéros
        if key in seen:
            continue
        seen.add(key)
        prereqs = c.get("prereqs", "")
        courses.append({
            "id": number, "dept": c.get("course") or number.split(".")[0], "name": name,
            "description": desc, "level": c.get("level", "U"), "terms": c.get("terms", []),
            "prereqs": "" if prereqs in ("None", None) else prereqs,
            "hours": round(c.get("hours") or 0, 1), "rating": round(c.get("rating") or 0, 1),
            "lab_units": c.get("labUnits", 0) or 0,
            "hass": bool(c.get("hass")), "comm": bool(c.get("comms")),
        })
    out = Path(__file__).resolve().parent.parent / "data" / "catalog.json.gz"
    with gzip.open(out, "wt", encoding="utf-8") as f:
        json.dump(courses, f, ensure_ascii=False)
    print(f"{len(merged)} entrées lues, {len(courses)} cours conservés -> {out}")

if __name__ == "__main__":
    main(sys.argv[1])

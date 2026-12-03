"""Write the static demo data: web/data/<sample>.json and web/data/cohort.json.

Run from the repository root:  python scripts/export_static.py
Output is exactly what GET /sample/{id} and GET /cohort return.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api.analysis import SAMPLE_IDS, sample_result  # noqa: E402
from api.cohort import build_cohort  # noqa: E402

OUT = ROOT / "web" / "data"
OUT.mkdir(parents=True, exist_ok=True)


def dump(name: str, model) -> None:
    (OUT / name).write_text(model.model_dump_json(), encoding="utf-8")
    print("wrote", OUT / name)


for sid in SAMPLE_IDS:
    dump(f"{sid}.json", sample_result(sid))
dump("cohort.json", build_cohort())

# Same data as one script, so the page also works when opened from disk (file://),
# where browsers block fetch().
bundle = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob("*.json"))}
(OUT / "static.js").write_text(
    "window.SPECTRE_STATIC=" + json.dumps(bundle, separators=(",", ":")) + ";\n", encoding="utf-8"
)
print("wrote", OUT / "static.js")

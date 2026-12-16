"""ADR-0007 §5: re-evaluate recorded research runs under status logic 2, read-only.

No model call, no write: each run's journal is copied to a temporary node, the cache rebuilt,
and ``rules.derive(..., force_logic=2)`` evaluated next to the stored (historical) status. The
original journals and reports stay untouched.

    python tools/reevaluate_runs.py RUN_DIR... > docs/findings/reevaluation_adr0007.md
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

from layer9db import Layer9, rules, vocab
from layer9db.research.evaluate import STATUS_AS_VERDICT

ROOT = Path(__file__).resolve().parents[1]


def labels() -> dict[str, tuple[str, dict]]:
    out = {}
    for name in ("controlled-v1", "controlled-v2"):
        cases = json.loads((ROOT / f"research/cases/{name}.json").read_text("utf-8"))["cases"]
        refs = json.loads((ROOT / f"research/references/{name}.references.json")
                          .read_text("utf-8"))["references"]
        for c in cases:
            for p in c.get("propositions") or []:
                out[p["statement"]] = (p["id"], refs.get(p["id"], {}))
    return out


def evaluate(run_dir: Path) -> list[str]:
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(run_dir / "journal", tmp / "journal")
    db = Layer9(tmp)
    by_text = labels()
    lines = [f"## `{run_dir.name}`", "",
             "| Aussage | Referenz | Status damals (Logik 1) | Status Logik 2 |",
             "|---|---|---|---|"]
    notes = []
    for n in db.conn.execute("SELECT handle, text, epistemic_status FROM nodes "
                             "WHERE type='claim' ORDER BY created_seq"):
        label, ref = by_text.get(n["text"], (None, {}))
        if label is None:
            continue
        d = rules.derive(db.conn, n["handle"], force_logic=2)
        ok = set(ref.get("accept") or [])

        def mark(status, ok=ok):
            v = STATUS_AS_VERDICT.get(status)
            return f"{status} {'✓' if v in ok else ('–' if v is None else '✗')}"

        lines.append(f"| {label} | {ref.get('verdict', '?')} | {mark(n['epistemic_status'])} | "
                     f"{mark(d.status)} |")
        conflict = d.flags & vocab.FLAG_BIT["VERDICT_OBJECTION_CONFLICT"]
        notes.append(f"- {label}: {'; '.join(d.reasons[-3:])}"
                     + (" — **Widerspruch Urteile/Einwände markiert**" if conflict else ""))
    db.close()
    shutil.rmtree(tmp)
    return [*lines, "", *notes, ""]


def main(argv: list[str]) -> int:
    out = ["# Neuauswertung der bezahlten Läufe mit Statuslogik 2 (ADR-0007)", "",
           "Nur Lesen: Journale kopiert, Cache neu aufgebaut, `rules.derive(…, force_logic=2)`. "
           "Keine Modellaufrufe. Die Berichte und Journale der Läufe bleiben unverändert. "
           "✓ = Status entspricht der Referenz, ✗ = widerspricht ihr, – = kein Urteil "
           "(strittig, offen in Prüfung, unvollständig).", "",
           "Grenze: Technische Ausfälle wurden damals nicht journalisiert. Runden, die deshalb "
           "blind blieben, bleiben auch hier „in Prüfung“; Logik 2 kann sie nicht nachträglich "
           "als unvollständig erkennen.", ""]
    for d in argv:
        out += evaluate(Path(d))
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

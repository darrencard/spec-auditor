"""The spec key of the Landing Loop record, landing/<bet>.json (plans/landing-loop-contract-2026-11.md, schema landing-loop/1).

spec-auditor writes only the `spec` key and keeps every other key exactly as it found it. A new record gets only the
schema and the bet beside it; the top-level `brief` is left to the step that owns it. The brief file this audit read
(its path and SHA-256) is kept inside `spec` as `brief_file`. Every figure carries value, unit, source, window (from, to) and as_of. The verdict
is pass or hold, set in code; no status word (landed, watch, stalled) is written here, because the spec is not shipped.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from landing_engine import brief as landing_brief  # landing-engine, vendored unchanged; see VENDORED.json
from landing_engine import record as loop_record
from landing_engine.record import SCHEMA, figure  # noqa: F401  (the shared record rules)
from landing_engine.record import RecordError as LoopError

CURRENCY = {"$": "USD", "£": "GBP", "€": "EUR"}
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
Json = dict[str, Any]


def brief_figures(text: str, where: str, lines: dict[str, int], as_of: str) -> Json:
    """The brief's bar as a figure, sourced to its line. Empty when the brief does not parse. The cost budget is left
    out on purpose: cost-budget-check owns tokens per task and price per token (contract, one owner per figure)."""
    try:
        b = landing_brief.parse(text)
    except landing_brief.BriefError:
        return {}

    def src(key: str) -> str:
        return f"{where}, line {lines[key]}" if key in lines else where

    out: Json = {
        "metric": b.metric,
        "better": "higher" if b.higher_is_better else "lower",
        "by": b.by,
        "line": b.line,
        "decides": b.decides,
        "bar": figure(b.bar, " ".join(x for x in (CURRENCY.get(b.prefix, b.prefix), b.unit) if x) or "number", src("bar"), as_of, b.by, as_of),
    }
    return out


def spec_key(report: Json, source: Json, brief: Json, as_of: str) -> Json:
    where = source.get("location") or source.get("file") or report["spec"]
    tool = f"spec-auditor {report['version']}, audit of {where}"
    counts = {r: figure(report["counts"][r], "findings", tool, as_of, as_of, as_of) for r in ("hold", "note", "pass")}
    return {
        "tool": "spec-auditor",
        "version": report["version"],
        "as_of": as_of,
        "source": source,
        "verdict": report["verdict"],
        "ai_feature": report["ai_feature"],
        "counts": counts,
        "brief": brief,
        "holds": [{"check": f["check"], "file": f.get("file", "spec"), "lines": f["lines"], "message": f["message"], "fix": f["fix"]} for f in report["findings"] if f["result"] == "hold"],
        "notes": [{"check": f["check"], "file": f.get("file", "spec"), "lines": f["lines"], "message": f["message"]} for f in report["findings"] if f["result"] == "note"],
    }


def write(folder: Path, bet: str, spec: Json, spec_file: Path) -> Path:
    """Set the spec key of folder/<bet>.json, keeping every other key as it was, through landing-engine's record writer.
    A new record gets schema and bet only; the top-level brief is left to the step that owns it."""
    if not SLUG.match(bet):
        raise LoopError(f"the bet slug {bet!r} must be lower-case letters, digits and hyphens, such as quote-drafting-assistant.")
    value = {**spec, "brief_file": {"path": str(spec_file), "sha256": hashlib.sha256(spec_file.read_bytes()).hexdigest()}}
    return loop_record.write_at(folder / f"{bet}.json", bet, "spec", value)

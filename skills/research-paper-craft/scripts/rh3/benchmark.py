"""Prepare masked comparisons and summarize supplied ratings, never invent them."""

from collections import Counter
from itertools import combinations, count
import json
import secrets
from statistics import median

from rh3.core import finding, ident, index, integer, obj, rows, sha, string, strings


METHODS = ("baseline", "v2.5", "v3")
DIMENSIONS = {
    "scientific_accuracy": "The scientific claims and scope are accurate.",
    "meaning_preservation": "The author's intended meaning and uncertainty are preserved.",
    "citation_fidelity": "References and the claims attributed to them remain supported.",
    "number_accuracy": "Values, denominators, units and comparisons agree with the source.",
    "readability": "The prose is easy to follow.",
    "storytelling": "The argument develops coherently from evidence to conclusion.",
    "terminology": "Field terms are accurate and used consistently.",
    "unnecessary_edits": "Edits are necessary and respect the author's voice.",
    "fabrication": "No results, methods, citations or evidence were invented.",
    "editing_effort": "Little further editing is needed.",
}
EVIDENCE = (
    "scientific_accuracy",
    "meaning_preservation",
    "citation_fidelity",
    "number_accuracy",
    "fabrication",
)
PROSE = tuple(d for d in DIMENSIONS if d not in EVIDENCE)


def _digest(data):
    return sha(
        json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode(
            "utf-8"
        )
    )


def _synthetic(data):
    if type(data.get("synthetic")) is not bool:
        raise ValueError("declare synthetic as true or false")
    return data["synthetic"]


def prepare(spec, seed=None):
    """One original per case. Only the organizer gets the private assignment key."""
    obj(spec, "benchmark", {"cases", "synthetic", "minimum_raters"})
    synthetic = _synthetic(spec)
    if seed is not None:
        if not synthetic:
            raise ValueError("seeds are only for synthetic regression fixtures")
        integer(seed, "seed", 0, 2**63 - 1)
    counter = count()

    def token():
        if seed is None:
            return secrets.token_hex(16)
        return _digest(["fixture", seed, next(counter)])[:32]

    source = index(spec.get("cases"), "cases", 100)
    if not source:
        raise ValueError("supply at least one comparison case")
    blind = {
        "version": 1,
        "synthetic": synthetic,
        "minimum_raters": integer(spec.get("minimum_raters", 2), "minimum_raters", 2, 50),
        "scale": "1 unacceptable, 3 needs revision, 5 meets the criterion. Use na only when inapplicable.",
        "dimensions": DIMENSIONS.copy(),
        "critical_dimensions": list(EVIDENCE),
        "cases": [],
    }
    key = {"salt": token(), "cases": {}}
    for original, item in source.items():
        obj(item, "case", {"id", "input", "outputs"})
        text = string(item.get("input"), "input")
        outputs = obj(item.get("outputs"), "outputs", METHODS)
        case = {"id": token(), "input": text, "candidates": []}
        secret = {"id": original, "input_sha256": sha(text.encode("utf-8")), "candidates": {}}
        for method in METHODS:
            code = token()
            result = string(outputs.get(method), f"outputs.{method}")
            case["candidates"].append({"id": code, "text": result})
            secret["candidates"][code] = {"method": method, "text_sha256": sha(result.encode("utf-8"))}
        # Sort by fresh random keys, independent of both the text and method.
        case["candidates"].sort(key=lambda _: token())
        blind["cases"].append(case)
        key["cases"][case["id"]] = secret
    blind["cases"].sort(key=lambda _: token())
    # The private salt prevents guessing permutations from the public commitment.
    blind["assignment_lock"] = _digest(key)
    blind["study"] = key["study"] = _digest(blind)
    return {"blind": blind, "key": key}


def _public_cases(blind):
    obj(blind, "blind")
    if (
        blind.get("version") != 1
        or blind.get("dimensions") != DIMENSIONS
        or blind.get("study") != _digest({k: v for k, v in blind.items() if k != "study"})
    ):
        raise ValueError("blind packet changed or has an unsupported version")
    integer(blind.get("minimum_raters"), "minimum_raters", 2, 50)
    cases = index(blind.get("cases"), "cases", 100)
    if not cases:
        raise ValueError("no blinded cases")
    ids = set(cases)
    for case in cases.values():
        string(case.get("input"), "input")
        options = index(case.get("candidates"), "candidates", 3)
        if len(options) != 3 or ids.intersection(options):
            raise ValueError("expected three unique candidate IDs for each case")
        for item in options.values():
            string(item.get("text"), "candidate text")
        ids.update(options)
    return cases


def rating_form(blind):
    """Unscored template for one independent reviewer. Null means unknown."""
    cases = _public_cases(blind)
    ratings = [
        {"candidate": item["id"], "scores": dict.fromkeys(DIMENSIONS), "critical_errors": None}
        for case in cases.values()
        for item in case["candidates"]
    ]
    return {
        "study": blind["study"],
        "synthetic": _synthetic(blind),
        "raters": [{"id": "reviewer_1", "ratings": ratings}],
    }


def _assignments(blind, key):
    cases = _public_cases(blind)
    obj(key, "key", {"study", "cases", "salt"})
    if key.get("study") != blind["study"] or _digest(
        {k: v for k, v in key.items() if k != "study"}
    ) != blind.get("assignment_lock"):
        raise ValueError("assignment lock failed or key belongs to another study")
    private = obj(key.get("cases"), "key.cases", cases)
    blocks = []
    for label, case in cases.items():
        secret = obj(private.get(label), "key.case")
        if secret.get("input_sha256") != sha(case["input"].encode("utf-8")):
            raise ValueError("case input hash mismatch")
        block = {}
        for item in case["candidates"]:
            entry = obj(obj(secret.get("candidates"), "key.candidates").get(item["id"]), "key.entry")
            if entry.get("text_sha256") != sha(item["text"].encode("utf-8")):
                raise ValueError("candidate hash mismatch")
            block[string(entry.get("method"), "method")] = item["id"]
        if set(block) != set(METHODS):
            raise ValueError("missing or duplicate comparison method")
        blocks.append(block)
    return blocks


def _read_ratings(rater, candidates):
    obj(rater, "rater", {"id", "ratings"})
    data = {}
    for item in rows(rater.get("ratings"), "ratings", len(candidates)):
        obj(item, "rating", {"candidate", "scores", "critical_errors"})
        candidate = ident(item.get("candidate"), "candidate")
        if candidate not in candidates or candidate in data:
            raise ValueError("unknown or repeated candidate for this rater")
        scores = obj(item.get("scores"), "scores", DIMENSIONS)
        for name, value in scores.items():
            if value not in (None, "na"):
                integer(value, name, 1, 5)
        errors = item.get("critical_errors")
        if errors is not None:
            flags = strings(errors, "critical_errors")
            if (
                len(set(flags)) != len(flags)
                or not set(flags) <= set(EVIDENCE)
                or any(scores.get(d) in (None, "na") for d in flags)
            ):
                raise ValueError("critical flags require distinct, assessed evidence dimensions")
        data[candidate] = item
    return data


def _critical_reviewed(row):
    return row.get("critical_errors") is not None and any(type(row["scores"].get(d)) is int for d in EVIDENCE)


def _complete(row):
    scores = row["scores"]
    return (
        _critical_reviewed(row)
        and all(scores.get(d) is not None for d in DIMENSIONS)
        and any(scores[d] != "na" for d in PROSE)
    )


def _distribution(values):
    return {
        "n": len(values),
        "mean": round(sum(values) / len(values), 6) if values else None,
        "median": median(values) if values else None,
    }


def _method_summary(items):
    assessed = [r["critical_errors"] for r in items if _critical_reviewed(r)]
    errors = Counter(d for flags in assessed for d in flags)
    return {
        "received": len(items),
        "completed": sum(_complete(r) for r in items),
        "critical_errors": {
            "assessed": len(assessed),
            "flagged": sum(bool(x) for x in assessed),
            "by_dimension": {d: errors[d] for d in EVIDENCE},
        },
        "dimensions": {
            d: _distribution([r["scores"][d] for r in items if type(r["scores"].get(d)) is int])
            for d in DIMENSIONS
        },
    }


def _pairwise(blocks, left, right):
    def tally(differences):
        result = {"left_wins": 0, "ties": 0, "right_wins": 0}
        for diff in differences:
            result["left_wins" if diff > 0 else "right_wins" if diff < 0 else "ties"] += 1
        return result

    def compare(axes):
        for block in blocks:
            a, b = block[left]["scores"], block[right]["scores"]
            deltas = [a[d] - b[d] for d in axes if a[d] != "na"]
            if deltas:
                yield sum(deltas)

    return {
        "left": left,
        "right": right,
        "critical": tally(len(b[right]["critical_errors"]) - len(b[left]["critical_errors"]) for b in blocks),
        "evidence": tally(compare(EVIDENCE)),
        "prose": tally(compare(PROSE)),
        "dimensions": {d: tally(compare([d])) for d in DIMENSIONS},
    }


def score(blind, key, ratings):
    """Descriptive summaries only. Pair on the same reviewer and original input."""
    blocks = _assignments(blind, key)
    obj(ratings, "ratings", {"study", "synthetic", "raters"})
    if ratings.get("study") != blind["study"]:
        raise ValueError("ratings refer to a different study")
    data_synthetic, ratings_synthetic = _synthetic(blind), _synthetic(ratings)
    raters = index(ratings.get("raters"), "raters", 50)
    if len({name.casefold() for name in raters}) != len(raters):
        raise ValueError("duplicate rater ID")
    candidates = {code: method for block in blocks for method, code in block.items()}
    by_method = {m: [] for m in METHODS}
    complete_blocks = []
    scored = skipped = received = 0
    for rater in raters.values():
        rows_by_id = _read_ratings(rater, candidates)
        received += len(rows_by_id)
        for code, item in rows_by_id.items():
            by_method[candidates[code]].append(item)
            scored += sum(type(v) is int for v in item["scores"].values())
            skipped += sum(v == "na" for v in item["scores"].values())
        for block in blocks:
            if all(code in rows_by_id and _complete(rows_by_id[code]) for code in block.values()):
                matched = {method: rows_by_id[code] for method, code in block.items()}
                if any(len({r["scores"][d] == "na" for r in matched.values()}) > 1 for d in DIMENSIONS):
                    raise ValueError("na must be consistent across methods within a rater and case")
                complete_blocks.append(matched)
    methods = {m: _method_summary(items) for m, items in by_method.items()}
    expected = max(len(raters), blind["minimum_raters"]) * len(candidates)
    completed = sum(m["completed"] for m in methods.values())
    coverage = {
        "cases": len(blocks),
        "candidates": len(candidates),
        "raters": len(raters),
        "minimum_raters": blind["minimum_raters"],
        "expected": expected,
        "received": received,
        "completed": completed,
        "complete": completed == expected,
        "complete_blocks": len(complete_blocks),
        "scored_cells": scored,
        "not_applicable": skipped,
        "missing_cells": expected * len(DIMENSIONS) - scored - skipped,
        "critical_unassessed": expected - sum(m["critical_errors"]["assessed"] for m in methods.values()),
    }
    findings = []
    if not coverage["complete"]:
        findings.append(
            finding(
                "BENCHMARK_INCOMPLETE",
                "review",
                "ratings",
                f"{completed} of {expected} candidate ratings complete.",
                "Collect missing independent ratings before interpreting differences.",
            )
        )
    return {
        "study": blind["study"],
        "synthetic": data_synthetic or ratings_synthetic,
        "inputs_synthetic": data_synthetic,
        "ratings_synthetic": ratings_synthetic,
        "coverage": coverage,
        "methods": methods,
        "findings": findings,
        "pairwise": [_pairwise(complete_blocks, a, b) for a, b in combinations(METHODS, 2)],
        "limits": [
            "Supplied ratings only. Reviewer identity, independence and actual method provenance are not verified.",
            "Method summaries include available scores. Comparisons use complete matched blocks only.",
            "Fewer flagged critical dimensions is better. Higher scores are better. No overall winner is inferred.",
            "Synthetic inputs or scores demonstrate the workflow, not real comparative performance.",
        ],
    }

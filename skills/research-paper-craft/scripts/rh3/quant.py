"""Recompute reported quantities from a declared source. Never edit the source."""

import csv
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
from itertools import chain
import io
import re
from statistics import NormalDist

from rh3.core import finding, ident, obj, rows, string
from rh3.equations import audit_equations, number, numeric_json, unit


_START = r"(?<![\w.,/+\-–—−])"
_PART = (
    r"(?P<n>\d{1,12})"
    r"(?:[ \t]+(?:out[ \t]+of|of)[ \t]+|[ \t]*จาก[ \t]*)"
    r"(?P<total>\d{1,12})(?:[ \t]+(?:cases|participants|patients|samples|respondents)|[ \t]*(?:คน|ราย|ครั้ง))?"
)
_PCT = r"(?P<pct>\d{1,3}(?:\.\d{1,8})?)[ \t]*%"
_PROPORTION = re.compile(_START + _PART + r"\s*(?P<marker>\(|คิดเป็น)\s*" + _PCT + r"\s*", re.I)
_PERCENT_FIRST = re.compile(_START + _PCT + r"\s*\(\s*" + _PART + r"\s*\)", re.I)


def check_text(text):
    """Restrict prose arithmetic to adjacent, explicitly stated n / total claims."""
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    findings = []
    for line_no, line in enumerate(text.splitlines(), 1):
        for match in chain(_PROPORTION.finditer(line), _PERCENT_FIRST.finditer(line)):
            if (
                match.re is _PROPORTION
                and match["marker"] == "("
                and line[match.end() : match.end() + 1] != ")"
            ):
                continue  # e.g. a confidence level, not a share
            if re.search(
                r"(?:at least|at most|about|to|ประมาณ|ถึง|[<>≤≥~≈–—−-])\s*$",
                line[max(0, match.start() - 16) : match.start()],
                re.I,
            ):
                continue
            n, total = int(match["n"]), int(match["total"])
            pct = Decimal(match["pct"])
            if not total:
                code, message = "ZERO_DENOMINATOR", "A share with a zero denominator is undefined."
            elif n > total or pct > 100:
                code, message = "PERCENT_RANGE", "The stated share exceeds the stated whole."
            else:
                if 2 * n <= total and re.search(
                    r"(?:\bmost (?:participants|patients|people|respondents)\b|ผู้เข้าร่วมส่วนใหญ่)[^.!?;]{0,70}$",
                    line[max(0, match.start() - 100) : match.start()],
                    re.I,
                ):
                    findings.append(
                        finding(
                            "PROSE_MAJORITY",
                            "review",
                            f"line {line_no}, column {match.start() + 1}",
                            f"{n} of {total} is not a majority.",
                            "Check that the wording describes this same subset and denominator.",
                        )
                    )
                # Admit either tie convention at the last printed place.
                exact = Fraction(n * 100, total)
                places = len(match["pct"].partition(".")[2])
                if abs(Fraction(pct) - exact) <= Fraction(1, 2 * 10**places):
                    continue
                code = "PROSE_PERCENT"
                message = f"{n} of {total} gives {float(exact):.12g}%, not {pct}%."
            findings.append(
                finding(
                    code,
                    "major",
                    f"line {line_no}, column {match.start() + 1}",
                    message,
                    "Reconcile the numerator, denominator and percentage with the source.",
                )
            )
    return findings


_AGGREGATES = {
    "sum",
    "count",
    "distinct_count",
    "mean",
    "median",
    "sd",
    "sd_population",
    "ci_normal",
    "percent_total",
}
_CHANGES = {"pp_change", "relative_change", "change"}
_SOURCE = {"values", "csv", "column", "where", "missing"}
_COMMON = {"id", "op", "reported", "abs_tol", "decimals"}
_FIXED_UNITS = {
    "percent": "%",
    "percent_total": "%",
    "ratio": "1",
    "pp_change": "pp",
    "relative_change": "%",
    "count": "count",
    "distinct_count": "count",
}


def _source(c, read_bytes, result):
    if "values" in c:
        if {"csv", "column", "where"} & c.keys():
            raise ValueError("choose inline values or a CSV source, not both")
        values = c["values"]
        if not isinstance(values, list) or len(values) > 100_000:
            raise ValueError("values must be an array of at most 100000 cells")
        return values
    path = string(c.get("csv"), "csv")
    column = string(c.get("column"), "column")
    where = obj(c.get("where", {}), "where")
    if (
        not path.lower().endswith(".csv")
        or len(where) > 64
        or not all(isinstance(v, str) for v in where.values())
    ):
        raise ValueError("use a .csv path and exact string values in where")
    data = read_bytes(path)
    if not isinstance(data, bytes) or len(data) > 8_000_000:
        raise ValueError("expected at most 8 MB of CSV bytes")
    try:
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        head = next(reader, [])
        if (
            not head
            or len(head) > 1024
            or not all(h.strip() for h in head)
            or len(set(head)) != len(head)
            or not {column, *where} <= set(head)
        ):
            raise ValueError("CSV needs unique nonempty headers and all requested columns")
        filters = [(head.index(k), v) for k, v in where.items()]
        index = head.index(column)
        # Cross-check a person claim separately; the declared calculation still counts rows.
        ids = [j for j, name in enumerate(head) if name.casefold() in ("participant", "participant_id")]
        check_people = c["op"] == "percent" and "equals" in c and len(ids) == 1 and index not in ids
        people, matched = set(), set()
        values = []
        for i, row in enumerate(reader, 1):
            if i > 100_000 or len(row) != len(head):
                raise ValueError("CSV has more than 100000 rows or an inconsistent row width")
            if all(row[j] == target for j, target in filters):
                values.append(row[index])
                if check_people:
                    person = row[ids[0]]
                    if not person.strip() or person != person.strip() or not row[index].strip():
                        check_people = False
                    else:
                        people.add(person)
                        if row[index] == c["equals"]:
                            matched.add(person)
        if check_people and people:
            result["participants_any_match"] = {"matched": len(matched), "total": len(people)}
        return values
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("expected well-formed UTF-8 CSV") from exc


class _DataIssue(Exception):
    """A defined check lacked valid evidence. Continue with independent checks."""


def _aggregate(c, row, values):
    op = c["op"]
    if op == "count":
        return [Decimal(len(values))]
    if op == "distinct_count":
        return [Decimal(len(set(map(str, values))))]
    if len(values) < (2 if op in ("sd", "ci_normal") else 1):
        raise _DataIssue("INSUFFICIENT_DATA", f"Too few observations for {op}.")
    data = [number(v, "cell") for v in values]
    total = sum(data)
    if op in ("sum", "percent_total"):
        if op == "percent_total" and not all(0 <= x <= 100 for x in data):
            raise _DataIssue("PERCENT_RANGE", "Each share must be between 0 and 100.")
        return [total]
    n = len(data)
    if op == "median":
        data.sort()
        return [(data[n // 2] + data[(n - 1) // 2]) / 2]
    if op == "mean":
        return [Fraction(total) / n]
    mean = total / n
    ddof = 0 if op == "sd_population" else 1
    row["ddof"] = ddof
    sd = (sum((v - mean) ** 2 for v in data) / (n - ddof)).sqrt()
    if op != "ci_normal":
        return [sd]
    confidence = number(c.get("confidence", 0.95), "confidence")
    if not 0 < confidence <= Decimal("0.999999"):
        raise ValueError("ci_normal needs 0 < confidence <= 0.999999")
    z = NormalDist().inv_cdf((1 + float(confidence)) / 2)
    if not z:
        raise ValueError("confidence too small for normal quantile")
    row.update(confidence=float(confidence), z=z)
    half_width = Decimal(str(z)) * sd / Decimal(n).sqrt()
    return [mean - half_width, mean + half_width]


def _compute(c, row, read_bytes):
    op = c["op"]
    if op in _AGGREGATES or "equals" in c:
        policy = c.get("missing", "error")
        if policy not in ("error", "omit"):
            raise ValueError("missing must be error or omit")
        source = _source(c, read_bytes, row)
        values = []
        for v in source:
            if v is None or isinstance(v, str) and not v.strip():
                continue
            if not isinstance(v, str):
                number(v, "cell")
            values.append(v)
        row.update(n=len(values), missing_count=len(source) - len(values), missing=policy)
        if row["missing_count"] and policy == "error":
            raise _DataIssue("NUMBER_MISSING", "Missing cells require an explicit inclusion rule.")
        if op in _AGGREGATES:
            return _aggregate(c, row, values)
        target = string(c["equals"], "equals")
        a = Decimal(sum(str(v) == target for v in values))
        b = Decimal(len(values))
        if people := row.get("participants_any_match"):
            people["same_share"] = a * people["total"] == b * people["matched"]
    elif op in _CHANGES:
        before = number(c.get("before"), "before")
        after = number(c.get("after"), "after")
        if op == "pp_change" and not all(0 <= v <= 100 for v in (before, after)):
            raise _DataIssue("PERCENT_RANGE", "Percentage-point changes need proportions on a 0–100 scale.")
        if op != "relative_change":
            return [after - before]
        a, b = after - before, before
    else:
        a = number(c.get("numerator"), "numerator")
        b = number(c.get("denominator"), "denominator")
    row.update(numerator=numeric_json(a), denominator=numeric_json(b))
    if not b:
        raise _DataIssue("ZERO_DENOMINATOR", "A zero denominator or baseline makes this result undefined.")
    if op == "percent" and (not 0 <= a <= b or a != int(a) or b != int(b)):
        raise _DataIssue("PERCENT_RANGE", "A count percentage requires whole counts and 0 <= part <= total.")
    return [Fraction(a) * (1 if op == "ratio" else 100) / Fraction(b)]


def _check(c, read_bytes, findings):
    name = ident(c.get("id"))
    loc = "checks." + name
    op = string(c.get("op"), loc + ".op")
    fields = _COMMON.copy()
    if op in _AGGREGATES:
        fields |= _SOURCE
        if op == "ci_normal":
            fields.add("confidence")
    elif op in _CHANGES:
        fields |= {"before", "after"}
    elif op == "percent" and "equals" in c:
        fields |= _SOURCE | {"equals"}
    elif op in ("percent", "ratio"):
        fields |= {"numerator", "denominator"}
    else:
        raise ValueError(f"unsupported operation in {loc}")
    if op not in _FIXED_UNITS:
        fields |= {"unit", "report_unit"}
    obj(c, loc, fields)
    source = _FIXED_UNITS.get(op, c.get("unit", "1"))
    dest = c.get("report_unit", source)
    if op == "change" and (source in ("%", "pp") or dest in ("%", "pp")):
        raise ValueError("use pp_change for percentage points or relative_change for growth in percent")
    dim, scale = unit(source)
    target_dim, target_scale = unit(dest)
    decimals = c.get("decimals")
    tol = number(c.get("abs_tol", 0), "abs_tol")
    if tol < 0 or "decimals" in c and (type(decimals) is not int or not 0 <= decimals <= 15):
        raise ValueError("abs_tol must be nonnegative and decimals an integer from 0 to 15")
    reported = c.get("reported", 100 if op == "percent_total" else None)
    if op == "percent_total" and number(reported, loc) != 100:
        raise ValueError("percent_total compares a complete partition against 100")
    if "reported" in c or reported is not None:
        if op == "ci_normal":
            if not isinstance(reported, list) or len(reported) != 2:
                raise ValueError("ci_normal expects [lower, upper]")
            expected = [number(x, loc) for x in reported]
        else:
            expected = [number(reported, loc)]
    else:
        expected = []
    row = dict(
        id=name,
        op=op,
        unit=source,
        report_unit=dest,
        decimals=decimals,
        abs_tol=numeric_json(tol),
        reported=reported,
        status="not_checked",
        computed=None,
        rounded=None,
    )
    try:
        if dim != target_dim:
            raise _DataIssue("UNIT_MISMATCH", f"Cannot convert {source} to {dest}.")
        raw = _compute(c, row, read_bytes)
    except _DataIssue as issue:
        code, message = issue.args
        findings.append(finding(code, "major", loc, message, "Check the source, inclusion rules and units."))
        return row
    factor = scale / target_scale
    # Convert scales before dividing. A repeating mean can land exactly on
    # a rounding boundary in the destination unit (minutes to seconds).
    scaled = [Fraction(v) * factor for v in raw]
    raw = [Decimal(v.numerator) / v.denominator for v in scaled]
    rounded = raw if decimals is None else [round_half_up(v, decimals) for v in raw]

    def display(values):
        return [numeric_json(v) for v in values] if len(values) > 1 else numeric_json(values[0])

    row.update(
        computed=display(raw),
        rounded=display(rounded),
        rounded_decimal=[str(v) for v in rounded] if len(rounded) > 1 else str(rounded[0]),
        status="computed",
        unrounded_decimal=[str(v) for v in raw] if len(raw) > 1 else str(raw[0]),
    )
    if expected:
        if all(abs(value - claim) <= tol for value, claim in zip(rounded, expected, strict=True)):
            row["status"] = "match"
        else:
            row["status"] = "mismatch"
            findings.append(
                finding(
                    "NUMBER_MISMATCH",
                    "major",
                    loc,
                    f"{op} gives {row['rounded']} {dest}, not {reported}.",
                    "Recheck the source, denominator, precision and all reported occurrences.",
                )
            )
    return row


def round_half_up(value, decimals):
    with localcontext() as ctx:
        ctx.prec = max(ctx.prec, value.adjusted() + decimals + 2)
        return value.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)


def audit(spec, read_bytes):
    """Audit a small quant section. File access belongs solely to the caller."""
    obj(spec, "quant", {"checks", "symbols", "equations", "references"})
    checks = rows(spec.get("checks", []), "checks", 128)
    if len({ident(c.get("id")) for c in checks}) != len(checks):
        raise ValueError("duplicate check id")
    findings = []
    with localcontext() as ctx:
        # Align every allowed literal from 1e-129 to 1e129 plus a 100000-row carry.
        ctx.prec = 280
        results = [_check(c, read_bytes, findings) for c in checks]
        registry, equations = audit_equations(spec, findings, read_bytes)
    if not (checks or registry or equations or spec.get('references')):
        raise ValueError('empty quant section: supply checks, equations, symbols or references')
    vectors = [v for eq in equations for v in eq["vectors"]]
    statuses = [r["status"] for r in results]
    return {
        "findings": findings,
        "results": results,
        "symbols": registry,
        "equations": equations,
        "coverage": {
            "checks": len(results),
            "matched": statuses.count("match"),
            "mismatched": statuses.count("mismatch"),
            "computed_only": statuses.count("computed"),
            "not_checked": statuses.count("not_checked"),
            "equations": len(equations),
            "vectors": len(vectors),
            "boundary_vectors": sum(v["boundary"] for v in vectors),
        },
        "limits": [
            "Only declared inputs were recomputed. count uses rows; distinct_count uses exact identifiers.",
            "ci_normal uses sample SD and a normal quantile, not a t interval or a design check.",
            "Scalar expressions only. No external implementation was run. Vectors are not proofs.",
        ],
    }

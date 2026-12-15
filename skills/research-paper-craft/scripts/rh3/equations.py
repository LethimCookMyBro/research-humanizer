"""Bounded scalar arithmetic for v3 quant. Parse data, never run source code."""

import ast
from collections import Counter
from decimal import Decimal
from fractions import Fraction
import keyword
import operator
import re

from rh3.core import finding, ident, index, obj, rows, sha, string


def number(value, label):
    """Convert input decimals without binary rounding or unbounded exponents."""
    if type(value) in (str, int, float):
        token = str(value).strip()
        if re.fullmatch(r"[+-]?(?:\d{1,30}(?:\.\d{0,30})?|\.\d{1,30})(?:[eE][+-]?\d{1,2})?", token):
            return Decimal(token)
    raise ValueError(f"{label} needs a finite decimal (up to 30 digits per part and 2 exponent digits)")


def numeric_json(value):
    if not -280 <= value.adjusted() <= 280 and value:
        raise ValueError("value out of supported numeric range")
    return int(value) if value == int(value) else float(value)


# Base dimensions: length, mass, time, count, percentage point.
_UNITS = {
    "1": ((0, 0, 0, 0, 0), 1),
    "%": ((0, 0, 0, 0, 0), Fraction(1, 100)),
    "pp": ((0, 0, 0, 0, 1), 1),
    "count": ((0, 0, 0, 1, 0), 1),
    "Hz": ((0, 0, -1, 0, 0), 1),
    "N": ((1, 1, -2, 0, 0), 1),
    "J": ((2, 1, -2, 0, 0), 1),
    "W": ((2, 1, -3, 0, 0), 1),
    "Pa": ((-1, 1, -2, 0, 0), 1),
}
for _axis, _scales in enumerate(
    (
        {"mm": "0.001", "cm": "0.01", "m": "1", "km": "1000"},
        {"mg": "0.000001", "g": "0.001", "kg": "1"},
        {"us": "0.000001", "µs": "0.000001", "ms": "0.001", "s": "1", "min": "60", "h": "3600"},
    )
):
    for _name, _scale in _scales.items():
        _UNITS[_name] = (tuple(int(i == _axis) for i in range(5)), Fraction(_scale))


class _DimensionIssue(Exception):
    pass


def _dim(op, left, right):
    if left is None or right is None:
        return None
    dims, scale = left
    if op in ("+", "-"):
        if dims != right[0]:
            raise _DimensionIssue("mismatch")
        if scale != right[1]:
            raise _DimensionIssue("scale_review")
        return left
    if op == "**":
        vec = tuple(x * right for x in dims)
        factor = Fraction(scale) ** right
    else:
        sign = 1 if op == "*" else -1
        vec = tuple(x + sign * y for x, y in zip(dims, right[0], strict=True))
        factor = scale * Fraction(right[1]) ** sign
    if max(map(abs, vec)) > 256 or max(factor.numerator.bit_length(), factor.denominator.bit_length()) > 1024:
        raise ValueError("unit expression exceeds supported powers")
    return vec, factor


def unit(value):
    """Parse multiplication and left-associative division of unit powers."""
    string(value, "unit")
    if len(value) > 64:
        raise ValueError("unit too long")
    result, op = _UNITS["1"], "*"
    for part in re.split(r"([*/])", value):
        if part in ("*", "/"):
            op = part
            continue
        token = re.fullmatch(r"([a-zA-Zµ1%]+)(?:\^(-?[1-8]))?", part)
        if not token or token[1] not in _UNITS:
            raise ValueError("unsupported unit; see v3-quant.md")
        result = _dim(op, result, _dim("**", _UNITS[token[1]], int(token[2] or 1)))
    return result


def _symbol(value):
    if not re.fullmatch(
        r"[A-Za-zΑ-Ωα-ω][A-Za-zΑ-Ωα-ω0-9_]{0,39}", string(value, "symbol")
    ) or keyword.iskeyword(value):
        raise ValueError("expected a short Latin or Greek symbol identifier")
    return value


_OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}


def _parse(text):
    """Normalize a whitelist into decimal leaves, symbols and binary tuples."""
    text = string(text, "expression").strip()
    if not re.fullmatch(r"[A-Za-zΑ-Ωα-ω0-9_.()+*/ \t-]{1,384}", text):
        raise ValueError("use a short arithmetic expression with **, not ^, for powers")
    try:
        tree = ast.parse(text, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise ValueError("invalid scalar expression") from exc
    if sum(1 for _ in ast.walk(tree)) > 128:
        raise ValueError("expression too complex")
    names, denominators = set(), []

    def visit(node):
        if isinstance(node, ast.Name):
            names.add(_symbol(node.id))
            return node.id
        if isinstance(node, ast.Constant):
            return number(ast.get_source_segment(text, node), "expression literal")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            arg = visit(node.operand)
            return arg if isinstance(node.op, ast.UAdd) else ("*", Decimal(-1), arg)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            base = visit(node.left)
            token = ast.get_source_segment(text, node.right)
            if not re.fullmatch(r"-?[1-8]", token):
                raise ValueError("use only nonzero literal integer exponents between -8 and 8")
            if int(token) < 0:
                denominators.append(base)
            return ("**", base, int(token))
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Div):
                denominators.append(right)
            return (_OPS[type(node.op)], left, right)
        raise ValueError("only scalar symbols, decimal literals and + - * / ** are supported")

    return visit(tree.body), names, denominators


def _source_expression(spec, read_bytes):
    """Read one declared scalar return from text. Do not import the module."""
    obj(spec, "implementation", {"file", "function"})
    path = string(spec.get("file"), "implementation.file")
    name = string(spec.get("function"), "implementation.function")
    if not path.lower().endswith(".py") or not name.isidentifier():
        raise ValueError("expected a Python source path and function name")
    data = read_bytes(path)
    if not isinstance(data, bytes) or len(data) > 65_536:
        raise ValueError("expected Python source up to 64 KiB")
    try:
        source = data.decode("utf-8-sig")
        module = ast.parse(source)
    except (SyntaxError, RecursionError, ValueError) as exc:
        raise ValueError("invalid UTF-8 Python implementation source") from exc
    functions = [
        n for n in module.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name
    ]
    if len(functions) != 1 or not isinstance(functions[0], ast.FunctionDef):
        raise ValueError("expected one named top-level scalar function")
    func = functions[0]
    args = func.args
    parameters = [_symbol(x.arg) for x in args.posonlyargs + args.args]
    body = func.body[1:] if ast.get_docstring(func) is not None else func.body
    if (
        func.decorator_list
        or args.defaults
        or args.kwonlyargs
        or args.vararg
        or args.kwarg
        or len(set(parameters)) != len(parameters)
        or len(body) != 1
        or not isinstance(body[0], ast.Return)
        or body[0].value is None
        or body[0].lineno != body[0].end_lineno
    ):
        raise ValueError("use a plain function with required arguments and a single one-line return")
    expression = ast.get_source_segment(source, body[0].value)
    return expression, {**spec, "line": body[0].lineno, "parameters": parameters, "sha256": sha(data)}


def _fold(tree, leaf, combine):
    if not isinstance(tree, tuple):
        return leaf(tree)
    op, left, right = tree
    a = _fold(left, leaf, combine)
    b = right if op == "**" else _fold(right, leaf, combine)
    return combine(op, a, b)


_MATH = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv, "**": operator.pow}


def _calculate(tree, inputs):
    def apply(op, a, b):
        if op == "/" and b == 0 or op == "**" and b < 0 and a == 0:
            raise ZeroDivisionError
        value = _MATH[op](a, b)
        if value and abs(value.adjusted()) > 280:
            raise ValueError("expression out of supported numeric range")
        return value

    try:
        return _fold(tree, lambda x: inputs[x] if isinstance(x, str) else x, apply)
    except ZeroDivisionError:
        return None


class _NotPolynomial(Exception):
    pass


def _polynomial(tree):
    """Canonical monomials with exact rational coefficients, within hard bounds."""

    def leaf(x):
        return {(x,): Fraction(1)} if isinstance(x, str) else ({(): Fraction(x)} if x else {})

    def apply(op, a, b):
        if op in ("+", "-"):
            out = a.copy()
            for key, value in b.items():
                out[key] = _MATH[op](out.get(key, 0), value)
        elif op == "*":
            out = {}
            for left, v in a.items():
                for right, w in b.items():
                    if len(left) + len(right) > 12 or len(out) > 64:
                        raise _NotPolynomial
                    key = tuple(sorted(left + right))
                    out[key] = out.get(key, 0) + v * w
        elif op == "/" and set(b) == {()}:
            out = {key: value / b[()] for key, value in a.items()}
        elif op == "**" and b > 0:
            out = a
            for _ in range(b - 1):
                out = apply("*", out, a)
        else:
            raise _NotPolynomial
        if len(out) > 64 or any(
            max(v.numerator.bit_length(), v.denominator.bit_length()) > 1024 for v in out.values()
        ):
            raise _NotPolynomial
        return {k: v for k, v in out.items() if v}

    try:
        return _fold(tree, leaf, apply)
    except _NotPolynomial:
        return None


def _vector(v, required, formulas, tolerance, loc, findings):
    obj(v, loc, {"inputs", "expected", "boundary"})
    supplied = obj(v.get("inputs"), loc + ".inputs")
    if set(supplied) != required or type(v.get("boundary", False)) is not bool:
        raise ValueError(f"{loc} needs exactly the input symbols and an optional boolean boundary")
    inputs = {key: number(value, key) for key, value in supplied.items()}
    actual = [_calculate(tree, inputs) for tree in formulas]
    has_target = "expected" in v
    target = actual[0]
    if has_target:
        target = None if v["expected"] == "undefined" else number(v["expected"], "expected")
    unexpected_zero = None in actual and not (has_target and target is None)
    checks = actual + [target]
    matches = all(v is None for v in checks) if None in checks else max(checks) - min(checks) <= tolerance
    if unexpected_zero:
        findings.append(
            finding(
                "EQUATION_ZERO",
                "major",
                loc,
                "A denominator evaluates to zero.",
                "Verify the stated domain and the implementation's behavior at this boundary.",
            )
        )
    if not matches:
        findings.append(
            finding(
                "EQUATION_VECTOR",
                "major",
                loc,
                "The vector and expressions disagree.",
                "Compare units, signs, grouping, normalization and the domain in the original code.",
            )
        )
    status = "match" if has_target or len(actual) > 1 else "computed"
    if unexpected_zero or not matches:
        status = "mismatch"
    result = {"boundary": v.get("boundary", False), "status": status}
    for key, value in zip(("computed", "implementation"), actual, strict=False):
        result[key] = "undefined" if value is None else numeric_json(value)
    if has_target:
        result["expected"] = v["expected"]
    return result


def _equation(eq, registry, units, findings, read_bytes):
    loc = "equations." + eq["id"]
    obj(
        eq,
        loc,
        {"id", "number", "lhs", "rhs", "implementation", "vectors", "domain", "proof_steps", "abs_tol"},
    )
    lhs = _symbol(eq.get("lhs"))
    tolerance = number(eq.get("abs_tol", "1e-12"), "abs_tol")
    if tolerance < 0:
        raise ValueError("abs_tol must be nonnegative")
    formulas, operands, denominators = [], set(), []
    dimensions = "match"
    source = None
    for field in ("rhs", "implementation"):
        if field == "implementation" and field not in eq:
            continue
        text = eq.get(field)
        if field == "implementation" and isinstance(text, dict):
            text, source = _source_expression(text, read_bytes)
        tree, names, divisors = _parse(text)
        if source and names - set(source["parameters"]):
            raise ValueError("implementation uses a non-parameter symbol")
        formulas.append(tree)
        operands.update(names)
        denominators.extend(divisors)
        try:
            dim = _fold(tree, lambda x: units.get(x) if isinstance(x, str) else _UNITS["1"], _dim)
            if _dim("+", units.get(lhs), dim) is None and dimensions == "match":
                dimensions = "not_checked"
        except _DimensionIssue as issue:
            if dimensions != "mismatch":
                dimensions = str(issue)
            mismatch = str(issue) == "mismatch"
            findings.append(
                finding(
                    "EQUATION_DIMENSION" if mismatch else "EQUATION_SCALE",
                    "major" if mismatch else "review",
                    loc + "." + field,
                    "Inconsistent dimensions." if mismatch else "Different unit scales.",
                    "Check the units of each term and any explicit conversion factors.",
                )
            )
    for name in sorted(operands | {lhs}):
        registry.setdefault(name, {"used_by": []})["used_by"].append(eq["id"])
    if "domain" in eq:
        string(eq["domain"], loc + ".domain")
    divisors = [_polynomial(term) for term in denominators]
    if {} in divisors:
        findings.append(
            finding(
                "EQUATION_ZERO",
                "major",
                loc,
                "A denominator is identically zero.",
                "Reconcile the formula with its source.",
            )
        )
    elif "domain" not in eq and any(p is None or set(p) != {()} for p in divisors):
        findings.append(
            finding(
                "EQUATION_DOMAIN",
                "review",
                loc,
                "A denominator may be zero.",
                "Document the permitted inputs and check an explicit zero case.",
            )
        )
    comparison = "not_supplied"
    if len(formulas) > 1:
        a, b = map(_polynomial, formulas)
        if a is None or b is None:
            comparison = "identical_expression" if formulas[0] == formulas[1] else "unsupported"
        else:
            comparison = "same_polynomial" if a == b else "different_polynomial"
        if comparison == "different_polynomial":
            findings.append(
                finding(
                    "EQUATION_IMPLEMENTATION",
                    "major",
                    loc,
                    "Expressions differ as unrestricted scalar polynomials.",
                    "Review the implementation expression and any restricted input domain.",
                )
            )
    vectors = [
        _vector(v, operands, formulas, tolerance, f"{loc}.vectors[{i}]", findings)
        for i, v in enumerate(rows(eq.get("vectors", []), loc + ".vectors", 64))
    ]
    if operands and not any(not v["boundary"] for v in vectors):
        findings.append(
            finding(
                "EQUATION_NORMAL",
                "review",
                loc,
                "No ordinary vector supplied.",
                "Check a representative in-domain input and its expected output.",
            )
        )
    if operands and not any(v["boundary"] for v in vectors):
        findings.append(
            finding(
                "EQUATION_BOUNDARY",
                "review",
                loc,
                "No boundary vector supplied.",
                "Choose and label a meaningful edge case from the actual domain.",
            )
        )
    for i, step in enumerate(rows(eq.get("proof_steps", []), loc + ".proof_steps", 100)):
        obj(step, loc, {"claim", "reason"})
        string(step.get("claim"), loc + ".claim")
        if "reason" not in step or step["reason"] == "":
            findings.append(
                finding(
                    "PROOF_REASON",
                    "review",
                    f"{loc}.proof_steps[{i}]",
                    "No justification supplied for this step.",
                    "State the assumption, derivation or cited result. Check it manually.",
                )
            )
        else:
            string(step["reason"], loc + ".reason")
    return {
        "id": eq["id"],
        "number": eq["number"],
        "lhs": lhs,
        "inputs": sorted(operands),
        "dimensions": dimensions,
        "comparison": comparison,
        "implementation_source": source,
        "vectors": vectors,
    }


def _label(value):
    if type(value) is int and value > 0:
        value = str(value)
    return ident(value, "equation number")


def audit_equations(spec, findings, read_bytes):
    symbols = obj(spec.get("symbols", {}), "symbols")
    refs = spec.get("references", [])
    if len(symbols) > 256 or not isinstance(refs, list) or len(refs) > 1000:
        raise ValueError("expected at most 256 symbols and an array of at most 1000 references")
    registry, units = {}, {}
    for name, item in symbols.items():
        loc = "symbols." + _symbol(name)
        obj(item, loc, {"definition", "unit"})
        registry[name] = {**item, "used_by": []}
        if "definition" in item and item["definition"] != "":
            string(item["definition"], loc + ".definition")
        else:
            findings.append(
                finding(
                    "SYMBOL_DEFINITION",
                    "review",
                    loc,
                    "Definition missing.",
                    "Define the symbol near its first use.",
                )
            )
        if "unit" in item:
            units[name] = unit(item["unit"])
        else:
            findings.append(
                finding(
                    "SYMBOL_UNIT",
                    "review",
                    loc,
                    "No unit supplied.",
                    "Specify the unit or 1 for a dimensionless quantity.",
                )
            )
    equations = index(spec.get("equations", []), "equations", 64)
    numbers = Counter(_label(eq.get("number")) for eq in equations.values())
    referenced = {_label(item) for item in refs}
    output = []
    for eq in equations.values():
        label = _label(eq.get("number"))
        loc = "equations." + eq["id"]
        if numbers[label] > 1:
            findings.append(
                finding(
                    "EQUATION_DUPLICATE",
                    "major",
                    loc,
                    f"Equation {label} is ambiguous.",
                    "Reconcile duplicate numbers and update their references.",
                )
            )
        if label not in referenced:
            findings.append(
                finding(
                    "EQUATION_UNUSED",
                    "review",
                    loc,
                    f"No reference to equation {label} supplied.",
                    "Verify its role and link the text to the correct equation.",
                )
            )
        output.append(_equation(eq, registry, units, findings, read_bytes))
    for label in sorted(referenced - numbers.keys()):
        findings.append(
            finding(
                "EQUATION_REFERENCE",
                "major",
                "references",
                f"No equation numbered {label}.",
                "Verify the source numbering and update the reference.",
            )
        )
    for name, item in registry.items():
        if name not in symbols:
            findings.append(
                finding(
                    "SYMBOL_UNDEFINED",
                    "major",
                    "symbols." + name,
                    "Symbol not in register.",
                    "Check notation and case, then record the definition and unit.",
                )
            )
        elif not item["used_by"]:
            findings.append(
                finding(
                    "SYMBOL_UNUSED",
                    "review",
                    "symbols." + name,
                    "No equation uses this symbol.",
                    "Check the equation inventory and non-equation uses before removing it.",
                )
            )
    return registry, output

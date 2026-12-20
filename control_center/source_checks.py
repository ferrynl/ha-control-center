"""Read-only static checks for the Python source shipped with Control Center."""
import ast
from pathlib import Path
import tokenize


RULES = {
    "dynamic-sql": "SQL passed to the database is assembled at runtime. Review query parameters and identifiers.",
    "tls-verification-disabled": "Certificate or hostname verification is explicitly disabled.",
    "subprocess-shell": "A subprocess explicitly enables shell interpretation.",
    "world-writable-mode": "A filesystem operation grants write permission to everyone.",
}


def matches(node):
    if isinstance(node, ast.Assign):
        value = node.value
        cert_none = (
            isinstance(value, ast.Attribute) and value.attr == "CERT_NONE"
            and isinstance(value.value, ast.Name) and value.value.id == "ssl"
        ) or (isinstance(value, ast.Constant) and type(value.value) is int and value.value == 0)
        disabled = isinstance(value, ast.Constant) and value.value is False
        for target in node.targets:
            if isinstance(target, ast.Attribute) and (
                (target.attr == "verify_mode" and cert_none)
                or (target.attr == "check_hostname" and disabled)
            ):
                yield "tls-verification-disabled"
                break

    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return
    name = node.func.attr
    owner = node.func.value.id if isinstance(node.func.value, ast.Name) else None
    flags = {kw.arg: kw.value for kw in node.keywords}
    if name in {"execute", "executemany", "executescript"} and node.args:
        query = node.args[0]
        if (
            isinstance(query, ast.JoinedStr)
            or isinstance(query, ast.BinOp) and isinstance(query.op, (ast.Add, ast.Mod))
            or isinstance(query, ast.Call) and isinstance(query.func, ast.Attribute)
            and query.func.attr in {"format", "format_map"}
        ):
            yield "dynamic-sql"
    if owner == "ssl" and name == "_create_unverified_context":
        yield "tls-verification-disabled"
    if owner == "subprocess" and name in {"run", "Popen", "call", "check_call", "check_output"}:
        shell = flags.get("shell")
        if isinstance(shell, ast.Constant) and shell.value is True:
            yield "subprocess-shell"
    if name in {"chmod", "mkdir", "makedirs"}:
        mode = flags.get("mode")
        index = 1 if owner == "os" else 0
        if mode is None and len(node.args) > index:
            mode = node.args[index]
        if isinstance(mode, ast.Constant) and type(mode.value) is int and mode.value & 0o002:
            yield "world-writable-mode"


def scan(root: Path):
    findings, errors = [], []
    scanned = 0
    for path in sorted(root.glob("*.py")):
        filename = f"control_center/{path.name}"
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 512 * 1024:
                errors.append(filename)
                continue
            with tokenize.open(path) as source:
                tree = ast.parse(source.read(), filename=filename)
        except (OSError, UnicodeError, SyntaxError, ValueError, RecursionError):
            errors.append(filename)
            continue
        scanned += 1
        for node in ast.walk(tree):
            for rule in matches(node):
                findings.append({
                    "rule": rule, "file": filename, "line": node.lineno, "message": RULES[rule],
                })
    findings.sort(key=lambda row: (row["file"], row["line"], row["rule"]))
    return {"scanned": scanned, "errors": errors, "rules": len(RULES), "findings": findings}

"""Static Python call references. A reference is (import module, dotted symbol).

An empty module denotes the file containing the reference. Relative imports
retain their leading dots so uploaded files need only a project-relative path.
"""
import ast
from bisect import bisect_left, bisect_right
from functools import lru_cache
from pathlib import PurePosixPath


class SourceReferences(ast.NodeVisitor):
    def __init__(self, tree):
        self.exports = {}
        self.scopes = [self.exports]
        self.prefix = ""
        self.class_scope = None
        self.calls = []
        self.definitions = {}
        self.visit(tree)
        self.calls.sort()
        self.lines = [line for line, _ in self.calls]

    def reference(self, expr):
        if isinstance(expr, ast.Name):
            for scope in reversed(self.scopes):
                if expr.id in scope:
                    return scope[expr.id]
            return ("", expr.id)
        if isinstance(expr, ast.Attribute):
            receiver = expr.value.func if isinstance(expr.value, ast.Call) else expr.value
            base = self.reference(receiver)
            if base:
                module, name = base
                return module, ".".join(filter(None, (name, expr.attr)))
        return None

    def visit_Call(self, node):
        target = self.reference(node.func)
        if target:
            self.calls.append((node.lineno, target))
        self.generic_visit(node)

    def visit_Import(self, node):
        for item in node.names:
            name = item.asname or item.name.split(".")[0]
            self.scopes[-1][name] = (item.name if item.asname else name, "")

    def visit_ImportFrom(self, node):
        module = "." * node.level + (node.module or "")
        for item in node.names:
            if item.name == "*":
                self.exports.setdefault("*", []).append(module)
            else:
                self.scopes[-1][item.asname or item.name] = (module, item.name)

    def visit_Assign(self, node):
        self.visit(node.value)
        # A constructor call can supply the receiver for a subsequent method.
        value = node.value.func if isinstance(node.value, ast.Call) else node.value
        ref = self.reference(value)
        for target in node.targets:
            if isinstance(target, ast.Name):
                self.scopes[-1][target.id] = ref
                if (target.id == "__all__" and self.scopes[-1] is self.exports
                        and isinstance(node.value, (ast.Tuple, ast.List))
                        and all(isinstance(e, ast.Constant) and isinstance(e.value, str)
                                for e in node.value.elts)):
                    self.exports["*public"] = [e.value for e in node.value.elts]

    def visit_AnnAssign(self, node):
        if node.value:
            self.visit(node.value)
        if isinstance(node.target, ast.Name):
            self.scopes[-1][node.target.id] = self.reference(node.annotation)

    def visit_definition(self, node):
        qualified = (self.prefix + "." if self.prefix else "") + node.name
        self.definitions[node.lineno] = qualified
        self.scopes[-1][node.name] = ("", qualified)
        previous = self.prefix, self.class_scope, self.scopes
        is_class = isinstance(node, ast.ClassDef)
        for expr in node.decorator_list:
            self.visit(expr)
        local = {}
        if not is_class:
            args = node.args
            positional = args.posonlyargs + args.args
            for arg in positional + args.kwonlyargs + [args.vararg, args.kwarg]:
                if arg:
                    local[arg.arg] = self.reference(arg.annotation)
            for expr in args.defaults + args.kw_defaults:
                if expr:
                    self.visit(expr)
            if self.class_scope and positional and not any(
                isinstance(d, ast.Name) and d.id == "staticmethod" for d in node.decorator_list
            ):
                local[positional[0].arg] = ("", self.prefix)
        parents = self.scopes[:-1] if self.class_scope else self.scopes
        self.prefix, self.class_scope, self.scopes = qualified, is_class, parents + [local]
        for stmt in node.body:
            self.visit(stmt)
        self.prefix, self.class_scope, self.scopes = previous

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = visit_definition

    def chunk_fields(self, entity):
        start = bisect_left(self.lines, entity.start_line)
        end = bisect_right(self.lines, entity.end_line)
        fields = {"call_refs": list(dict.fromkeys(ref for _, ref in self.calls[start:end]))}
        if entity.type in {"class", "function"} and entity.start_line in self.definitions:
            fields["qualified_name"] = self.definitions[entity.start_line]
        return fields


def read_references(file_path):
    try:
        with open(file_path, encoding="utf-8-sig") as source:
            return SourceReferences(ast.parse(source.read()))
    except (SyntaxError, ValueError, RecursionError):
        # The existing tree-sitter index also accepts partially edited files.
        return None


def module_paths(caller, module):
    level = len(module) - len(module.lstrip("."))
    parts = module[level:].split(".") if module[level:] else []
    if level:
        parents = PurePosixPath(caller).parent.parts
        if level > len(parents):
            return
        roots = [parents[:len(parents) - level + 1]]
    else:
        roots = [("src",), ()] if caller.startswith("src/") else [(), ("src",)]
    for root in roots:
        path = "/".join((*root, *parts))
        if path:
            yield path + "/__init__.py"
            yield path + ".py"


def resolve_calls(chunk, load_file):
    """Resolve direct calls using lazily loaded project files, including re-exports."""
    @lru_cache(maxsize=None)
    def file_symbols(path):
        chunks = list(load_file(path))
        definitions = {}
        exports = {}
        for item in chunks:
            meta = item["metadata"]
            if "qualified_name" in meta:
                definitions[meta["qualified_name"]] = item
            elif "call_refs" not in meta and not meta.get("parent") and meta.get("type") in {"function", "class"}:
                definitions[meta["identifier"]] = item
            if "module_exports" in meta:
                exports = meta["module_exports"]
        return definitions, exports, bool(chunks)

    def resolve(caller, module, name, seen, wildcard=False):
        key = caller, module, name
        if key in seen or not name:
            return None
        seen = seen | {key}
        paths = module_paths(caller, module) if module else [caller]
        for path in paths:
            definitions, exports, exists = file_symbols(path)
            if not exists:
                continue
            first, _, rest = name.partition(".")
            if wildcard:
                public = exports.get("*public")
                if (first.startswith("_") if public is None else first not in public):
                    return None
            if name in definitions:
                return definitions[name]
            binding = exports.get(first)
            if binding and tuple(binding) != ("", first):
                target_module, prefix = binding
                target = resolve(path, target_module, ".".join(filter(None, (prefix, rest))), seen)
                if target:
                    return target
            for imported in reversed(exports.get("*", [])):
                target = resolve(path, imported, name, seen, wildcard=True)
                if target:
                    return target
            if path.endswith("/__init__.py") and rest:
                return resolve(path, "." + first, rest, seen)
            return None
        # A namespace package may have no indexed __init__.py.
        first, _, rest = name.partition(".")
        if module and rest:
            child = module + ("" if module.endswith(".") else ".") + first
            return resolve(caller, child, rest, seen)
        return None

    meta = chunk["metadata"]
    found = {}
    for module, name in meta["call_refs"]:
        target = resolve(meta["src_file"], module, name, set())
        if target:
            key = target["metadata"]["src_file"], target["chunk_id"]
            if key != (meta["src_file"], chunk["chunk_id"]):
                found[key] = target
    return list(found.values())

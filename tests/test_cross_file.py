import ast
import unittest
from types import SimpleNamespace

from Rag.cross_file import SourceReferences, resolve_calls


def index(source, path):
    tree = ast.parse(source)
    refs = SourceReferences(tree)
    chunks = []
    # Import-only package initializers also have an indexed entity.
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            kind = "function"
        elif isinstance(node, ast.ClassDef):
            kind = "class"
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            kind = "import"
        else:
            continue
        entity = SimpleNamespace(type=kind, start_line=node.lineno, end_line=node.end_lineno)
        metadata = dict(src_file=path, **refs.chunk_fields(entity))
        if not chunks:
            metadata["module_exports"] = refs.exports
        chunks.append({"chunk_id": str(node.lineno), "metadata": metadata})
    return chunks


class CrossFileTests(unittest.TestCase):
    def targets(self, source, extra=None, path="src/pkg/main.py"):
        files = {
            "src/pkg/lib.py": "def run(): pass\nclass Worker:\n    def work(self): pass",
            "src/pkg/__init__.py": "from .lib import run as exported",
            path: source,
            **(extra or {}),
        }
        project = {p: index(s, p) for p, s in files.items()}
        caller = next(c for c in project[path] if c["metadata"].get("qualified_name") == "caller")
        related = resolve_calls(caller, lambda p: iter(project.get(p, [])))
        return [(c["metadata"]["src_file"], c["metadata"]["qualified_name"]) for c in related]

    def test_qualified_relative_alias_and_reexport_deduplicate(self):
        source = """import pkg.lib
def caller():
    from .lib import run as launch
    from pkg import exported
    pkg.lib.run()
    launch()
    exported()
"""
        self.assertEqual(self.targets(source), [("src/pkg/lib.py", "run")])

    def test_receiver_methods_and_scope(self):
        source = """from pkg.lib import Worker as W, run
def caller(run):
    obj = W()
    obj.work()
    run()
"""
        self.assertEqual(self.targets(source), [("src/pkg/lib.py", "Worker"),
                                                ("src/pkg/lib.py", "Worker.work")])

    def test_namespace_package_and_nested_relative_import(self):
        self.assertEqual(self.targets("from .. import lib as x\ndef caller(): x.run()",
                                      {"src/pkg/__init__.py": ""}, path="src/pkg/sub/main.py"),
                         [("src/pkg/lib.py", "run")])

    def test_local_definition_overrides_import(self):
        self.assertEqual(self.targets("from .lib import run\ndef run(): pass\ndef caller(): run()"),
                         [("src/pkg/main.py", "run")])

    def test_cyclic_reexports_and_external_modules(self):
        files = {"src/pkg/a.py": "from .b import loop", "src/pkg/b.py": "from .a import loop"}
        self.assertEqual(self.targets("from .a import loop\nimport os\ndef caller(): loop(); os.getcwd()",
                                      files), [])

    def test_wildcard_respects_literal_all(self):
        files = {"src/pkg/api.py": "__all__ = ['public']\ndef public(): pass\ndef hidden(): pass"}
        source = "from .api import *\ndef caller(): public(); hidden()"
        self.assertEqual(self.targets(source, files), [("src/pkg/api.py", "public")])

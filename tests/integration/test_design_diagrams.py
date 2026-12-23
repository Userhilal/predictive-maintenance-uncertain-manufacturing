"""The design diagrams must keep describing the real code."""
import ast
import re

from dashboard import platform_api
from src.rag.library import Library
from src.registry import ROOT
from src.store import TRANSITIONS, Store

TEXT = (ROOT / "docs/architecture/uml.md").read_text(encoding="utf-8")


def diagram(kind):
    return re.search(rf"```mermaid\n{kind}\n(.*?)```", TEXT, re.S).group(1)


def test_every_class_and_method_exists():
    known = {}
    for folder in ("src", "dashboard"):
        for path in (ROOT / folder).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ClassDef):
                    known.setdefault(node.name, {}).update(
                        {item.name: [arg.arg for arg in [*item.args.args, *item.args.kwonlyargs]] for item in node.body if isinstance(item, ast.FunctionDef)})
    classes = re.findall(r"class (\w+) \{(.*?)\n  \}", diagram("classDiagram"), re.S)
    assert len(classes) == 11
    for name, body in classes:
        for method, arguments in re.findall(r"\+(\w+)\((.*?)\)", body):
            assert method in known[name], f"{name}.{method}"
            assert set(filter(None, arguments.split(", "))) <= set(known[name][method]), f"{name}.{method}({arguments})"


def test_every_table_and_column_exists(tmp_path):
    store = Store(tmp_path / "app" / "maintenance.sqlite3")
    Library(store)
    tables = re.findall(r"^  (\w+) \{(.*?)\n  \}", diagram("erDiagram"), re.S | re.M)
    assert len(tables) == 8
    with store._open() as db:
        for table, body in tables:
            columns = {row[1]: row[2] for row in db.execute(f"PRAGMA table_info({table})")}
            for kind, column in re.findall(r"^\s+(\w+) (\w+)", body, re.M):
                assert columns.get(column) == kind, f"{table}.{column}"


def test_every_route_of_the_platform_is_documented():
    guide = (ROOT / "dashboard/README.md").read_text(encoding="utf-8")
    documented = set(re.findall(r"`((?:GET|POST) /api/[\w/-]+)", guide))
    assert {f"GET {path}" for path in platform_api.GET} | {f"POST {path}" for path in platform_api.POST} <= documented


def test_the_work_order_states_are_the_real_ones():
    drawn = {tuple(pair) for pair in re.findall(r"(\w+) --> (\w+)", diagram("stateDiagram-v2"))}
    assert drawn == {(start, end) for start, ends in TRANSITIONS.items() for end in ends}

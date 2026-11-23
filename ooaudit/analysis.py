"""AST-аналізатор об'єктного дизайну Python-проєкту.

Будує модель класів (успадкування, атрибути, методи, посилання на інші класи)
і рахує:
  * пакет Чидамбера-Кемерера (CK): WMC, DIT, NOC, CBO (Ca/Ce), RFC, LCOM (HS), LCOM4;
  * метрики Лоренца-Кіда: PIM, NMO, NMA, NMI, SIX;
  * проєктні коефіцієнти MOOD Абреу: MHF, AHF, MIF, AIF, POF, COF;
  * матрицю зв'язності (Coupling Matrix / DSM) класів.

Правила підрахунку (задокументовано у README):
  * зачеплення — статичні іменовані посилання на класи проєкту (успадкування,
    анотації типів, створення об'єктів, isinstance, виклики); CBO = |Ca U Ce|;
  * LCOM (cohesion_in_methods) — Henderson-Sellers LCOM* у діапазоні [0..1(2)],
    конструктор і dunder-методи не враховуються;
  * контракти (typing.Protocol / ABC лише з абстрактними методами) вважаються
    інтерфейсами: їх реалізація не збільшує DIT (як implements у Java);
  * NMO — перевизначення КОНКРЕТНИХ (не абстрактних) методів предків.
"""
from __future__ import annotations

import ast
import hashlib
import io
import tokenize
from collections import Counter, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

NEUTRAL_BASES = {"object", "ABC", "abc.ABC", "Protocol", "typing.Protocol", "Generic",
                 "typing.Generic", "ABCMeta"}
INTERFACE_BASES = {"ABC", "abc.ABC", "Protocol", "typing.Protocol"}


# --------------------------------------------------------------------------- model

def canonical_dump(node: object) -> str:
    """Відбиток AST, однаковий для Python 3.9-3.13.

    ast.dump() змінює формат між версіями (3.12 додав поле type_params, 3.13 перестав друкувати
    порожні поля), тож хеш класу для New Code рахується з власного канонічного дампу:
    порожні та None-поля пропускаються, атрибути позицій не враховуються."""
    if isinstance(node, ast.AST):
        parts = [f"{name}={canonical_dump(value)}" for name in node._fields
                 for value in [getattr(node, name, None)] if value is not None and value != []]
        return f"{type(node).__name__}({', '.join(parts)})"
    if isinstance(node, list):
        return "[" + ", ".join(canonical_dump(item) for item in node) + "]"
    return repr(node)

@dataclass
class MethodModel:
    name: str
    line: int
    complexity: int
    kind: str                                   # instance | static | class | property
    abstract: bool
    trivial: bool
    self_access: List[Tuple[str, bool, bool]]   # (attr, is_called, is_store)
    calls: List[Tuple[str, Optional[str]]]      # (call target text, self-method name or None)

    @property
    def dunder(self) -> bool:
        return self.name.startswith("__") and self.name.endswith("__")

    @property
    def public(self) -> bool:
        return not self.name.startswith("_")


@dataclass
class ClassModel:
    name: str
    module: str
    path: str
    line: int
    end_line: int
    base_texts: List[str]
    decorators: List[str]
    methods: Dict[str, MethodModel]
    class_attrs: List[str]
    refs: Counter
    source_hash: str
    metaclass_abc: bool = False
    project_bases: List[str] = field(default_factory=list)
    external_bases: List[str] = field(default_factory=list)
    is_interface: bool = False
    is_dataclass: bool = False

    @property
    def qualname(self) -> str:
        return f"{self.module}.{self.name}"

    @property
    def instance_attrs(self) -> List[str]:
        names = {a for m in self.methods.values() for a, _c, store in m.self_access if store}
        return sorted(names - set(self.methods))

    @property
    def attributes(self) -> List[str]:
        return sorted(set(self.class_attrs) | set(self.instance_attrs))


@dataclass
class ModuleModel:
    name: str
    path: str
    is_package: bool
    tree: ast.Module
    imports: Dict[str, str]
    class_names: List[str]
    ncloc: int
    complexity: int
    functions: int
    module_refs: Counter = field(default_factory=Counter)


# --------------------------------------------------------------------------- helpers
def cyclomatic(node: ast.AST) -> int:
    """McCabe: 1 + точки розгалуження (if/for/while/except/and/or/ternary/comprehension)."""
    score = 1
    for n in ast.walk(node):
        if isinstance(n, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.ExceptHandler)):
            score += 1
        elif isinstance(n, ast.BoolOp):
            score += len(n.values) - 1
        elif isinstance(n, ast.comprehension):
            score += 1 + len(n.ifs)
        elif type(n).__name__ == "match_case":
            score += 1
    return score


def dotted_name(node: ast.AST) -> Optional[str]:
    parts: List[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def _is_trivial(fn: ast.AST) -> bool:
    for stmt in fn.body:
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            continue                                  # docstring або `...`
        if isinstance(stmt, ast.Raise) and "NotImplementedError" in ast.unparse(stmt):
            continue
        return False
    return True


def _docstring_lines(tree: ast.AST) -> Set[int]:
    lines: Set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                lines.update(range(body[0].lineno, body[0].end_lineno + 1))
    return lines


def count_ncloc(source: str, tree: ast.AST) -> Set[int]:
    """Номери рядків, що містять код (без коментарів, порожніх рядків і docstring)."""
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
            tokenize.DEDENT, tokenize.ENCODING, tokenize.ENDMARKER}
    lines: Set[int] = set()
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type not in skip:
            lines.update(range(tok.start[0], tok.end[0] + 1))
    return lines - _docstring_lines(tree)


# --------------------------------------------------------------------------- reference collector
class _RefCollector(ast.NodeVisitor):
    def __init__(self, resolve: Callable[[str], Optional[str]]) -> None:
        self.resolve = resolve
        self.refs: Counter = Counter()

    def _string_annotation(self, node: Optional[ast.AST]) -> None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                self.visit(ast.parse(node.value, mode="eval"))
            except SyntaxError:
                pass

    def visit_arg(self, node: ast.arg) -> None:
        self._string_annotation(node.annotation)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._string_annotation(node.returns)
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self._string_annotation(node.annotation)
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        dotted = dotted_name(node)
        if dotted is None:
            self.generic_visit(node)
            return
        parts = dotted.split(".")
        for i in range(len(parts), 0, -1):
            target = self.resolve(".".join(parts[:i]))
            if target:
                self.refs[target] += 1
                return

    def visit_Name(self, node: ast.Name) -> None:
        target = self.resolve(node.id)
        if target:
            self.refs[target] += 1


# --------------------------------------------------------------------------- project model
class ProjectModel:
    def __init__(self, project_root: Path, source_dirs: Iterable[str], exclusions: Iterable[str] = ()) -> None:
        self.root = project_root
        self.modules: Dict[str, ModuleModel] = {}
        self.classes: Dict[str, ClassModel] = {}
        self.parse_errors: List[str] = []
        excluded = tuple(exclusions)
        for src in source_dirs:
            src_root = (project_root / src).resolve()
            for file in sorted(src_root.rglob("*.py")):
                rel_to_root = file.relative_to(project_root.resolve()).as_posix()
                if any(Path(rel_to_root).match(p) for p in excluded):
                    continue
                self._load_module(file, src_root, rel_to_root)
        self._link()

    # -- pass 1
    def _load_module(self, file: Path, src_root: Path, rel_path: str) -> None:
        source = file.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source, filename=rel_path)
        except SyntaxError as exc:
            self.parse_errors.append(f"{rel_path}: {exc}")
            return
        parts = list(file.relative_to(src_root).with_suffix("").parts)
        is_package = parts[-1] == "__init__"
        if is_package:
            parts = parts[:-1]
        name = ".".join(parts)
        imports: Dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname:
                        imports[alias.asname] = alias.name
                    else:
                        head = alias.name.split(".")[0]
                        imports[head] = head
            elif isinstance(node, ast.ImportFrom):
                base = self._absolute(name, is_package, node.module, node.level)
                for alias in node.names:
                    imports[alias.asname or alias.name] = f"{base}.{alias.name}" if base else alias.name
        functions = sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
        complexity = sum(cyclomatic(n) for n in ast.walk(tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
        module = ModuleModel(name, rel_path, is_package, tree, imports,
                             [n.name for n in tree.body if isinstance(n, ast.ClassDef)],
                             len(count_ncloc(source, tree)), complexity, functions)
        self.modules[name] = module

    @staticmethod
    def _absolute(module: str, is_package: bool, target: Optional[str], level: int) -> str:
        if level == 0:
            return target or ""
        package = module.split(".") if is_package else module.split(".")[:-1]
        package = package[: len(package) - (level - 1)] if level > 1 else package
        return ".".join(package + ([target] if target else []))

    # -- resolution
    def resolve(self, module: str, dotted: str, depth: int = 0) -> Optional[str]:
        if depth > 8 or module not in self.modules:
            return None
        mod = self.modules[module]
        head, _, rest = dotted.partition(".")
        if head in mod.class_names:
            return f"{module}.{head}" if not rest else None
        target = mod.imports.get(head)
        if target is None:
            return None
        return self.resolve_absolute(f"{target}.{rest}" if rest else target, depth + 1)

    def resolve_absolute(self, full: str, depth: int = 0) -> Optional[str]:
        parts = full.split(".")
        for i in range(len(parts) - 1, 0, -1):
            module = ".".join(parts[:i])
            if module in self.modules:
                return self.resolve(module, ".".join(parts[i:]), depth + 1)
        return None

    # -- pass 2
    def _link(self) -> None:
        for mod in self.modules.values():
            for node in mod.tree.body:
                if isinstance(node, ast.ClassDef):
                    cls = self._build_class(mod, node)
                    self.classes[cls.qualname] = cls
            collector = _RefCollector(lambda d, m=mod.name: self.resolve(m, d))
            for node in mod.tree.body:
                if not isinstance(node, (ast.ClassDef, ast.Import, ast.ImportFrom)):
                    collector.visit(node)
            mod.module_refs = collector.refs
        for cls in self.classes.values():
            for text in cls.base_texts:
                target = self.resolve(cls.module, text.split("[")[0])
                if target and target != cls.qualname:
                    cls.project_bases.append(target)
                elif text.split("[")[0] not in NEUTRAL_BASES:
                    cls.external_bases.append(text)
        for cls in self.classes.values():
            cls.is_interface = self._is_interface(cls)

    def _build_class(self, mod: ModuleModel, node: ast.ClassDef) -> ClassModel:
        methods: Dict[str, MethodModel] = {}
        class_attrs: List[str] = []
        for stmt in node.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                methods[stmt.name] = self._build_method(stmt)
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                if "ClassVar" not in ast.unparse(stmt.annotation):
                    class_attrs.append(stmt.target.id)
            elif isinstance(stmt, ast.Assign):
                class_attrs += [t.id for t in stmt.targets
                                if isinstance(t, ast.Name) and not t.id.startswith("__")]
        collector = _RefCollector(lambda d: self.resolve(mod.name, d))
        for base in node.bases:
            collector.visit(base)
        for stmt in node.body:
            collector.visit(stmt)
        for deco in node.decorator_list:
            collector.visit(deco)
        refs = collector.refs
        refs.pop(f"{mod.name}.{node.name}", None)
        digest = hashlib.sha1(canonical_dump(node).encode()).hexdigest()[:12]
        decorators = [ast.unparse(d) for d in node.decorator_list]
        meta_abc = any(k.arg == "metaclass" and "ABCMeta" in ast.unparse(k.value) for k in node.keywords)
        cls = ClassModel(node.name, mod.name, mod.path, node.lineno, node.end_lineno,
                         [ast.unparse(b) for b in node.bases], decorators, methods,
                         class_attrs, refs, digest, meta_abc)
        cls.is_dataclass = any(d.split("(")[0] in ("dataclass", "dataclasses.dataclass") for d in decorators)
        return cls

    @staticmethod
    def _build_method(fn: ast.AST) -> MethodModel:
        decos = [ast.unparse(d) for d in fn.decorator_list]
        kind = "instance"
        if "staticmethod" in decos:
            kind = "static"
        elif "classmethod" in decos:
            kind = "class"
        elif "property" in decos or any(d.endswith(".setter") for d in decos):
            kind = "property"
        abstract = any(d.split(".")[-1] == "abstractmethod" for d in decos)
        args = fn.args.posonlyargs + fn.args.args
        self_name = args[0].arg if args and kind != "static" else None
        called = {id(n.func) for n in ast.walk(fn) if isinstance(n, ast.Call)}
        access: List[Tuple[str, bool, bool]] = []
        calls: List[Tuple[str, Optional[str]]] = []
        for n in ast.walk(fn):
            if self_name and isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) \
                    and n.value.id == self_name:
                access.append((n.attr, id(n) in called, isinstance(n.ctx, ast.Store)))
            if isinstance(n, ast.Call):
                func = n.func
                if self_name and isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) \
                        and func.value.id == self_name:
                    calls.append((f"self.{func.attr}", func.attr))
                elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Call) \
                        and isinstance(func.value.func, ast.Name) and func.value.func.id == "super":
                    calls.append((f"super().{func.attr}", None))
                else:
                    calls.append((ast.unparse(func), None))
        return MethodModel(fn.name, fn.lineno, cyclomatic(fn), kind, abstract, _is_trivial(fn), access, calls)

    def _is_interface(self, cls: ClassModel) -> bool:
        declares = any(t.split("[")[0] in INTERFACE_BASES for t in cls.base_texts) or cls.metaclass_abc
        inherits = cls.project_bases and all(self._is_interface(self.classes[b]) for b in cls.project_bases)
        if not (declares or inherits) or cls.instance_attrs:
            return False
        behaviour = [m for m in cls.methods.values() if not m.dunder]
        return bool(behaviour) and all(m.abstract or m.trivial for m in behaviour)


# --------------------------------------------------------------------------- metrics
def _r(value: float, digits: int = 3) -> float:
    return round(float(value), digits)


class MetricsEngine:
    def __init__(self, model: ProjectModel) -> None:
        self.model = model
        self.classes = model.classes
        self._dit_cache: Dict[str, int] = {}

    # -- inheritance helpers
    def ancestors(self, qualname: str) -> List[str]:
        seen: List[str] = []
        queue = deque(self.classes[qualname].project_bases)
        while queue:
            current = queue.popleft()
            if current in seen:
                continue
            seen.append(current)
            queue.extend(self.classes[current].project_bases)
        return seen

    def descendants(self, qualname: str) -> List[str]:
        return [q for q in self.classes if qualname in self.ancestors(q)]

    def dit(self, qualname: str) -> int:
        if qualname in self._dit_cache:
            return self._dit_cache[qualname]
        cls = self.classes[qualname]
        depths = [] if cls.is_interface else [
            self.dit(b) for b in cls.project_bases if not self.classes[b].is_interface]
        if cls.external_bases and not cls.is_interface:
            depths.append(1)
        value = 1 + max(depths) if depths else 1
        self._dit_cache[qualname] = value
        return value

    def inherited_methods(self, qualname: str) -> Dict[str, Tuple[str, bool]]:
        """name -> (owner, is_abstract_or_contract) для методів усіх предків (найближчий виграє)."""
        result: Dict[str, Tuple[str, bool]] = {}
        for owner in self.ancestors(qualname):
            owner_cls = self.classes[owner]
            for name, method in owner_cls.methods.items():
                if name not in result and not method.dunder:
                    result[name] = (owner, method.abstract or owner_cls.is_interface)
        return result

    def inherited_attrs(self, qualname: str) -> Set[str]:
        attrs: Set[str] = set()
        for owner in self.ancestors(qualname):
            if not self.classes[owner].is_interface:
                attrs |= set(self.classes[owner].attributes)
        return attrs - set(self.classes[qualname].attributes)

    # -- per-class metrics
    def class_metrics(self) -> Dict[str, dict]:
        efferent = {q: set(c.refs) - {q} for q, c in self.classes.items()}
        afferent = {q: {d for d, refs in efferent.items() if q in refs} for q in self.classes}
        result: Dict[str, dict] = {}
        for q, cls in self.classes.items():
            own = [m for m in cls.methods.values() if not m.dunder]
            own_names = {m.name for m in own}
            inherited = self.inherited_methods(q)
            nmo = sorted(m.name for m in own if m.name in inherited and not inherited[m.name][1])
            nimpl = sorted(m.name for m in own if m.name in inherited and inherited[m.name][1])
            nma = sorted(m.name for m in own if m.name not in inherited)
            nmi = sorted(n for n, (_o, abstract) in inherited.items() if n not in own_names and not abstract)
            pim = sorted({m.name for m in own if m.public and m.kind in ("instance", "property")}
                         | {n for n in nmi if not n.startswith("_")
                            and self._method_kind(inherited[n][0], n) in ("instance", "property")})
            dit = self.dit(q)
            total_methods = len(own) + len(nmi)
            six = len(nmo) * dit / total_methods if total_methods else 0.0
            hs, lcom4 = self._cohesion(cls, set(inherited))
            known = set(cls.methods) | set(inherited)
            response = {target for m in cls.methods.values() for target, self_m in m.calls
                        if not (self_m and self_m in known)}
            ce, ca = efferent[q], afferent[q]
            coupled = ce | ca
            result[q] = {
                "wmc": sum(m.complexity for m in cls.methods.values()),
                "dit": dit,
                "noc": sum(1 for c in self.classes.values() if q in c.project_bases),
                "coupling_between_objects": len(coupled),
                "efferent_couplings": len(ce),
                "afferent_couplings": len(ca),
                "instability": _r(len(ce) / len(coupled), 2) if coupled else 0.0,
                "rfc": len(cls.methods) + len(response),
                "cohesion_in_methods": hs,
                "lcom4": lcom4,
                "pim": len(pim),
                "nmo": len(nmo),
                "nma": len(nma),
                "nmi": len(nmi),
                "nm_impl": len(nimpl),
                "six": _r(six, 3),
                "methods": len(cls.methods),
                "attributes": len(cls.attributes),
                "ncloc_class": 0,
                "_lists": {"efferent": sorted(ce), "afferent": sorted(ca), "overridden": nmo,
                           "implemented": nimpl, "added": nma, "inherited": nmi, "public_interface": pim},
            }
        return result

    def _method_kind(self, owner: str, name: str) -> str:
        return self.classes[owner].methods[name].kind

    @staticmethod
    def _cohesion(cls: ClassModel, inherited_names: Set[str]) -> Tuple[float, int]:
        methods = [m for m in cls.methods.values() if not m.dunder]
        attrs = set(cls.attributes)
        method_names = set(cls.methods) | inherited_names
        uses: Dict[str, Set[str]] = {}
        links: Dict[str, Set[str]] = {}
        own = {m.name for m in methods}
        for m in methods:
            uses[m.name] = {a for a, _c, _s in m.self_access if a in attrs and a not in method_names}
            links[m.name] = {a for a, _c, _s in m.self_access if a in own and a != m.name}
        # Henderson-Sellers LCOM*
        if len(methods) > 1 and attrs:
            mean_mu = sum(sum(1 for m in methods if a in uses[m.name]) for a in attrs) / len(attrs)
            hs = max(0.0, (mean_mu - len(methods)) / (1 - len(methods)))
        else:
            hs = 0.0
        # LCOM4 (Hitz & Montazeri): компоненти зв'язності графа методів
        parent = {m.name: m.name for m in methods}

        def find(x: str) -> str:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        names = list(parent)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if uses[a] & uses[b] or b in links[a] or a in links[b]:
                    parent[find(a)] = find(b)
        lcom4 = len({find(n) for n in names})
        return _r(hs, 3), lcom4

    # -- MOOD
    def mood(self, metrics: Dict[str, dict]) -> Dict[str, float]:
        md = mh = ad = ah = mi_sum = ma_sum = ai_sum = aa_sum = pof_num = pof_den = cof_num = 0
        for q, cls in self.classes.items():
            own = [m for m in cls.methods.values() if not m.dunder]
            md += len(own)
            mh += sum(1 for m in own if not m.public)
            attrs = cls.attributes
            ad += len(attrs)
            ah += sum(1 for a in attrs if a.startswith("_"))
            nmi = metrics[q]["nmi"]
            mi_sum += nmi
            ma_sum += len(own) + nmi
            ai = len(self.inherited_attrs(q))
            ai_sum += ai
            aa_sum += len(attrs) + ai
            pof_num += metrics[q]["nmo"] + metrics[q]["nm_impl"]
            pof_den += metrics[q]["nma"] * len(self.descendants(q))
            cof_num += len(set(metrics[q]["_lists"]["efferent"]) - set(cls.project_bases))
        tc = len(self.classes)

        def pct(a: float, b: float) -> float:
            return _r(100.0 * a / b, 1) if b else 0.0

        return {"mhf": pct(mh, md), "ahf": pct(ah, ad), "mif": pct(mi_sum, ma_sum),
                "aif": pct(ai_sum, aa_sum), "pof": pct(pof_num, pof_den),
                "cof": pct(cof_num, tc * tc - tc)}


# --------------------------------------------------------------------------- façade
def analyze(project_root: Path, sources: Iterable[str], exclusions: Iterable[str] = ()) -> dict:
    model = ProjectModel(project_root, sources, exclusions)
    engine = MetricsEngine(model)
    per_class = engine.class_metrics()
    mood = engine.mood(per_class)

    classes = []
    for q, cls in sorted(model.classes.items()):
        m = per_class[q]
        lists = m.pop("_lists")
        m["ncloc_class"] = 0
        classes.append({
            "qualname": q, "name": cls.name, "path": cls.path, "line": cls.line,
            "endLine": cls.end_line, "hash": cls.source_hash,
            "kind": "interface" if cls.is_interface else ("dataclass" if cls.is_dataclass else "class"),
            "bases": cls.project_bases + cls.external_bases, "metrics": m, **lists,
            "refCounts": dict(cls.refs),
        })

    files = []
    for mod in sorted(model.modules.values(), key=lambda x: x.path):
        own = [c for c in classes if c["path"] == mod.path]
        cls_complexity = sum(c["metrics"]["wmc"] for c in own)
        entry = {"path": mod.path, "module": mod.name, "ncloc": mod.ncloc, "complexity": mod.complexity,
                 "functions": mod.functions, "classes": len(own),
                 "complexity_in_classes": cls_complexity,
                 "class_complexity": _r(cls_complexity / len(own), 1) if own else 0.0,
                 "classNames": [c["name"] for c in own],
                 "moduleRefs": dict(mod.module_refs)}
        files.append(entry)

    order = sorted(classes, key=lambda c: (-c["metrics"]["coupling_between_objects"], c["name"]))
    index = {c["qualname"]: i for i, c in enumerate(order)}
    matrix = [[0] * len(order) for _ in order]
    for c in order:
        for target, count in c["refCounts"].items():
            if target in index:
                matrix[index[c["qualname"]]][index[target]] += count
    return {
        "classes": classes,
        "files": files,
        "mood": mood,
        "dsm": {"classes": [c["qualname"] for c in order], "matrix": matrix},
        "parseErrors": model.parse_errors,
    }

"""
VizArc Persistent Incremental Knowledge Graph & SHA-256 Cache (.vizarc/).
100% local, deterministic, zero paid services:
- Incremental SHA-256 file hashing (re-parses only changed/added files, prunes deleted files).
- Built-in Python AST extraction (classes, functions, docstrings, relative/absolute imports).
- Multi-modal extraction for JS/TS, Go, Rust, Java, SQL DDL tables/FKs, Markdown headings, and Compose/TOML configs.
- Pure-Python Label Propagation community clustering + god-node hub detection.
- Instant `query()` API and persistent IR snapshot rotation (`ir.prev.json` -> `ir.json`).
"""

import ast
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

IGNORE_DIRS = {
    ".git", ".svn", ".vizarc", "node_modules", "venv", ".venv", "env",
    "__pycache__", "dist", "build", ".next", ".cache",
    ".idea", ".vscode", "target", "coverage", ".agents", ".agent", ".claude",
    "ci_out", "vizarc_out", "vizarc_pr_out", "test_vizarc_out",
}

SUPPORTED_CODE_EXTS = {".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs", ".java"}
SUPPORTED_DOC_EXTS = {".sql", ".md"}
SUPPORTED_CONFIG_NAMES = {"pyproject.toml", "package.json", "docker-compose.yml", "docker-compose.yaml"}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_python_ast(rel_file: str, text: str) -> Dict[str, Any]:
    """Extract classes, functions, docstring summary, and imports via Python's stdlib AST."""
    classes: List[str] = []
    functions: List[str] = []
    imports: Set[str] = set()
    summary = ""

    try:
        tree = ast.parse(text, filename=rel_file)
        summary = (ast.get_docstring(tree) or "").splitlines()[0].strip() if ast.get_docstring(tree) else ""
        pkg_parts = rel_file.replace("\\", "/").split("/")[:-1]

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                classes.append(node.name)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith("_"):
                    functions.append(node.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name.split(".")[0])
                    imports.add(alias.name.split(".")[-1])
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if node.level and node.level > 0:
                    up = node.level - 1
                    base_parts = pkg_parts[: max(0, len(pkg_parts) - up)]
                    if mod:
                        rel_target = "/".join(base_parts + mod.split("."))
                        imports.add(rel_target)
                        imports.add(mod.split(".")[-1])
                    else:
                        for alias in node.names:
                            rel_target = "/".join(base_parts + [alias.name])
                            imports.add(rel_target)
                            imports.add(alias.name)
                elif mod:
                    imports.add(mod.replace(".", "/"))
                    imports.add(mod.split(".")[0])
                    imports.add(mod.split(".")[-1])
    except SyntaxError:
        # Fallback regex if file has non-standard syntax
        for m1, m2 in re.findall(r"^(?:from\s+\.*([a-zA-Z0-9_\.]+)\s+import|import\s+([a-zA-Z0-9_\.]+))", text, re.MULTILINE):
            raw = (m1 or m2).strip(".")
            if raw:
                imports.add(raw.split(".")[-1])
                imports.add(raw.split(".")[0])

    return {
        "kind": "python",
        "classes": sorted(set(classes))[:20],
        "functions": sorted(set(functions))[:30],
        "tables": [],
        "headings": [],
        "summary": summary[:160],
        "imports": sorted(imports),
    }


def _parse_other_file(rel_file: str, ext: str, filename: str, text: str) -> Dict[str, Any]:
    """Deterministic parser for JS/TS, Go, Rust, Java, SQL DDL, Markdown, and configs."""
    imports: Set[str] = set()
    classes: List[str] = []
    functions: List[str] = []
    tables: List[str] = []
    headings: List[str] = []
    summary = ""

    if ext in (".js", ".ts", ".jsx", ".tsx"):
        kind = "javascript"
        for m1, m2 in re.findall(r"(?:import\s+.*?from\s+['\"]([^'\"]+)['\"]|require\(['\"]([^'\"]+)['\"]\))", text):
            target = m1 or m2
            if target.startswith("."):
                norm_target = os.path.normpath(os.path.join(os.path.dirname(rel_file), target)).replace("\\", "/")
                imports.add(norm_target)
            else:
                imports.add(target)
        functions = sorted(set(re.findall(r"(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z0-9_]+)", text)))[:25]
        classes = sorted(set(re.findall(r"class\s+([a-zA-Z0-9_]+)", text)))[:15]
    elif ext == ".go":
        kind = "go"
        for block, single in re.findall(r"import\s+(?:\(\s*([^)]+)\s*\)|['\"]([^'\"]+)['\"])", text):
            for line in (block or single).splitlines():
                clean = line.strip().strip('"')
                if clean:
                    imports.add(clean.split("/")[-1])
        functions = sorted(set(re.findall(r"func\s+(?:\([^)]+\)\s*)?([A-Za-z0-9_]+)\s*\(", text)))[:25]
    elif ext == ".rs":
        kind = "rust"
        for mod in re.findall(r"use\s+(?:crate|super)::([a-zA-Z0-9_]+)", text):
            imports.add(mod)
        functions = sorted(set(re.findall(r"fn\s+([a-zA-Z0-9_]+)\s*\(", text)))[:25]
        classes = sorted(set(re.findall(r"(?:struct|enum|trait)\s+([A-Za-z0-9_]+)", text)))[:15]
    elif ext == ".java":
        kind = "java"
        for imp in re.findall(r"^import\s+(?:static\s+)?([a-zA-Z0-9_\.]+);", text, re.MULTILINE):
            imports.add(imp.split(".")[-1])
        classes = sorted(set(re.findall(r"class\s+([A-Za-z0-9_]+)", text)))[:15]
    elif ext == ".sql":
        kind = "sql"
        tables = sorted(set(re.findall(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?([a-zA-Z0-9_\.]+)[`\"\]]?", text, re.IGNORECASE)))
        for ref in re.findall(r"REFERENCES\s+[`\"\[]?([a-zA-Z0-9_\.]+)[`\"\]]?", text, re.IGNORECASE):
            imports.add(ref.split(".")[-1])
        summary = f"SQL schema defining {len(tables)} table(s)" if tables else "SQL script"
    elif ext == ".md":
        kind = "markdown"
        headings = [h.strip() for h in re.findall(r"^#{1,3}\s+(.+)$", text, re.MULTILINE)][:12]
        summary = headings[0] if headings else ""
    else:
        kind = "config"
        if filename in ("docker-compose.yml", "docker-compose.yaml"):
            summary = "Docker Compose service topology"
            for svc in re.findall(r"^\s{2}([a-zA-Z0-9_-]+):\s*$", text, re.MULTILINE):
                if svc not in ("services", "volumes", "networks"):
                    classes.append(svc)
        else:
            summary = f"Project manifest ({filename})"

    return {
        "kind": kind,
        "classes": classes,
        "functions": functions,
        "tables": tables,
        "headings": headings,
        "summary": summary[:160],
        "imports": sorted(imports),
    }


def _detect_communities(nodes: List[str], adj: Dict[str, Set[str]]) -> Dict[str, int]:
    """
    Deterministic pure-Python Label Propagation clustering to group tightly coupled modules
    into communities without requiring external graph libraries.
    """
    undirected: Dict[str, Set[str]] = {n: set(adj.get(n, set())) for n in nodes}
    for u, nbrs in adj.items():
        for v in nbrs:
            undirected.setdefault(v, set()).add(u)

    labels = {n: idx for idx, n in enumerate(sorted(nodes))}
    ordered = sorted(nodes)

    for _ in range(10):
        changed = False
        for n in ordered:
            nbrs = undirected.get(n, set())
            if not nbrs:
                continue
            counts: Dict[int, int] = {}
            for nb in nbrs:
                lbl = labels[nb]
                counts[lbl] = counts.get(lbl, 0) + 1
            best_lbl = min(counts.keys(), key=lambda k: (-counts[k], k))
            if labels[n] != best_lbl:
                labels[n] = best_lbl
                changed = True
        if not changed:
            break

    # Renumber sequentially 0..K-1
    remap: Dict[int, int] = {}
    result: Dict[str, int] = {}
    for n in ordered:
        raw = labels[n]
        if raw not in remap:
            remap[raw] = len(remap)
        result[n] = remap[raw]
    return result


class GraphStore:
    """Manages incremental `.vizarc/` persistent graph cache and IR snapshot history."""

    def __init__(self, root_dir: str = "."):
        self.root_path = Path(root_dir).resolve()
        self.store_dir = self.root_path / ".vizarc"
        self.cache_file = self.store_dir / "cache.json"
        self.graph_file = self.store_dir / "graph.json"
        self.ir_file = self.store_dir / "ir.json"
        self.prev_ir_file = self.store_dir / "ir.prev.json"

    def _discover_files(self) -> List[Tuple[str, Path]]:
        discovered: List[Tuple[str, Path]] = []
        for root, dirs, files in os.walk(self.root_path):
            dirs[:] = sorted(d for d in dirs if d not in IGNORE_DIRS)
            rel_dir = os.path.relpath(root, self.root_path)
            for fname in sorted(files):
                ext = os.path.splitext(fname)[1].lower()
                if ext in SUPPORTED_CODE_EXTS or ext in SUPPORTED_DOC_EXTS or fname in SUPPORTED_CONFIG_NAMES:
                    rel_path = os.path.normpath(os.path.join(rel_dir, fname)).replace("\\", "/")
                    discovered.append((rel_path, Path(root) / fname))
        return discovered

    def sync(self, force_rebuild: bool = False) -> Dict[str, Any]:
        """
        Incrementally updates `.vizarc/cache.json` and `.vizarc/graph.json` using SHA-256 hashes.
        Returns the full persistent graph dict including `cache_stats`.
        """
        if not self.root_path.exists():
            raise FileNotFoundError(f"Directory not found: {self.root_path}")

        old_cache: Dict[str, Any] = {}
        if not force_rebuild and self.cache_file.exists():
            try:
                old_cache = json.loads(self.cache_file.read_text(encoding="utf-8")).get("files", {})
            except (json.JSONDecodeError, OSError):
                old_cache = {}

        new_cache: Dict[str, Any] = {}
        cached_hits = 0
        reparsed = 0

        for rel_file, full_path in self._discover_files():
            try:
                raw_bytes = full_path.read_bytes()
            except OSError:
                continue

            digest = _sha256_bytes(raw_bytes)
            prev_entry = old_cache.get(rel_file)
            if prev_entry and prev_entry.get("sha256") == digest:
                new_cache[rel_file] = prev_entry
                cached_hits += 1
                continue

            text = raw_bytes.decode("utf-8", errors="ignore")
            ext = os.path.splitext(rel_file)[1].lower()
            fname = os.path.basename(rel_file)
            parsed = _parse_python_ast(rel_file, text) if ext == ".py" else _parse_other_file(rel_file, ext, fname, text)
            parsed["sha256"] = digest
            parsed["bytes"] = len(raw_bytes)
            new_cache[rel_file] = parsed
            reparsed += 1

        deleted_count = len(set(old_cache.keys()) - set(new_cache.keys()))

        # Build module-level graph across code & SQL files
        code_nodes: Dict[str, str] = {}  # mod_name -> rel_file
        file_counts: Dict[str, int] = {}
        all_tables: Dict[str, str] = {}

        for rel_file, entry in new_cache.items():
            ext = os.path.splitext(rel_file)[1].lower()
            if ext in SUPPORTED_CODE_EXTS:
                mod_name = os.path.splitext(rel_file)[0]
                code_nodes[mod_name] = rel_file
                file_counts[ext] = file_counts.get(ext, 0) + 1
            for tbl in entry.get("tables", []):
                all_tables[tbl.lower()] = rel_file

        internal_adj: Dict[str, Set[str]] = {m: set() for m in code_nodes}
        for mod_name, rel_file in code_nodes.items():
            imports = new_cache[rel_file].get("imports", [])
            for tgt in imports:
                tgt_clean = tgt.strip("/")
                for cand in code_nodes:
                    if cand == mod_name:
                        continue
                    if (
                        cand == tgt_clean
                        or cand.endswith(f"/{tgt_clean}")
                        or os.path.basename(cand) == tgt_clean
                        or (tgt_clean.endswith("/__init__") and cand == tgt_clean[:-9])
                        or cand == f"{tgt_clean}/__init__"
                    ):
                        internal_adj[mod_name].add(cand)

        fan_in = {m: 0 for m in code_nodes}
        fan_out = {m: len(internal_adj[m]) for m in code_nodes}
        for src, targets in internal_adj.items():
            for tgt in targets:
                fan_in[tgt] = fan_in.get(tgt, 0) + 1

        # Cycle detection
        cycles: List[str] = []
        visited: Dict[str, bool] = {}
        rec_stack: Dict[str, bool] = {}

        def find_cycle(u: str, path: List[str]) -> None:
            visited[u] = True
            rec_stack[u] = True
            for v in sorted(internal_adj.get(u, [])):
                if not visited.get(v, False):
                    find_cycle(v, path + [v])
                elif rec_stack.get(v, False):
                    cycles.append(" -> ".join(path[path.index(v):] + [v]))
            rec_stack[u] = False

        for mod in sorted(code_nodes):
            if not visited.get(mod, False):
                find_cycle(mod, [mod])

        communities = _detect_communities(list(code_nodes.keys()), internal_adj)

        nodes_payload = []
        for mod in sorted(code_nodes):
            rel_file = code_nodes[mod]
            entry = new_cache[rel_file]
            nodes_payload.append({
                "id": mod,
                "file": rel_file,
                "kind": entry.get("kind", "code"),
                "community": communities.get(mod, 0),
                "fan_in": fan_in[mod],
                "fan_out": fan_out[mod],
                "total_coupling": fan_in[mod] + fan_out[mod],
                "classes": entry.get("classes", []),
                "functions": entry.get("functions", []),
                "summary": entry.get("summary", ""),
                "calls": sorted(internal_adj[mod]),
            })

        edges_payload = [
            {"from": src, "to": tgt}
            for src in sorted(internal_adj)
            for tgt in sorted(internal_adj[src])
        ]

        hotspots = sorted(
            [
                {
                    "module": m,
                    "fan_in": fan_in[m],
                    "fan_out": fan_out[m],
                    "total": fan_in[m] + fan_out[m],
                    "community": communities.get(m, 0),
                }
                for m in code_nodes
            ],
            key=lambda x: (-x["total"], x["module"]),
        )[:8]

        graph_payload = {
            "version": "1.0",
            "root_name": self.root_path.name,
            "cache_stats": {
                "total_files": len(new_cache),
                "cached_hits": cached_hits,
                "reparsed": reparsed,
                "deleted": deleted_count,
            },
            "file_types": file_counts,
            "total_modules": len(code_nodes),
            "community_count": len(set(communities.values())) if communities else 0,
            "circular_dependencies": cycles[:10],
            "has_cycles": len(cycles) > 0,
            "coupling_hotspots": hotspots,
            "tables": sorted(all_tables.keys()),
            "docs": [
                {"file": rf, "headings": ent.get("headings", []), "summary": ent.get("summary", "")}
                for rf, ent in sorted(new_cache.items())
                if ent.get("kind") in ("markdown", "sql", "config")
            ],
            "nodes": nodes_payload,
            "edges": edges_payload,
        }

        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file.write_text(json.dumps({"version": "1.0", "files": new_cache}, indent=2), encoding="utf-8")
        self.graph_file.write_text(json.dumps(graph_payload, indent=2), encoding="utf-8")
        return graph_payload

    def load_or_sync(self, refresh: bool = True) -> Dict[str, Any]:
        """Load persistent `.vizarc/graph.json`, or run an incremental SHA-256 sync."""
        if not refresh and self.graph_file.exists():
            try:
                return json.loads(self.graph_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                pass
        return self.sync(force_rebuild=False)

    def query(self, term: str, refresh: bool = True) -> Dict[str, Any]:
        """Query the persistent knowledge graph for modules, symbols, SQL tables, or callers."""
        graph = self.load_or_sync(refresh=refresh)
        q = term.strip().lower()
        nodes = graph.get("nodes", [])
        edges = graph.get("edges", [])

        inbound_map: Dict[str, List[str]] = {}
        for e in edges:
            inbound_map.setdefault(e["to"], []).append(e["from"])

        matches = []
        for n in nodes:
            haystack = " ".join([
                n["id"],
                n["file"],
                n.get("summary", ""),
                " ".join(n.get("classes", [])),
                " ".join(n.get("functions", [])),
            ]).lower()
            if q in haystack:
                matches.append({
                    **n,
                    "callers": sorted(inbound_map.get(n["id"], [])),
                })

        matching_tables = [t for t in graph.get("tables", []) if q in t.lower()]
        matching_docs = [
            d for d in graph.get("docs", [])
            if q in d["file"].lower() or q in " ".join(d.get("headings", [])).lower()
        ]

        return {
            "query": term,
            "root_name": graph.get("root_name"),
            "cache_stats": graph.get("cache_stats"),
            "match_count": len(matches),
            "matches": matches[:20],
            "tables": matching_tables,
            "docs": matching_docs[:10],
        }

    def save_ir_snapshot(self, ir: Dict[str, Any]) -> None:
        """Persist latest compiled IR to `.vizarc/ir.json`, rotating previous to `.vizarc/ir.prev.json`."""
        self.store_dir.mkdir(parents=True, exist_ok=True)
        new_txt = json.dumps(ir, indent=2)
        if self.ir_file.exists():
            old_txt = self.ir_file.read_text(encoding="utf-8")
            if old_txt != new_txt:
                self.prev_ir_file.write_text(old_txt, encoding="utf-8")
        self.ir_file.write_text(new_txt, encoding="utf-8")

    @staticmethod
    def render_markdown_report(graph: Dict[str, Any]) -> str:
        """Render a concise human & agent-readable `GRAPH_REPORT.md` from the persistent graph."""
        stats = graph.get("cache_stats", {})
        lines = [
            f"# VizArc Knowledge Graph Report — {graph.get('root_name', 'Project')}",
            "",
            f"- **Indexed Files:** {stats.get('total_files', 0)} (cached hits: {stats.get('cached_hits', 0)}, reparsed: {stats.get('reparsed', 0)})",
            f"- **Code Modules:** {graph.get('total_modules', 0)} | **Edges:** {len(graph.get('edges', []))} | **Communities:** {graph.get('community_count', 0)}",
            f"- **Circular Dependencies:** {len(graph.get('circular_dependencies', []))}",
            "",
            "## Top Hubs (God Nodes / Coupling Hotspots)",
            "",
            "| Module | Community | Fan-In | Fan-Out | Total |",
            "| :--- | :---: | :---: | :---: | :---: |",
        ]
        for h in graph.get("coupling_hotspots", []):
            lines.append(f"| `{h['module']}` | C{h.get('community', 0)} | {h['fan_in']} | {h['fan_out']} | {h['total']} |")

        if graph.get("circular_dependencies"):
            lines.extend(["", "## Circular Dependencies", ""])
            for cyc in graph["circular_dependencies"]:
                lines.append(f"- `{cyc}`")

        if graph.get("tables"):
            lines.extend(["", "## SQL Tables Detected", "", ", ".join(f"`{t}`" for t in graph["tables"])])

        return "\n".join(lines).strip() + "\n"

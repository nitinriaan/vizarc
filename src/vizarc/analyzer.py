"""
Codebase analyzer: scans local project repositories to extract architecture context,
diagnose dependency cycles/hotspots, and build deterministic offline Architecture IRs.
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .ir import validate_ir

IGNORE_DIRS = {
    ".git", ".svn", "node_modules", "venv", ".venv", "env",
    "__pycache__", "dist", "build", ".next", ".cache",
    ".idea", ".vscode", "target", "coverage", ".agents", ".agent", ".claude",
}

FRAMEWORK_INDICATORS = {
    "package.json": ["express", "next", "react", "vue", "nestjs", "prisma", "mongoose"],
    "requirements.txt": ["fastapi", "django", "flask", "sqlalchemy", "celery", "redis", "streamlit", "click"],
    "pyproject.toml": ["fastapi", "django", "flask", "sqlalchemy", "celery", "redis", "streamlit", "click", "google-genai", "pydantic"],
    "docker-compose.yml": ["postgres", "redis", "kafka", "rabbitmq", "mongo", "nginx"],
    "docker-compose.yaml": ["postgres", "redis", "kafka", "rabbitmq", "mongo", "nginx"],
    "go.mod": ["gin-gonic", "fiber", "echo", "gorm"],
    "Cargo.toml": ["axum", "actix-web", "tokio", "diesel", "sqlx"],
    "pom.xml": ["spring-boot", "hibernate"],
}


class CodebaseAnalyzer:
    def __init__(self, root_dir: str):
        self.root_path = Path(root_dir).resolve()

    def analyze(self) -> Dict[str, Any]:
        """Scans the directory and compiles an architecture summary."""
        if not self.root_path.exists():
            raise FileNotFoundError(f"Directory not found: {self.root_path}")

        tree_lines = []
        detected_frameworks = set()
        detected_infra = []

        for root, dirs, files in os.walk(self.root_path):
            dirs[:] = sorted(d for d in dirs if d not in IGNORE_DIRS)
            rel_dir = os.path.relpath(root, self.root_path)
            depth = 0 if rel_dir == "." else rel_dir.count(os.sep) + 1

            if depth < 3:
                indent = "  " * depth
                folder_name = os.path.basename(root)
                if folder_name and folder_name != "." and rel_dir != ".":
                    tree_lines.append(f"{indent}📁 {folder_name}/")

                for file in sorted(files):
                    tree_lines.append(f"{indent}  📄 {file}")
                    if file in ("Dockerfile", "docker-compose.yml", "docker-compose.yaml", "pyproject.toml"):
                        detected_infra.append(os.path.join(rel_dir, file).replace("\\", "/"))

                    if file in FRAMEWORK_INDICATORS:
                        file_path = os.path.join(root, file)
                        try:
                            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                                content = f.read().lower()
                            for kw in FRAMEWORK_INDICATORS[file]:
                                if kw in content:
                                    detected_frameworks.add(kw)
                        except OSError:
                            pass

        return {
            "root_name": self.root_path.name,
            "detected_frameworks": sorted(detected_frameworks),
            "detected_infra": detected_infra,
            "directory_tree": "\n".join(tree_lines[:120]),
        }

    def format_summary_for_prompt(self, analysis: Dict[str, Any]) -> str:
        """Formats analysis results into a prompt context block."""
        frameworks_str = ", ".join(analysis["detected_frameworks"]) or "Generic / Custom"
        infra_str = ", ".join(analysis["detected_infra"]) or "None detected"

        return (
            f"PROJECT NAME: {analysis['root_name']}\n"
            f"DETECTED TECH STACK / FRAMEWORKS: {frameworks_str}\n"
            f"INFRASTRUCTURE CONFIGS: {infra_str}\n\n"
            f"DIRECTORY STRUCTURE (Sampled):\n"
            f"{analysis['directory_tree']}\n"
        )

    def _scan_internal_graph(self) -> Dict[str, Any]:
        """Builds the internal module dependency graph across Python, JS/TS, Go, Rust, and Java."""
        module_deps: Dict[str, Set[str]] = {}
        all_modules: Set[str] = set()
        file_counts: Dict[str, int] = {}

        py_import_re = re.compile(r"^(?:from\s+\.*([a-zA-Z0-9_\.]+)\s+import|import\s+([a-zA-Z0-9_\.]+))", re.MULTILINE)
        js_import_re = re.compile(r"(?:import\s+.*?from\s+['\"]([^'\"]+)['\"]|require\(['\"]([^'\"]+)['\"]\))")
        go_import_re = re.compile(r"import\s+(?:\(\s*([^)]+)\s*\)|['\"]([^'\"]+)['\"])")
        rust_use_re = re.compile(r"use\s+(?:crate|super)::([a-zA-Z0-9_]+)")
        java_import_re = re.compile(r"^import\s+(?:static\s+)?([a-zA-Z0-9_\.]+);", re.MULTILINE)

        for root, dirs, files in os.walk(self.root_path):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            rel_dir = os.path.relpath(root, self.root_path)

            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext not in (".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs", ".java"):
                    continue

                rel_file = os.path.normpath(os.path.join(rel_dir, file)).replace("\\", "/")
                mod_name = os.path.splitext(rel_file)[0]
                all_modules.add(mod_name)
                module_deps.setdefault(mod_name, set())
                file_counts[ext] = file_counts.get(ext, 0) + 1

                file_path = os.path.join(root, file)
                try:
                    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()

                    if ext == ".py":
                        for m1, m2 in py_import_re.findall(content):
                            raw = (m1 or m2).strip(".")
                            if raw:
                                module_deps[mod_name].add(raw.split(".")[-1])
                                module_deps[mod_name].add(raw.split(".")[0])
                    elif ext in (".js", ".ts", ".jsx", ".tsx"):
                        for m1, m2 in js_import_re.findall(content):
                            target = m1 or m2
                            if target.startswith("."):
                                norm_target = os.path.normpath(os.path.join(os.path.dirname(rel_file), target)).replace("\\", "/")
                                module_deps[mod_name].add(norm_target)
                            else:
                                module_deps[mod_name].add(target)
                    elif ext == ".go":
                        for block, single in go_import_re.findall(content):
                            txt = block or single
                            for line in txt.splitlines():
                                clean = line.strip().strip('"')
                                if clean:
                                    module_deps[mod_name].add(clean.split("/")[-1])
                    elif ext == ".rs":
                        for mod in rust_use_re.findall(content):
                            module_deps[mod_name].add(mod)
                    elif ext == ".java":
                        for imp in java_import_re.findall(content):
                            module_deps[mod_name].add(imp.split(".")[-1])
                except OSError:
                    pass

        internal_adj: Dict[str, Set[str]] = {m: set() for m in all_modules}
        fan_in: Dict[str, int] = {m: 0 for m in all_modules}
        fan_out: Dict[str, int] = {m: 0 for m in all_modules}

        for src, targets in module_deps.items():
            for tgt in targets:
                matching = [
                    m for m in all_modules
                    if m == tgt or m.endswith(f"/{tgt}") or os.path.basename(m) == tgt
                ]
                for m in matching:
                    if m != src:
                        internal_adj[src].add(m)

        for src, targets in internal_adj.items():
            fan_out[src] = len(targets)
            for tgt in targets:
                fan_in[tgt] = fan_in.get(tgt, 0) + 1

        return {
            "all_modules": all_modules,
            "file_counts": file_counts,
            "internal_adj": internal_adj,
            "fan_in": fan_in,
            "fan_out": fan_out,
        }

    def diagnose(self) -> Dict[str, Any]:
        """
        Deep codebase diagnostic scan:
        discovers internal module dependencies, import cycles, coupling hotspots,
        and recommends the optimal diagram archetype.
        """
        graph = self._scan_internal_graph()
        all_modules = graph["all_modules"]
        internal_adj = graph["internal_adj"]
        fan_in = graph["fan_in"]
        fan_out = graph["fan_out"]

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
                    cycle_subpath = path[path.index(v):] + [v]
                    cycles.append(" -> ".join(cycle_subpath))
            rec_stack[u] = False

        for mod in sorted(all_modules):
            if not visited.get(mod, False):
                find_cycle(mod, [mod])

        hotspots = sorted(
            [
                {
                    "module": m,
                    "fan_in": fan_in[m],
                    "fan_out": fan_out[m],
                    "total": fan_in[m] + fan_out[m],
                }
                for m in all_modules
            ],
            key=lambda x: x["total"],
            reverse=True,
        )[:5]

        mods_str = " ".join(sorted(all_modules)).lower()
        recommended_archetype = "architecture"
        if any(kw in mods_str for kw in ["workflow", "pipeline", "etl", "task"]):
            recommended_archetype = "workflow"
        elif any(kw in mods_str for kw in ["stream", "event", "kafka", "queue"]):
            recommended_archetype = "dataflow"
        elif any(kw in mods_str for kw in ["models", "schema", "entities", "db"]):
            recommended_archetype = "erd"

        return {
            "root_name": self.root_path.name,
            "total_modules": len(all_modules),
            "file_types": graph["file_counts"],
            "circular_dependencies": cycles[:5],
            "has_cycles": len(cycles) > 0,
            "coupling_hotspots": hotspots,
            "recommended_archetype": recommended_archetype,
            "summary": (
                f"Analyzed {len(all_modules)} modules in {self.root_path.name}. "
                f"Found {len(cycles)} circular dependencies. "
                f"Top hotspot: {hotspots[0]['module'] if hotspots else 'None'}."
            ),
        }

    def build_offline_ir(self, archetype: Optional[str] = None) -> Dict[str, Any]:
        """
        Deterministically builds a repository-specific Canonical Architecture IR
        from static file structure, frameworks, and internal module dependencies
        without requiring any external LLM API key.
        """
        analysis = self.analyze()
        graph = self._scan_internal_graph()
        diag = self.diagnose()

        all_modules = sorted(graph["all_modules"])
        internal_adj = graph["internal_adj"]
        fan_in = graph["fan_in"]
        fan_out = graph["fan_out"]
        frameworks = analysis["detected_frameworks"]

        def _node_id(mod: str) -> str:
            return re.sub(r"[^a-z0-9_]", "_", mod.lower()).strip("_") or "module"

        def _classify_tier(mod: str) -> str:
            low = mod.lower()
            if any(k in low for k in ("cli", "app", "ui", "web", "frontend", "pages", "main")):
                return "client"
            if any(k in low for k in ("route", "api", "gateway", "proxy", "controller", "server")):
                return "gateway"
            if any(k in low for k in ("db", "model", "schema", "store", "repo", "ir", "template", "cache")):
                return "data"
            return "services"

        # Prioritize non-test modules with highest connectivity (up to 10 core modules)
        ranked = sorted(
            [m for m in all_modules if not m.startswith("tests/")],
            key=lambda m: (fan_in[m] + fan_out[m], -len(m)),
            reverse=True,
        )[:10]
        if not ranked:
            ranked = all_modules[:10]

        nodes = []
        id_map: Dict[str, str] = {}
        seen_ids: Set[str] = set()
        for mod in ranked:
            nid = _node_id(mod)
            while nid in seen_ids:
                nid = f"{nid}_m"
            seen_ids.add(nid)
            id_map[mod] = nid

            tier = _classify_tier(mod)
            base_name = os.path.basename(mod).replace("_", " ").title()
            tech_hint = ", ".join(frameworks[:3]) if frameworks else os.path.splitext(mod)[0]
            nodes.append({
                "id": nid,
                "label": base_name,
                "tier": tier,
                "tech": tech_hint or "Module",
                "description": f"Repository module '{mod}' (fan-in: {fan_in[mod]}, fan-out: {fan_out[mod]}).",
                "files": [mod],
            })

        edges = []
        seen_edges = set()
        for src in ranked:
            for tgt in sorted(internal_adj.get(src, [])):
                if tgt in id_map and (id_map[src], id_map[tgt]) not in seen_edges:
                    seen_edges.add((id_map[src], id_map[tgt]))
                    edges.append({
                        "from": id_map[src],
                        "to": id_map[tgt],
                        "label": "Imports / Calls",
                        "protocol": "DIRECT",
                    })

        # Add detected external data/infra stores from compose/requirements if referenced
        for infra_kw, label, tech in (
            ("postgres", "PostgreSQL", "PostgreSQL"),
            ("redis", "Redis Cache", "Redis"),
            ("kafka", "Kafka Bus", "Apache Kafka"),
        ):
            if infra_kw in frameworks and len(nodes) > 0:
                nid = f"ext_{infra_kw}"
                nodes.append({
                    "id": nid,
                    "label": label,
                    "tier": "data",
                    "tech": tech,
                    "description": f"Detected {tech} dependency in repository configuration.",
                    "files": analysis["detected_infra"][:2],
                })
                edges.append({
                    "from": id_map[ranked[0]],
                    "to": nid,
                    "label": f"Uses {label}",
                    "protocol": infra_kw.upper(),
                })

        if not nodes:
            nodes.append({
                "id": "core_app",
                "label": analysis["root_name"],
                "tier": "services",
                "tech": ", ".join(frameworks) or "Application",
                "description": f"Root component for {analysis['root_name']}.",
                "files": [],
            })

        raw_ir = {
            "title": f"{analysis['root_name']} Architecture (Offline Scan)",
            "summary": (
                f"Static codebase scan of {analysis['root_name']}: "
                f"{diag['total_modules']} source modules, frameworks [{', '.join(frameworks) or 'Custom'}], "
                f"{len(diag['circular_dependencies'])} import cycles."
            ),
            "archetype": archetype or diag["recommended_archetype"],
            "nodes": nodes,
            "edges": edges,
        }
        return validate_ir(raw_ir)

"""
Codebase analyzer: scans local project repositories to extract architecture context,
diagnose dependency cycles/hotspots via persistent SHA-256 GraphStore,
and build deterministic offline Architecture IRs.
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .graph_store import GraphStore, IGNORE_DIRS
from .ir import validate_ir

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
        self.store = GraphStore(str(self.root_path))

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

    def diagnose(self, use_cache: bool = True) -> Dict[str, Any]:
        """
        Deep codebase diagnostic scan backed by `.vizarc/` persistent SHA-256 cache:
        discovers internal module dependencies, import cycles, community clusters,
        coupling hotspots, SQL tables, and recommends the optimal archetype.
        """
        graph = self.store.sync(force_rebuild=not use_cache)
        mods_str = " ".join(n["id"] for n in graph.get("nodes", [])).lower()

        recommended_archetype = "architecture"
        if any(kw in mods_str for kw in ["workflow", "pipeline", "etl", "task"]):
            recommended_archetype = "workflow"
        elif any(kw in mods_str for kw in ["stream", "event", "kafka", "queue"]):
            recommended_archetype = "dataflow"
        elif graph.get("tables") and len(graph.get("tables", [])) >= len(graph.get("nodes", [])):
            recommended_archetype = "erd"

        hotspots = graph.get("coupling_hotspots", [])
        cycles = graph.get("circular_dependencies", [])
        return {
            "root_name": graph["root_name"],
            "total_modules": graph["total_modules"],
            "community_count": graph.get("community_count", 0),
            "cache_stats": graph.get("cache_stats", {}),
            "file_types": graph.get("file_types", {}),
            "tables": graph.get("tables", []),
            "circular_dependencies": cycles[:5],
            "has_cycles": graph.get("has_cycles", False),
            "coupling_hotspots": hotspots[:5],
            "recommended_archetype": recommended_archetype,
            "summary": (
                f"Analyzed {graph['total_modules']} modules across {graph.get('community_count', 0)} communities in {graph['root_name']}. "
                f"Found {len(cycles)} circular dependencies. "
                f"Top hotspot: {hotspots[0]['module'] if hotspots else 'None'}."
            ),
        }

    def build_offline_ir(self, archetype: Optional[str] = None, use_cache: bool = True) -> Dict[str, Any]:
        """
        Deterministically builds a repository-specific Canonical Architecture IR
        from the persistent AST + SQL + config knowledge graph without any LLM API key.
        """
        analysis = self.analyze()
        graph = self.store.sync(force_rebuild=not use_cache)
        diag = self.diagnose(use_cache=True)

        frameworks = analysis["detected_frameworks"]
        graph_nodes = graph.get("nodes", [])

        def _node_id(mod: str) -> str:
            return re.sub(r"[^a-z0-9_]", "_", mod.lower()).strip("_") or "module"

        def _classify_tier(mod: str) -> str:
            low = mod.lower()
            if any(k in low for k in ("cli", "app", "ui", "web", "frontend", "pages", "main")):
                return "client"
            if any(k in low for k in ("route", "api", "gateway", "proxy", "controller", "server")):
                return "gateway"
            if any(k in low for k in ("db", "model", "schema", "store", "repo", "ir", "template", "cache", "graph_store")):
                return "data"
            return "services"

        ranked = sorted(
            [n for n in graph_nodes if not n["id"].startswith("tests/")],
            key=lambda n: (n["total_coupling"], -len(n["id"])),
            reverse=True,
        )[:10]
        if not ranked:
            ranked = graph_nodes[:10]

        nodes = []
        id_map: Dict[str, str] = {}
        seen_ids: Set[str] = set()
        for entry in ranked:
            mod = entry["id"]
            nid = _node_id(mod)
            while nid in seen_ids:
                nid = f"{nid}_m"
            seen_ids.add(nid)
            id_map[mod] = nid

            tier = _classify_tier(mod)
            base_name = os.path.basename(mod).replace("_", " ").title()
            tech_hint = ", ".join(frameworks[:3]) if frameworks else entry.get("kind", "Module")
            symbols_hint = ""
            if entry.get("classes"):
                symbols_hint = f" Classes: {', '.join(entry['classes'][:3])}."
            elif entry.get("functions"):
                symbols_hint = f" Functions: {', '.join(entry['functions'][:3])}."

            desc = entry.get("summary") or f"Repository module '{mod}' (community C{entry.get('community', 0)}, coupling {entry['total_coupling']})."
            nodes.append({
                "id": nid,
                "label": base_name,
                "tier": tier,
                "tech": tech_hint or "Module",
                "description": f"{desc}{symbols_hint}".strip(),
                "files": [entry["file"]],
            })

        edges = []
        seen_edges = set()
        for entry in ranked:
            src_mod = entry["id"]
            for tgt_mod in entry.get("calls", []):
                if tgt_mod in id_map and (id_map[src_mod], id_map[tgt_mod]) not in seen_edges:
                    seen_edges.add((id_map[src_mod], id_map[tgt_mod]))
                    edges.append({
                        "from": id_map[src_mod],
                        "to": id_map[tgt_mod],
                        "label": "Imports / Calls",
                        "protocol": "DIRECT",
                    })

        # Add SQL tables or compose/infra stores if detected
        for tbl in graph.get("tables", [])[:3]:
            if nodes:
                nid = f"sql_{_node_id(tbl)}"
                nodes.append({
                    "id": nid,
                    "label": f"Table: {tbl}",
                    "tier": "data",
                    "tech": "SQL Schema",
                    "description": f"Database table '{tbl}' extracted from repository SQL DDL.",
                    "files": [d["file"] for d in graph.get("docs", []) if d["file"].endswith(".sql")][:2],
                })
                edges.append({
                    "from": id_map[ranked[0]["id"]],
                    "to": nid,
                    "label": "SQL Access",
                    "protocol": "SQL",
                })

        for infra_kw, label, tech in (
            ("postgres", "PostgreSQL", "PostgreSQL"),
            ("redis", "Redis Cache", "Redis"),
            ("kafka", "Kafka Bus", "Apache Kafka"),
        ):
            if infra_kw in frameworks and ranked:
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
                    "from": id_map[ranked[0]["id"]],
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
            "title": f"{analysis['root_name']} Architecture (Offline Cached Scan)",
            "summary": (
                f"Incremental AST & config scan of {analysis['root_name']}: "
                f"{diag['total_modules']} modules, {diag['community_count']} communities, "
                f"frameworks [{', '.join(frameworks) or 'Custom'}], "
                f"{len(diag['circular_dependencies'])} import cycles."
            ),
            "archetype": archetype or diag["recommended_archetype"],
            "nodes": nodes,
            "edges": edges,
        }
        validated = validate_ir(raw_ir)
        self.store.save_ir_snapshot(validated)
        return validated

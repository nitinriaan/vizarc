"""
Graphviz (DOT) Adapter: transforms Canonical Architecture IR into Graphviz DOT syntax.
"""

from typing import Any, Dict

from .base import BaseAdapter, escape_label, sanitize_id


class GraphvizAdapter(BaseAdapter):
    def render(self, ir: Dict[str, Any]) -> str:
        title = escape_label(ir.get("title", "Architecture"))
        tiers = ir.get("tiers", [])
        nodes = ir.get("nodes", [])
        edges = ir.get("edges", [])

        lines = [
            f'digraph "{sanitize_id(title, "Architecture")}" {{',
            "  rankdir=TB;",
            "  compound=true;",
            "  newrank=true;",
            '  node [shape=box, style="rounded,filled", fontname="-apple-system, BlinkMacSystemFont, Segoe UI, Roboto", fontsize=11, fillcolor="#F8FAFC", color="#CBD5E1", penwidth=1.5];',
            '  edge [color="#64748B", fontname="-apple-system, BlinkMacSystemFont, Segoe UI, Roboto", fontsize=9, fontcolor="#475569"];',
            "",
        ]

        nodes_by_tier = {sanitize_id(t["id"], "services"): [] for t in tiers}
        tier_meta = {sanitize_id(t["id"], "services"): t for t in tiers}

        for n in nodes:
            tier_id = sanitize_id(n.get("tier", "services"), "services")
            if tier_id not in nodes_by_tier:
                tier_id = next(iter(nodes_by_tier), "services")
                nodes_by_tier.setdefault(tier_id, [])
                tier_meta.setdefault(tier_id, {"id": tier_id, "label": tier_id.title(), "color": "#64748B"})
            nodes_by_tier[tier_id].append(n)

        for t_id, tier_nodes in nodes_by_tier.items():
            if not tier_nodes:
                continue

            tier = tier_meta[t_id]
            color = escape_label(tier.get("color", "#64748B"))
            lines.append(f"  subgraph cluster_{t_id} {{")
            lines.append(f'    label = "{escape_label(tier.get("label", t_id))}";')
            lines.append('    style = "dashed,rounded";')
            lines.append(f'    color = "{color}";')
            lines.append(f'    fontcolor = "{color}";')
            lines.append('    fontname = "Helvetica-Bold";')
            lines.append("    fontsize = 12;")
            lines.append("    margin = 16;")

            for node in tier_nodes:
                n_id = sanitize_id(node.get("id"))
                label = escape_label(node.get("label", n_id))
                tech = f'\\n[{escape_label(node["tech"])}]' if node.get("tech") else ""
                shape = "cylinder" if t_id == "data" else ("ellipse" if t_id == "client" else "box")
                lines.append(f'    {n_id} [label="{label}{tech}", shape={shape}];')

            lines.append("  }")
            lines.append("")

        lines.append("  # Edges")
        for edge in edges:
            from_id = sanitize_id(edge.get("from"))
            to_id = sanitize_id(edge.get("to"))
            label = escape_label(edge.get("label", ""))
            if label:
                lines.append(f'  {from_id} -> {to_id} [label=" {label} "];')
            else:
                lines.append(f"  {from_id} -> {to_id};")

        lines.append("}")
        return "\n".join(lines).strip()

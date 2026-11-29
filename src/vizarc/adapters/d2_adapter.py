"""
Deterministic D2 Lang Adapter: transforms Canonical Architecture IR into D2.
"""

from typing import Any, Dict

from .base import BaseAdapter, escape_label, sanitize_id

SHAPE_MAP = {
    "data": "cylinder",
    "client": "person",
    "gateway": "hexagon",
    "services": "rectangle",
}


class D2Adapter(BaseAdapter):
    def render(self, ir: Dict[str, Any]) -> str:
        lines = [
            f"# {escape_label(ir.get('title', 'Architecture Diagram'))}",
            f"# {escape_label(ir.get('summary', ''))}",
            "",
        ]

        tiers = ir.get("tiers", [])
        nodes = ir.get("nodes", [])
        edges = ir.get("edges", [])

        nodes_by_tier = {sanitize_id(t["id"], "services"): [] for t in tiers}
        tier_labels = {sanitize_id(t["id"], "services"): t.get("label", t["id"]) for t in tiers}
        node_tier_map: Dict[str, str] = {}

        for n in nodes:
            n_id = sanitize_id(n.get("id"))
            tier_id = sanitize_id(n.get("tier", "services"), "services")
            if tier_id not in nodes_by_tier:
                tier_id = next(iter(nodes_by_tier), "services")
                nodes_by_tier.setdefault(tier_id, [])
                tier_labels.setdefault(tier_id, tier_id.title())
            nodes_by_tier[tier_id].append(n)
            node_tier_map[n_id] = tier_id

        for t_id, tier_nodes in nodes_by_tier.items():
            if not tier_nodes:
                continue

            lines.append(f'{t_id}: "{escape_label(tier_labels.get(t_id, t_id))}" {{')
            for node in tier_nodes:
                n_id = sanitize_id(node.get("id"))
                label = escape_label(node.get("label", n_id))
                shape = SHAPE_MAP.get(t_id, "rectangle")
                lines.append(f'  {n_id}: "{label}" {{')
                lines.append(f"    shape: {shape}")
                if node.get("tech"):
                    lines.append(f'    tooltip: "Tech: {escape_label(node["tech"])}"')
                lines.append("  }")
            lines.append("}")
            lines.append("")

        lines.append("# Connections")
        for edge in edges:
            from_id = sanitize_id(edge.get("from"))
            to_id = sanitize_id(edge.get("to"))
            label = escape_label(edge.get("label", ""))

            from_tier = node_tier_map.get(from_id)
            to_tier = node_tier_map.get(to_id)

            from_ref = f"{from_tier}.{from_id}" if from_tier else from_id
            to_ref = f"{to_tier}.{to_id}" if to_tier else to_id

            if label:
                lines.append(f'{from_ref} -> {to_ref}: "{label}"')
            else:
                lines.append(f"{from_ref} -> {to_ref}")

        return "\n".join(lines).strip()

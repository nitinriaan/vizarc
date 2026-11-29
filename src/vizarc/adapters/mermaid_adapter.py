"""
Mermaid Adapter: deterministically transforms Canonical Architecture IR into
archetype-native Mermaid.js syntax (flowchart, sequenceDiagram, erDiagram,
classDiagram, or stateDiagram-v2).
"""

from typing import Any, Dict

from .base import BaseAdapter, escape_label, sanitize_id


class MermaidAdapter(BaseAdapter):
    def render(self, ir: Dict[str, Any]) -> str:
        archetype = (ir.get("archetype") or "architecture").lower().strip()
        tiers = ir.get("tiers", [])
        nodes = ir.get("nodes", [])
        edges = ir.get("edges", [])
        flow_steps = ir.get("flow_steps", [])

        if archetype == "sequence":
            return self._render_sequence(nodes, edges, flow_steps)
        if archetype == "erd":
            return self._render_erd(nodes, edges)
        if archetype == "class":
            return self._render_class(nodes, edges)
        if archetype == "lifecycle":
            return self._render_state(nodes, edges)
        return self._render_flowchart(tiers, nodes, edges)

    def _render_sequence(self, nodes: list, edges: list, flow_steps: list) -> str:
        lines = ["sequenceDiagram"]
        for node in nodes:
            n_id = sanitize_id(node.get("id"))
            label = escape_label(node.get("label", n_id))
            lines.append(f"    participant {n_id} as {label}")

        steps = flow_steps if flow_steps else edges
        for step in steps:
            src = sanitize_id(step.get("from"))
            tgt = sanitize_id(step.get("to"))
            msg = escape_label(step.get("title") or step.get("label") or "Call")
            proto = escape_label(step.get("protocol", ""))
            suffix = f" [{proto}]" if proto else ""
            lines.append(f"    {src}->>+{tgt}: {msg}{suffix}")
        return "\n".join(lines).strip()

    def _render_erd(self, nodes: list, edges: list) -> str:
        lines = ["erDiagram"]
        for node in nodes:
            n_id = sanitize_id(node.get("id")).upper()
            tech = escape_label(node.get("tech") or "table")
            desc = escape_label(node.get("description") or node.get("label") or n_id)
            lines.append(f"    {n_id} {{")
            lines.append(f'        string id PK "{escape_label(node.get("label", n_id))}"')
            lines.append(f'        string metadata "{tech}: {desc[:48]}"')
            lines.append("    }")
        for edge in edges:
            src = sanitize_id(edge.get("from")).upper()
            tgt = sanitize_id(edge.get("to")).upper()
            lbl = escape_label(edge.get("label") or edge.get("protocol") or "relates_to")
            lines.append(f'    {src} ||--o{{ {tgt} : "{lbl}"')
        return "\n".join(lines).strip()

    def _render_class(self, nodes: list, edges: list) -> str:
        lines = ["classDiagram"]
        for node in nodes:
            n_id = sanitize_id(node.get("id"))
            label = escape_label(node.get("label", n_id))
            tech = escape_label(node.get("tech") or "Component")
            lines.append(f'    class {n_id}["{label}"] {{')
            lines.append(f"        +{tech}")
            lines.append("    }")
        for edge in edges:
            src = sanitize_id(edge.get("from"))
            tgt = sanitize_id(edge.get("to"))
            lbl = escape_label(edge.get("label") or "")
            lines.append(f"    {src} --> {tgt}" + (f" : {lbl}" if lbl else ""))
        return "\n".join(lines).strip()

    def _render_state(self, nodes: list, edges: list) -> str:
        lines = ["stateDiagram-v2"]
        for node in nodes:
            n_id = sanitize_id(node.get("id"))
            label = escape_label(node.get("label", n_id))
            lines.append(f"    state \"{label}\" as {n_id}")
        if nodes:
            first_id = sanitize_id(nodes[0].get("id"))
            lines.append(f"    [*] --> {first_id}")
        for edge in edges:
            src = sanitize_id(edge.get("from"))
            tgt = sanitize_id(edge.get("to"))
            lbl = escape_label(edge.get("label") or "")
            lines.append(f"    {src} --> {tgt}" + (f" : {lbl}" if lbl else ""))
        return "\n".join(lines).strip()

    def _render_flowchart(self, tiers: list, nodes: list, edges: list) -> str:
        lines = ["flowchart TD"]
        nodes_by_tier = {sanitize_id(t["id"], "services"): [] for t in tiers}
        tier_labels = {sanitize_id(t["id"], "services"): t.get("label", t["id"]) for t in tiers}

        for n in nodes:
            tier_id = sanitize_id(n.get("tier", "services"), "services")
            if tier_id not in nodes_by_tier:
                tier_id = next(iter(nodes_by_tier), "services")
                nodes_by_tier.setdefault(tier_id, [])
                tier_labels.setdefault(tier_id, tier_id.title())
            nodes_by_tier[tier_id].append(n)

        for t_id, tier_nodes in nodes_by_tier.items():
            if not tier_nodes:
                continue

            lines.append(f'    subgraph {t_id} ["{escape_label(tier_labels.get(t_id, t_id))}"]')
            for node in tier_nodes:
                n_id = sanitize_id(node.get("id"))
                label = escape_label(node.get("label", n_id))
                tech = f" ({escape_label(node['tech'])})" if node.get("tech") else ""
                if t_id == "data":
                    lines.append(f'        {n_id}[("{label}{tech}")]')
                elif t_id == "client":
                    lines.append(f'        {n_id}(["{label}{tech}"])')
                else:
                    lines.append(f'        {n_id}["{label}{tech}"]')
            lines.append("    end")

        for edge in edges:
            from_id = sanitize_id(edge.get("from"))
            to_id = sanitize_id(edge.get("to"))
            label = escape_label(edge.get("label", ""))
            if label:
                lines.append(f'    {from_id} -->|"{label}"| {to_id}')
            else:
                lines.append(f"    {from_id} --> {to_id}")

        return "\n".join(lines).strip()

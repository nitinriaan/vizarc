"""
PlantUML Adapter: transforms Canonical Architecture IR into archetype-native
PlantUML diagrams (Component, Sequence, Class, or State).
"""

from typing import Any, Dict

from .base import BaseAdapter, escape_label, sanitize_id


class PlantUMLAdapter(BaseAdapter):
    def render(self, ir: Dict[str, Any]) -> str:
        archetype = (ir.get("archetype") or "architecture").lower().strip()
        title = escape_label(ir.get("title", "Architecture Diagram"))
        tiers = ir.get("tiers", [])
        nodes = ir.get("nodes", [])
        edges = ir.get("edges", [])
        flow_steps = ir.get("flow_steps", [])

        lines = [
            "@startuml",
            f"title {title}",
            "skinparam shadowing false",
            "skinparam roundcorner 8",
            "skinparam linetype ortho",
            "skinparam defaultFontName -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto",
            "",
        ]

        if archetype == "sequence":
            for node in nodes:
                n_id = sanitize_id(node.get("id"))
                label = escape_label(node.get("label", n_id))
                kind = "database" if node.get("tier") == "data" else ("actor" if node.get("tier") == "client" else "participant")
                lines.append(f'{kind} "{label}" as {n_id}')
            lines.append("")
            for step in (flow_steps if flow_steps else edges):
                src = sanitize_id(step.get("from"))
                tgt = sanitize_id(step.get("to"))
                msg = escape_label(step.get("title") or step.get("label") or "Request")
                proto = escape_label(step.get("protocol", ""))
                lines.append(f"{src} -> {tgt} : {msg}" + (f" [{proto}]" if proto else ""))
            lines.extend(["", "@enduml"])
            return "\n".join(lines).strip()

        if archetype == "class":
            for node in nodes:
                n_id = sanitize_id(node.get("id"))
                label = escape_label(node.get("label", n_id))
                tech = escape_label(node.get("tech") or "Component")
                lines.append(f'class "{label}" as {n_id} {{')
                lines.append(f"  +{tech}")
                lines.append("}")
            lines.append("")
            for edge in edges:
                src = sanitize_id(edge.get("from"))
                tgt = sanitize_id(edge.get("to"))
                lbl = escape_label(edge.get("label", ""))
                lines.append(f'{src} --> {tgt}' + (f' : "{lbl}"' if lbl else ""))
            lines.extend(["", "@enduml"])
            return "\n".join(lines).strip()

        if archetype == "lifecycle":
            for node in nodes:
                n_id = sanitize_id(node.get("id"))
                label = escape_label(node.get("label", n_id))
                lines.append(f'state "{label}" as {n_id}')
            if nodes:
                lines.append(f"[*] --> {sanitize_id(nodes[0].get('id'))}")
            for edge in edges:
                src = sanitize_id(edge.get("from"))
                tgt = sanitize_id(edge.get("to"))
                lbl = escape_label(edge.get("label", ""))
                lines.append(f'{src} --> {tgt}' + (f' : "{lbl}"' if lbl else ""))
            lines.extend(["", "@enduml"])
            return "\n".join(lines).strip()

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

            lines.append(f'package "{escape_label(tier_labels.get(t_id, t_id))}" {{')
            for node in tier_nodes:
                n_id = sanitize_id(node.get("id"))
                label = escape_label(node.get("label", n_id))
                tech = f"\\n[{escape_label(node['tech'])}]" if node.get("tech") else ""

                if t_id == "data":
                    lines.append(f'  database "{label}{tech}" as {n_id}')
                elif t_id == "client":
                    lines.append(f'  actor "{label}{tech}" as {n_id}')
                else:
                    lines.append(f'  component "{label}{tech}" as {n_id}')
            lines.append("}")
            lines.append("")

        lines.append("' Connections")
        for edge in edges:
            from_id = sanitize_id(edge.get("from"))
            to_id = sanitize_id(edge.get("to"))
            label = escape_label(edge.get("label", ""))
            if label:
                lines.append(f'{from_id} --> {to_id} : "{label}"')
            else:
                lines.append(f"{from_id} --> {to_id}")

        lines.extend(["", "@enduml"])
        return "\n".join(lines).strip()

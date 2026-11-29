"""
Structurizr DSL (C4 Model) Adapter: transforms Canonical Architecture IR into Structurizr C4 DSL.
Full integration with official Structurizr Themes (https://playground.structurizr.com/themes).
Applies official cloud provider tags and imports theme assets for AWS, Azure, GCP, and Kubernetes.
"""

from typing import Any, Dict, Set

from ..services import STRUCTURIZR_THEMES, infer_service_metadata
from .base import BaseAdapter, escape_label, sanitize_id


class StructurizrAdapter(BaseAdapter):
    def render(self, ir: Dict[str, Any]) -> str:
        title = escape_label(ir.get("title", "Software Architecture"))
        summary = escape_label(ir.get("summary", "System Architecture Overview"))
        nodes = ir.get("nodes", [])
        edges = ir.get("edges", [])

        lines = [
            f'workspace "{title}" "{summary}" {{',
            "    model {",
        ]

        client_nodes = [n for n in nodes if n.get("tier") == "client"]
        system_nodes = [n for n in nodes if n.get("tier") != "client"]

        providers_used: Set[str] = set()

        for client in client_nodes:
            c_id = sanitize_id(client.get("id"))
            label = escape_label(client.get("label", c_id))
            desc = escape_label(client.get("description", ""))
            meta = infer_service_metadata(label, client.get("tech", ""), "client")
            tag = escape_label(meta.get("structurizr_tag", "Web Browser"))

            if any(term in label.lower() for term in ["user", "customer", "admin", "actor", "person"]):
                lines.append(f'        {c_id} = person "{label}" "{desc}"')
            else:
                lines.append(f'        {c_id} = softwareSystem "{label}" "{desc}" "{tag}"')

            if meta.get("provider") and meta["provider"] != "generic":
                providers_used.add(meta["provider"])

        lines.append('        enterprise "Core Platform" {')
        lines.append('            system = softwareSystem "System Architecture" {')

        for node in system_nodes:
            n_id = sanitize_id(node.get("id"))
            label = escape_label(node.get("label", n_id))
            tech = escape_label(node.get("tech", "Service"))
            desc = escape_label(node.get("description", ""))
            tier = node.get("tier", "services")

            meta = infer_service_metadata(label, tech, tier)
            tag = escape_label(meta.get("structurizr_tag", "Microservice"))

            if meta.get("provider") and meta["provider"] != "generic":
                providers_used.add(meta["provider"])

            lines.append(f'                {n_id} = container "{label}" "{desc}" "{tech}" "{tag}"')

        lines.append("            }")
        lines.append("        }")
        lines.append("")

        lines.append("        # Relationships")
        for edge in edges:
            from_id = sanitize_id(edge.get("from"))
            to_id = sanitize_id(edge.get("to"))
            label = escape_label(edge.get("label", "interacts with"))
            protocol = escape_label(edge.get("protocol", ""))
            if protocol:
                lines.append(f'        {from_id} -> {to_id} "{label}" "{protocol}"')
            else:
                lines.append(f'        {from_id} -> {to_id} "{label}"')

        lines.append("    }")
        lines.append("")

        lines.append("    views {")
        lines.append('        container system "Containers" {')
        lines.append("            include *")
        lines.append("            autolayout lr")
        lines.append("        }")
        lines.append("")
        lines.append("        # Structurizr Themes (https://playground.structurizr.com/themes)")
        lines.append("        theme default")

        theme_urls = []
        active_providers = providers_used if providers_used else {"aws"}
        for prov in sorted(active_providers):
            if prov in STRUCTURIZR_THEMES:
                theme_urls.append(f'"{STRUCTURIZR_THEMES[prov]}"')

        if theme_urls:
            lines.append(f'        themes {" ".join(theme_urls)}')

        lines.append("    }")
        lines.append("}")

        return "\n".join(lines).strip()

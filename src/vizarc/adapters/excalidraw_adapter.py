"""
Excalidraw Adapter: deterministically compiles Canonical Architecture IR into
native Excalidraw v2 JSON scene format (.excalidraw).
"""

import json
from typing import Any, Dict, List, Tuple

from .base import BaseAdapter, sanitize_id

TIER_BG_COLORS = {
    "client": "#dbeafe",
    "gateway": "#ede9fe",
    "services": "#d1fae5",
    "data": "#fef3c7",
}

TIER_STROKE_COLORS = {
    "client": "#2563eb",
    "gateway": "#7c3aed",
    "services": "#059669",
    "data": "#d97706",
}


class ExcalidrawAdapter(BaseAdapter):
    def render(self, ir: Dict[str, Any]) -> str:
        tiers = ir.get("tiers", [])
        nodes = ir.get("nodes", [])
        edges = ir.get("edges", [])

        nodes_by_tier: Dict[str, List[Dict[str, Any]]] = {t["id"]: [] for t in tiers}
        for n in nodes:
            t_id = n.get("tier", "services")
            if t_id not in nodes_by_tier:
                t_id = next(iter(nodes_by_tier), "services")
                nodes_by_tier.setdefault(t_id, [])
            nodes_by_tier[t_id].append(n)

        box_w, box_h = 220, 84
        col_gap, row_gap = 110, 36
        elements: List[Dict[str, Any]] = []
        positions: Dict[str, Tuple[float, float]] = {}

        col_x = 60
        for t in tiers:
            t_id = t["id"]
            t_nodes = nodes_by_tier.get(t_id, [])
            if not t_nodes:
                continue

            # Tier header label
            elements.append({
                "id": f"tier_lbl_{sanitize_id(t_id)}",
                "type": "text",
                "x": col_x,
                "y": 24,
                "width": box_w,
                "height": 22,
                "text": str(t.get("label", t_id)).upper(),
                "fontSize": 14,
                "fontFamily": 1,
                "textAlign": "center",
                "verticalAlign": "top",
                "strokeColor": TIER_STROKE_COLORS.get(t_id, "#475569"),
                "backgroundColor": "transparent",
                "fillStyle": "solid",
                "strokeWidth": 1,
                "roughness": 1,
                "opacity": 100,
                "seed": 100 + len(elements),
            })

            for row_idx, node in enumerate(t_nodes):
                nid = str(node.get("id", ""))
                x = col_x
                y = 64 + row_idx * (box_h + row_gap)
                positions[nid] = (x, y)

                rect_id = f"rect_{sanitize_id(nid)}"
                text_id = f"text_{sanitize_id(nid)}"
                label = str(node.get("label", nid))
                tech = str(node.get("tech", ""))
                body_text = f"{label}\n[{tech}]" if tech else label

                elements.append({
                    "id": rect_id,
                    "type": "rectangle",
                    "x": x,
                    "y": y,
                    "width": box_w,
                    "height": box_h,
                    "strokeColor": TIER_STROKE_COLORS.get(t_id, "#334155"),
                    "backgroundColor": TIER_BG_COLORS.get(t_id, "#f1f5f9"),
                    "fillStyle": "solid",
                    "strokeWidth": 2,
                    "roughness": 1,
                    "opacity": 100,
                    "roundness": {"type": 3},
                    "boundElements": [{"id": text_id, "type": "text"}],
                    "seed": 200 + len(elements),
                })
                elements.append({
                    "id": text_id,
                    "type": "text",
                    "x": x + 12,
                    "y": y + 18,
                    "width": box_w - 24,
                    "height": box_h - 36,
                    "text": body_text,
                    "fontSize": 15,
                    "fontFamily": 1,
                    "textAlign": "center",
                    "verticalAlign": "middle",
                    "containerId": rect_id,
                    "strokeColor": "#0f172a",
                    "backgroundColor": "transparent",
                    "fillStyle": "solid",
                    "strokeWidth": 1,
                    "roughness": 1,
                    "opacity": 100,
                    "seed": 300 + len(elements),
                })
            col_x += box_w + col_gap

        for idx, edge in enumerate(edges):
            u, v = edge.get("from", ""), edge.get("to", "")
            if u not in positions or v not in positions:
                continue
            x1, y1 = positions[u]
            x2, y2 = positions[v]
            sx, sy = x1 + box_w, y1 + box_h / 2
            tx, ty = x2, y2 + box_h / 2
            elements.append({
                "id": f"arrow_{idx}_{sanitize_id(u)}_{sanitize_id(v)}",
                "type": "arrow",
                "x": sx,
                "y": sy,
                "width": abs(tx - sx),
                "height": abs(ty - sy),
                "points": [[0, 0], [tx - sx, ty - sy]],
                "strokeColor": "#334155",
                "backgroundColor": "transparent",
                "fillStyle": "solid",
                "strokeWidth": 2,
                "roughness": 1,
                "opacity": 100,
                "endArrowhead": "arrow",
                "startBinding": {"elementId": f"rect_{sanitize_id(u)}", "focus": 0, "gap": 4},
                "endBinding": {"elementId": f"rect_{sanitize_id(v)}", "focus": 0, "gap": 4},
                "seed": 500 + idx,
            })

        scene = {
            "type": "excalidraw",
            "version": 2,
            "source": "https://github.com/nitinriaan/vizarc",
            "elements": elements,
            "appState": {
                "viewBackgroundColor": "#ffffff",
                "gridSize": 20,
            },
            "files": {},
        }
        return json.dumps(scene, indent=2)

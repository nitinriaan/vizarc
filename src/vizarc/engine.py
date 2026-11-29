"""
Core VizArc Engine: implements the Universal Architecture Compiler Pattern.
Supports modern `google-genai` (with legacy `google.generativeai` fallback),
plus optional OpenAI / Anthropic providers and deterministic offline codebase IR synthesis.
"""

import json
import os
import re
import urllib.request
import warnings
from typing import Any, Dict, Optional

from dotenv import load_dotenv

from .adapters import render_all_formats, render_ir
from .analyzer import CodebaseAnalyzer
from .ir import (
    ARCHETYPES,
    IR_SCHEMA_PROMPT,
    compare_architectures,
    detect_archetype,
    get_demo_ir,
    guide_archetype,
    lint_ir,
    validate_ir,
)

load_dotenv()

AVAILABLE_GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-flash-latest",
]


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (raw_text or "{}").strip(), flags=re.MULTILINE)
    return json.loads(cleaned)


class VizArcEngine:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        provider: Optional[str] = None,
    ):
        self.provider = (provider or os.getenv("VIZARC_PROVIDER") or "auto").lower().strip()
        self.model_name = model_name or os.getenv("VIZARC_MODEL")
        self.gemini_api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")

        self.last_error: Optional[str] = None
        self.last_model_used: Optional[str] = None

    def _call_gemini(self, full_prompt: str) -> Optional[Dict[str, Any]]:
        if not self.gemini_api_key:
            return None

        candidates = [self.model_name] if self.model_name else []
        candidates.extend(m for m in AVAILABLE_GEMINI_MODELS if m not in candidates)

        # 1. Prefer modern `google.genai` SDK
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=self.gemini_api_key)
            for m_name in candidates:
                try:
                    resp = client.models.generate_content(
                        model=m_name,
                        contents=full_prompt,
                        config=types.GenerateContentConfig(
                            temperature=0.2,
                            response_mime_type="application/json",
                        ),
                    )
                    self.last_model_used = m_name
                    return _extract_json_object(resp.text or "{}")
                except Exception as exc:
                    self.last_error = str(exc)
        except ImportError:
            pass

        # 2. Backward-compatible fallback to legacy `google.generativeai`
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", FutureWarning)
                import google.generativeai as legacy_genai

            legacy_genai.configure(api_key=self.gemini_api_key)
            for m_name in candidates:
                try:
                    model = legacy_genai.GenerativeModel(m_name)
                    resp = model.generate_content(
                        full_prompt,
                        generation_config={"temperature": 0.2, "response_mime_type": "application/json"},
                    )
                    self.last_model_used = m_name
                    return _extract_json_object(resp.text or "{}")
                except Exception as exc:
                    self.last_error = str(exc)
        except ImportError:
            pass

        return None

    def _call_openai(self, full_prompt: str) -> Optional[Dict[str, Any]]:
        if not self.openai_api_key:
            return None
        model = self.model_name or "gpt-4o-mini"
        payload = json.dumps({
            "model": model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": full_prompt}],
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.openai_api_key}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self.last_model_used = model
            content = data["choices"][0]["message"]["content"]
            return _extract_json_object(content)
        except Exception as exc:
            self.last_error = str(exc)
            return None

    def _call_anthropic(self, full_prompt: str) -> Optional[Dict[str, Any]]:
        if not self.anthropic_api_key:
            return None
        model = self.model_name or "claude-3-5-sonnet-latest"
        payload = json.dumps({
            "model": model,
            "max_tokens": 4096,
            "temperature": 0.2,
            "messages": [{"role": "user", "content": full_prompt}],
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "x-api-key": self.anthropic_api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self.last_model_used = model
            content = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
            return _extract_json_object(content)
        except Exception as exc:
            self.last_error = str(exc)
            return None

    def generate_ir(
        self,
        prompt: str,
        archetype: Optional[str] = None,
        codebase_context: Optional[str] = None,
        codebase_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generates a validated Canonical Architecture JSON IR.
        Tries configured LLM provider(s); falls back to deterministic offline codebase scan
        when `codebase_path` is provided, or demo IR otherwise.
        """
        detected_arch = archetype or detect_archetype(prompt)
        arch_meta = ARCHETYPES.get(detected_arch, ARCHETYPES["architecture"])

        full_prompt = (
            f"{IR_SCHEMA_PROMPT}\n\n---\n"
            f"TARGET ARCHETYPE: {detected_arch} ({arch_meta['name']}: {arch_meta['description']})\n"
            f"RECOMMENDED TIERS:\n{json.dumps(arch_meta['default_tiers'], indent=2)}\n\n"
            f"USER SPECIFICATION:\n{prompt}\n"
        )
        if codebase_context:
            full_prompt += f"\nCODEBASE CONTEXT:\n{codebase_context}\n"

        providers_order = (
            [self.provider]
            if self.provider in ("gemini", "openai", "anthropic")
            else ["gemini", "openai", "anthropic"]
        )

        self.last_error = None
        for prov in providers_order:
            parsed = None
            if prov == "gemini":
                parsed = self._call_gemini(full_prompt)
            elif prov == "openai":
                parsed = self._call_openai(full_prompt)
            elif prov == "anthropic":
                parsed = self._call_anthropic(full_prompt)

            if parsed:
                parsed["archetype"] = detected_arch
                self.last_error = None
                return validate_ir(parsed)

        if not self.last_error:
            self.last_error = "No LLM API key configured (GEMINI_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY)."

        if codebase_path:
            return CodebaseAnalyzer(codebase_path).build_offline_ir(archetype=archetype)

        demo = get_demo_ir()
        if archetype:
            demo["archetype"] = detected_arch
        return demo

    def generate(
        self,
        prompt: str,
        diagram_format: str = "html",
        archetype: Optional[str] = None,
        codebase_context: Optional[str] = None,
        codebase_path: Optional[str] = None,
    ) -> str:
        """Analyzes prompt/codebase to produce the Canonical IR and compiles to target format."""
        ir = self.generate_ir(
            prompt=prompt,
            archetype=archetype,
            codebase_context=codebase_context,
            codebase_path=codebase_path,
        )
        return render_ir(ir, target_format=diagram_format)

    def generate_all(
        self,
        prompt: str,
        archetype: Optional[str] = None,
        codebase_context: Optional[str] = None,
        codebase_path: Optional[str] = None,
    ) -> Dict[str, str]:
        """Produces the Canonical IR once and compiles into all formats simultaneously."""
        ir = self.generate_ir(
            prompt=prompt,
            archetype=archetype,
            codebase_context=codebase_context,
            codebase_path=codebase_path,
        )
        results = render_all_formats(ir)
        results["ir"] = json.dumps(ir, indent=2)
        return results

    def guide(self, prompt: str) -> Dict[str, Any]:
        """Analyzes prompt and returns recommended archetype, tiers, and an optimized prompt."""
        return guide_archetype(prompt)

    def validate(
        self,
        ir_data: Any,
        check_layout: bool = True,
        orientation: str = "horizontal",
    ) -> Dict[str, Any]:
        """Machine-readable static IR verification plus SVG geometry clearance checks."""
        if isinstance(ir_data, str):
            cleaned = ir_data.strip()
            if cleaned.startswith("{"):
                ir_data = json.loads(cleaned)
            elif "const IR = " in ir_data:
                m = re.search(r"const\s+IR\s*=\s*(\{.*?\});", ir_data, re.DOTALL)
                if m:
                    ir_data = json.loads(m.group(1))
                else:
                    raise ValueError("Could not find embedded IR in provided HTML.")
            else:
                raise ValueError("Input string is neither valid JSON nor contains embedded IR.")

        report = lint_ir(ir_data)
        if check_layout:
            from .qa import check_svg_layout

            layout_diags = check_svg_layout(ir_data, orientation=orientation)
            if layout_diags:
                report["diagnostics"].extend(layout_diags)
                errors = [d for d in report["diagnostics"] if d["severity"] == "error"]
                warnings_list = [d for d in report["diagnostics"] if d["severity"] == "warning"]
                report["error_count"] = len(errors)
                report["warning_count"] = len(warnings_list)
                report["info_count"] = len(report["diagnostics"]) - len(errors) - len(warnings_list)
                report["valid"] = len(errors) == 0

        return report

    def browser_check(self, html_path: str) -> Dict[str, Any]:
        """Verify generated HTML rendering integrity via structural & headless browser checks."""
        from .qa import run_browser_check

        return run_browser_check(html_path)

    def compare(self, base_ir: Dict[str, Any], head_ir: Dict[str, Any]) -> Dict[str, Any]:
        """Computes changes between two architecture specifications."""
        return compare_architectures(base_ir, head_ir)

    def compare_html(self, base_ir: Dict[str, Any], head_ir: Dict[str, Any]) -> str:
        """Render an interactive Before / Delta / After visual diff HTML page."""
        from .diff_renderer import render_visual_diff_html

        diff = self.compare(base_ir, head_ir)
        return render_visual_diff_html(base_ir, head_ir, diff)

    def diagnose(self, codebase_path: str = ".", use_cache: bool = True) -> Dict[str, Any]:
        """Scans code via persistent `.vizarc/` cache, finds cycles, communities, and coupling hotspots."""
        return CodebaseAnalyzer(codebase_path).diagnose(use_cache=use_cache)

    def query_graph(self, term: str, codebase_path: str = ".", refresh: bool = True) -> Dict[str, Any]:
        """Queries the persistent local knowledge graph (`.vizarc/graph.json`)."""
        from .graph_store import GraphStore

        return GraphStore(codebase_path).query(term, refresh=refresh)

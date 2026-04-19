import json
import os
from typing import Any, Dict, List
from urllib import error, request


def _fallback_creative(payload: Dict[str, Any]) -> Dict[str, Any]:
    brand = payload["brand"]
    product = payload["product"]
    audience = payload["audience"]
    objective = payload["objective"]
    tone = payload.get("tone", "friendly")
    placement = payload.get("placement", "in-store digital display")
    constraints = payload.get("constraints", "")

    headline = f"{brand} {product}: Ready When You Are"
    body = (
        f"Built for {audience}, this offer helps you {objective}. "
        f"See it now at the {placement}."
    )
    cta = "Shop now"

    return {
        "title": f"{brand} {product} - {tone.title()} Campaign",
        "headline_options": [
            headline,
            f"{product} by {brand}, made for {audience}",
            f"Your next pick: {brand} {product}",
        ],
        "body_copy": body,
        "cta_options": [cta, "See details", "Try it today"],
        "visual_brief": (
            f"Show {product} in a real store context. Use {tone} tone and clear pricing/benefit framing."
        ),
        "video_brief": (
            "6-10s loop: hero shot, benefit text overlay, and strong CTA. "
            f"Placement: {placement}."
        ),
        "constraints_applied": constraints,
    }


def _extract_output_text(response_json: Dict[str, Any]) -> str:
    if isinstance(response_json.get("output_text"), str) and response_json["output_text"].strip():
        return response_json["output_text"]

    # Fallback parser for structured output arrays.
    chunks: List[str] = []
    for item in response_json.get("output", []):
        for content in item.get("content", []):
            text = content.get("text")
            if text:
                chunks.append(text)
    return "\n".join(chunks).strip()


def _openai_creative(payload: Dict[str, Any]) -> Dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not set")

    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    prompt = (
        "You are an in-store retail ad creative strategist. Return ONLY JSON with keys: "
        "title, headline_options (3 strings), body_copy, cta_options (3 strings), visual_brief, "
        "video_brief, constraints_applied. Keep copy concise and suitable for physical store displays. "
        f"Input:\n{json.dumps(payload)}"
    )

    req_body = {
        "model": model,
        "input": [
            {
                "role": "user",
                "content": [{"type": "input_text", "text": prompt}],
            }
        ],
    }

    req = request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(req_body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=30) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"openai http error {exc.code}: {detail}")
    except error.URLError as exc:
        raise RuntimeError(f"openai network error: {exc.reason}")

    text = _extract_output_text(raw)
    if not text:
        raise RuntimeError("openai response missing output text")

    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"openai returned non-json creative: {exc}")


def generate_creative(payload: Dict[str, Any]) -> Dict[str, Any]:
    required = ["brand", "product", "audience", "objective"]
    missing = [k for k in required if not str(payload.get(k, "")).strip()]
    if missing:
        return {"ok": False, "error": f"missing required fields: {', '.join(missing)}"}

    try:
        creative = _openai_creative(payload)
        return {"ok": True, "mode": "openai", "creative": creative}
    except Exception as exc:
        creative = _fallback_creative(payload)
        return {"ok": True, "mode": "fallback", "creative": creative, "warning": str(exc)}

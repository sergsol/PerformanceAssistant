"""Gemini client via the public REST API (httpx), so we avoid an extra SDK
dependency and keep the wrapper thin. Uses the free-tier Flash model by default.

Docs: https://ai.google.dev/api/generate-content
"""

from __future__ import annotations

import time

import httpx

from app.observability import metrics

_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiClient:
    def __init__(self, api_key: str, model: str = "gemini-3.6-flash") -> None:
        self._api_key = api_key
        self._model = model

    def _record(self, outcome: str, started: float, tin: int = 0, tout: int = 0) -> None:
        metrics.record_llm(
            "gemini", self._model, outcome, (time.perf_counter() - started) * 1000, tin, tout
        )

    def complete_json(self, system: str, user: str, temperature: float = 0.2) -> str:
        url = f"{_BASE}/{self._model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": temperature,
                # Ask Gemini to emit strict JSON.
                "responseMimeType": "application/json",
            },
        }
        started = time.perf_counter()
        try:
            resp = httpx.post(
                url,
                params={"key": self._api_key},
                json=payload,
                timeout=60,
            )
        except httpx.TimeoutException:
            self._record("timeout", started)
            raise
        if resp.status_code >= 400:
            self._record(f"http_{resp.status_code}", started)
        resp.raise_for_status()
        data = resp.json()
        usage = data.get("usageMetadata") or {}
        self._record(
            "ok", started, usage.get("promptTokenCount", 0), usage.get("candidatesTokenCount", 0)
        )
        # candidates[0].content.parts[0].text — extract defensively.
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as exc:  # pragma: no cover - defensive
            raise RuntimeError(f"Unexpected Gemini response shape: {data}") from exc

"""V3 8D 确定性事实派生与记忆来源快照（纯函数，不访问数据库）。"""

from __future__ import annotations

import hashlib
import json

FACT_KEYS = (
    "batch",
    "offline_events",
    "unique_devices",
    "device_counts",
    "root_cause_status",
)


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fact_snapshot(payload: dict, baseline: dict) -> dict:
    counts = baseline["facts"]["counts"]
    ordered = sorted(counts.items())
    return {
        "batch": str(payload["批次"]),
        "offline_events": int(sum(counts.values())),
        "unique_devices": int(len(counts)),
        "device_counts": "、".join(f"{k}×{v}" for k, v in ordered),
        "root_cause_status": "待确认",
    }


def source_snapshot(run_id: str, fact_key: str, payload: dict, baseline: dict) -> dict:
    citations = baseline.get("citations") or []
    warnings = list(baseline.get("warnings") or [])
    if fact_key == "root_cause_status":
        basis = [c for c in citations if c.get("source") == "日志"]
        bind_warnings = warnings if not (payload.get("日志") or "").strip() else list(warnings)
    else:
        event_source = str(payload.get("批次") or "")
        basis = [c for c in citations if c.get("source") == event_source]
        bind_warnings = []
    canonical_basis = [
        {
            "source": str(c.get("source", "")),
            "text": str(c.get("text", "")),
            "sha256": sha256_text(str(c.get("text", ""))),
        }
        for c in basis
    ]
    return {
        "schema": "v3-memory-source-1",
        "run_id": run_id,
        "fact_key": fact_key,
        "basis": canonical_basis,
        "warnings": bind_warnings,
    }


def source_digest(snapshot: dict) -> str:
    return sha256_text(canonical_json(snapshot))

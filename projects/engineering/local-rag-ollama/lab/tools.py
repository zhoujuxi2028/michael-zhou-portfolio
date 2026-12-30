"""差旅报销只读工具：白名单注册表、严格 schema 校验与程序事实渲染。"""

from __future__ import annotations

import concurrent.futures
import json
import math
import time
from decimal import Decimal, InvalidOperation
from types import MappingProxyType

from rag.policy import POLICY, limit

MAX_STEPS = 3
MAX_CALLS_PER_TOOL = 1
MAX_RESPONSE_BYTES = 8192
TOOL_TIMEOUT_MS = 3000
POLICY_SOURCE = POLICY
CITY_ENUM = ("北京", "上海", "广州", "深圳", "南京", "杭州", "成都", "苏州", "武汉")
ROLE_ENUM = ("普通员工", "部门负责人")

SCHEMAS = {
    "calculate_reimbursement": {
        "type": "object",
        "description": "按差旅制度核算逐夜住宿报销：输入城市、职级和逐夜金额列表，返回限额、限额内合计与超额。",
        "additionalProperties": False,
        "required": ["city", "role", "nightly_amounts"],
        "properties": {
            "city": {"type": "string", "description": "出差城市（制度登记城市）", "enum": CITY_ENUM},
            "role": {"type": "string", "description": "员工职级", "enum": ROLE_ENUM},
            "nightly_amounts": {
                "type": "array",
                "description": "逐夜住宿金额（元）",
                "minItems": 1,
                "maxItems": 30,
                "items": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 999999.99,
                },
            },
        },
    }
}


class ToolValidationError(Exception):
    """计划或参数不符合工具 schema。"""

    def __init__(self, code: str, message: str, path: str = "$"):
        super().__init__(message)
        self.code = code
        self.message = message
        self.path = path


class ToolTimeout(Exception):
    """工具在限定时间内未返回。"""


class ToolError(Exception):
    """工具执行失败。"""


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _decimal_places(value) -> int:
    exponent = Decimal(str(value)).as_tuple().exponent
    return max(0, -int(exponent))


def validate_value(value, schema: dict, path: str = "$") -> None:
    expected = schema.get("type")
    if expected == "object":
        if not isinstance(value, dict):
            raise ToolValidationError("invalid_type", f"{path} 必须为 object", path)
        properties = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                raise ToolValidationError(
                    "missing_argument", f"{path}.{key} 为必填参数", f"{path}.{key}"
                )
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    raise ToolValidationError(
                        "extra_argument", f"{path}.{key} 不是允许的参数", f"{path}.{key}"
                    )
        for key, item in value.items():
            if key in properties:
                validate_value(item, properties[key], f"{path}.{key}")
        return
    if expected == "string":
        if not isinstance(value, str):
            raise ToolValidationError("invalid_type", f"{path} 必须为 string", path)
        if "enum" in schema and value not in schema["enum"]:
            raise ToolValidationError("enum_violation", f"{path} 取值不在枚举范围", path)
        return
    if expected == "number":
        if not _is_number(value):
            raise ToolValidationError("invalid_type", f"{path} 必须为 number", path)
        if not math.isfinite(value):
            raise ToolValidationError("range_violation", f"{path} 必须为有限数", path)
        try:
            decimal_value = Decimal(str(value))
        except InvalidOperation as exc:
            raise ToolValidationError("invalid_type", f"{path} 不是合法数值", path) from exc
        if not decimal_value.is_finite():
            raise ToolValidationError("range_violation", f"{path} 必须为有限数", path)
        if _decimal_places(value) > 2:
            raise ToolValidationError("decimal_places", f"{path} 最多两位小数", path)
        if "minimum" in schema and value < schema["minimum"]:
            raise ToolValidationError("range_violation", f"{path} 小于最小值", path)
        if "maximum" in schema and value > schema["maximum"]:
            raise ToolValidationError("range_violation", f"{path} 超过最大值", path)
        return
    if expected == "array":
        if not isinstance(value, list):
            raise ToolValidationError("invalid_type", f"{path} 必须为 array", path)
        if len(value) < schema.get("minItems", 0):
            raise ToolValidationError("length_violation", f"{path} 元素过少", path)
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            raise ToolValidationError("length_violation", f"{path} 元素过多", path)
        for index, item in enumerate(value):
            validate_value(item, schema.get("items", {}), f"{path}[{index}]")
        return
    raise ToolValidationError("invalid_format", f"{path} schema 未支持", path)


def _reject_constant(value: str):
    raise ValueError(f"禁止非有限数：{value}")


def _strip_code_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 2 and lines[-1].strip().startswith("```"):
            return "\n".join(lines[1:-1]).strip()
    return stripped


def _canonical(arguments: dict) -> str:
    return json.dumps(arguments, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def parse_plan(
    raw: str | bytes,
    *,
    max_steps: int = MAX_STEPS,
    max_calls_per_tool: int = MAX_CALLS_PER_TOOL,
) -> list[dict]:
    """解析并严格校验模型计划；任何失败抛 ToolValidationError。"""
    if isinstance(raw, bytes):
        raw_bytes = raw
        if len(raw_bytes) > MAX_RESPONSE_BYTES:
            raise ToolValidationError("response_too_large", "模型响应正文超过大小上限")
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ToolValidationError("non_json", "输出不是合法 UTF-8 文本") from exc
    elif isinstance(raw, str):
        if len(raw.encode("utf-8")) > MAX_RESPONSE_BYTES:
            raise ToolValidationError("response_too_large", "模型响应正文超过大小上限")
        text = raw
    else:
        raise ToolValidationError("invalid_format", "模型输出必须为字符串或字节")
    text = _strip_code_fence(text)
    if not text:
        raise ToolValidationError("non_json", "模型输出为空")
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except (TypeError, ValueError) as exc:
        raise ToolValidationError("non_json", f"输出不是合法 JSON：{exc}") from exc
    if not isinstance(data, dict):
        raise ToolValidationError("invalid_format", "顶层必须为 JSON 对象")
    extra_top = set(data) - {"tool_calls"}
    if extra_top:
        raise ToolValidationError("invalid_format", f"顶层存在未允许字段：{sorted(extra_top)}")
    if "tool_calls" not in data or not isinstance(data["tool_calls"], list):
        raise ToolValidationError("invalid_format", "缺少 tool_calls 数组")
    calls = data["tool_calls"]
    if len(calls) > max_steps:
        raise ToolValidationError("max_steps_exceeded", f"调用数 {len(calls)} 超过上限 {max_steps}")
    normalized: list[dict] = []
    seen_names: list[str] = []
    seen_exact: set[str] = set()
    for index, call in enumerate(calls):
        path = f"$.tool_calls[{index}]"
        if not isinstance(call, dict):
            raise ToolValidationError("invalid_format", f"{path} 必须为对象", path)
        if set(call) != {"name", "arguments"}:
            raise ToolValidationError(
                "invalid_format", f"{path} 必须且只能包含 name/arguments", path
            )
        name = call["name"]
        if not isinstance(name, str) or name not in SCHEMAS:
            raise ToolValidationError("unknown_tool", f"未知工具名：{name!r}", path)
        arguments = call["arguments"]
        if not isinstance(arguments, dict):
            raise ToolValidationError("invalid_type", f"{path}.arguments 必须为对象", path)
        validate_value(arguments, SCHEMAS[name], f"{path}.arguments")
        exact = f"{name}|{_canonical(arguments)}"
        if exact in seen_exact:
            raise ToolValidationError("loop_detected", f"重复相同调用：{name}", path)
        if seen_names.count(name) >= max_calls_per_tool:
            raise ToolValidationError("repeated_tool", f"同一工具重复调用：{name}", path)
        seen_exact.add(exact)
        seen_names.append(name)
        normalized.append({"name": name, "arguments": arguments})
    if not normalized:
        raise ToolValidationError("empty_tool_calls", "模型未选择任何工具")
    return normalized


def _decimal_str(value: Decimal) -> str:
    if value == 0:
        return "0"
    return format(value.normalize(), "f")


def calculate_reimbursement(city: str, role: str, nightly_amounts: list) -> dict:
    """按制度限额计算限额内金额与超额，返回规范化事实。"""
    cap, clause = limit(city, role)
    amounts = [Decimal(str(x)) for x in nightly_amounts]
    approved = sum((min(amount, Decimal(cap)) for amount in amounts), Decimal(0))
    total = sum(amounts, Decimal(0))
    return {
        "cap": cap,
        "approved": _decimal_str(approved),
        "excess": _decimal_str(total - approved),
        "total": _decimal_str(total),
        "clause": clause,
        "source": POLICY_SOURCE,
    }


TOOL_FUNCS = MappingProxyType({"calculate_reimbursement": calculate_reimbursement})


def execute_tool(
    name: str,
    arguments: dict,
    *,
    timeout_ms: int = TOOL_TIMEOUT_MS,
    funcs=None,
) -> dict:
    """按白名单执行只读工具，失败或超时转换为受控异常。"""
    if name not in TOOL_FUNCS:
        raise ToolValidationError("unknown_tool", f"未知工具名：{name!r}")
    func = funcs[name] if funcs is not None else TOOL_FUNCS[name]
    started = time.monotonic()
    executor = concurrent.futures.ThreadPoolExecutor(
        max_workers=1, thread_name_prefix="lab-tool"
    )
    future = executor.submit(func, **arguments)
    try:
        result = future.result(timeout=timeout_ms / 1000)
    except concurrent.futures.TimeoutError as exc:
        future.cancel()
        executor.shutdown(wait=False, cancel_futures=True)
        raise ToolTimeout(f"工具 {name} 超时（>{timeout_ms}ms）") from exc
    except Exception as exc:  # noqa: BLE001 — 工具异常统一包装
        executor.shutdown(wait=False)
        message = str(exc) or type(exc).__name__
        raise ToolError(message) from exc
    executor.shutdown(wait=False)
    elapsed_ms = max(0, int(round((time.monotonic() - started) * 1000)))
    return {
        "name": name,
        "arguments": arguments,
        "result": result,
        "elapsed_ms": elapsed_ms,
    }


def render_expense(results: list[dict]) -> dict | None:
    """程序根据工具事实渲染最终输出；缺关键事实返回 None。"""
    calc = next((item for item in results if item.get("name") == "calculate_reimbursement"), None)
    if calc is None:
        return None
    data = calc.get("result")
    if not isinstance(data, dict):
        return None
    try:
        cap = data["cap"]
        approved = data["approved"]
        excess = data["excess"]
        source = data["source"]
        clause = data["clause"]
        draft = (
            f"每晚上限 {cap} 元，限额内 {Decimal(approved):.2f} 元，"
            f"超额 {Decimal(excess):.2f} 元。特殊情况需审批。"
        )
    except (KeyError, TypeError, InvalidOperation, ValueError):
        return None
    return {
        "draft": draft,
        "citations": [{"source": source, "text": clause}],
        "warnings": [],
        "facts": {"cap": cap, "approved": approved, "excess": excess},
    }

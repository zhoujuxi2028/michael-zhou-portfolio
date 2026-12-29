"""角色权限矩阵与可见性 SQL 片段（纯函数，不访问数据库）。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

ROLES = frozenset({"operator", "reviewer", "admin"})
NOT_FOUND_MESSAGE = "记录不存在或无权访问"
PERMISSION_DENIED_MESSAGE = "当前角色无权执行此操作"


class LabError(Exception):
    """工作台业务异常基类。"""


class PermissionDenied(LabError):
    """当前角色无权执行该类动作；不包含资源存在性信息。"""

    def __init__(self, message: str = PERMISSION_DENIED_MESSAGE):
        super().__init__(message)


class NotFound(LabError):
    """资源不存在或当前 actor 不可见，统一消息避免泄露存在性。"""

    def __init__(self, message: str = NOT_FOUND_MESSAGE):
        super().__init__(message)


@dataclass(frozen=True)
class Actor:
    id: str
    username: str
    role: str  # operator | reviewer | admin
    session_version: int | None = None


def _role(actor) -> str | None:
    if actor is None:
        return None
    role = getattr(actor, "role", None)
    return role if role in ROLES else None


def _value(obj, key):
    if obj is None:
        return None
    if isinstance(obj, Mapping):
        return obj.get(key)
    return getattr(obj, key, None)


def _actor_id(actor) -> str | None:
    aid = getattr(actor, "id", None)
    return aid if isinstance(aid, str) and aid else None


def can_execute(actor) -> bool:
    return _role(actor) in ("operator", "admin")


def can_view_run(actor, run) -> bool:
    role = _role(actor)
    if run is None:
        return False
    owner = _value(run, "owner_id")
    if role == "admin":
        return True
    if role == "reviewer":
        return owner is not None
    if role == "operator":
        return owner is not None and owner == _actor_id(actor)
    return False


def can_revise_run(actor, run) -> bool:
    if run is None or _value(run, "status") != "review":
        return False
    return can_view_run(actor, run)


def can_retry_parent(actor, parent) -> bool:
    if not can_execute(actor) or parent is None:
        return False
    return can_view_run(actor, parent)


def can_link_upstream(actor, upstream) -> bool:
    role = _role(actor)
    if role not in ("operator", "admin"):
        return False
    if upstream is None:
        return False
    return can_view_run(actor, upstream)


def can_export_run(actor, run) -> bool:
    return can_view_run(actor, run)


def can_view_tasks(actor) -> bool:
    return _role(actor) is not None


def can_manage_index(actor) -> bool:
    return _role(actor) == "admin"


def can_manage_users(actor) -> bool:
    return _role(actor) == "admin"


def can_view_audit(actor, entry) -> bool:
    role = _role(actor)
    if role is None or entry is None:
        return False
    if role == "admin":
        return True
    entry_actor = _value(entry, "actor_id")
    return entry_actor is not None and entry_actor == _actor_id(actor)


def can_export_audit(actor) -> bool:
    return _role(actor) == "admin"


def can_verify_audit(actor) -> bool:
    return _role(actor) == "admin"


def runs_visibility(actor) -> tuple[str, tuple]:
    role = _role(actor)
    if role == "admin":
        return ("1=1", ())
    if role == "reviewer":
        return ("owner_id IS NOT NULL", ())
    if role == "operator":
        aid = _actor_id(actor)
        if aid is None:
            return ("0=1", ())
        return ("owner_id IS ?", (aid,))
    return ("0=1", ())


def tasks_visibility(actor) -> tuple[str, tuple]:
    return runs_visibility(actor)


def audit_visibility(actor) -> tuple[str, tuple]:
    role = _role(actor)
    if role == "admin":
        return ("1=1", ())
    if role in ("operator", "reviewer"):
        aid = _actor_id(actor)
        if aid is None:
            return ("0=1", ())
        return ("actor_id = ?", (aid,))
    return ("0=1", ())

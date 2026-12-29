import sqlite3
from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import pytest

from lab.permissions import (
    NOT_FOUND_MESSAGE,
    PERMISSION_DENIED_MESSAGE,
    Actor,
    LabError,
    NotFound,
    PermissionDenied,
    audit_visibility,
    can_execute,
    can_export_audit,
    can_export_run,
    can_link_upstream,
    can_manage_index,
    can_manage_users,
    can_retry_parent,
    can_revise_run,
    can_verify_audit,
    can_view_audit,
    can_view_run,
    can_view_tasks,
    runs_visibility,
    tasks_visibility,
)

OP = Actor("op-1", "op", "operator")
REV = Actor("rev-1", "rev", "reviewer")
ADM = Actor("adm-1", "adm", "admin")
UNKNOWN = Actor("x-1", "x", "guest")


def make_run(owner, status="review", rid="r1"):
    return {"id": rid, "owner_id": owner, "status": status}


def test_actor_is_frozen_and_error_hierarchy():
    assert isinstance(PermissionDenied(), LabError)
    assert isinstance(NotFound(), LabError)
    assert str(PermissionDenied()) == PERMISSION_DENIED_MESSAGE
    assert str(NotFound()) == NOT_FOUND_MESSAGE == "记录不存在或无权访问"
    with pytest.raises(FrozenInstanceError):
        OP.role = "admin"


def test_can_execute_matrix_and_fail_closed():
    assert can_execute(OP) is True
    assert can_execute(ADM) is True
    assert can_execute(REV) is False
    for bad in (UNKNOWN, Actor("a", "a", "ADMIN"), Actor("b", "b", "")):
        assert can_execute(bad) is False


def test_can_view_run_matrix():
    op_own = make_run("op-1")
    op_other = make_run("op-2")
    rev_own = make_run("rev-1")
    legacy = make_run(None)
    assert can_view_run(OP, op_own) is True
    assert can_view_run(OP, op_other) is False
    assert can_view_run(OP, legacy) is False
    assert can_view_run(REV, rev_own) is True
    assert can_view_run(REV, op_other) is True
    assert can_view_run(REV, legacy) is False
    assert can_view_run(ADM, op_own) is True
    assert can_view_run(ADM, op_other) is True
    assert can_view_run(ADM, rev_own) is True
    assert can_view_run(ADM, legacy) is True
    for run in (op_own, legacy):
        assert can_view_run(UNKNOWN, run) is False
    assert can_view_run(OP, None) is False
    # 支持属性对象而不只是 dict
    assert can_view_run(OP, SimpleNamespace(owner_id="op-1", status="review"))


def test_can_revise_run_requires_review_and_visibility():
    op_own_review = make_run("op-1", "review")
    op_own_done = make_run("op-1", "needs_input")
    op_other = make_run("op-2", "review")
    rev_review = make_run("rev-1", "review")
    rev_done = make_run("rev-1", "failed")
    legacy_review = make_run(None, "review")
    legacy_done = make_run(None, "needs_input")
    assert can_revise_run(OP, op_own_review) is True
    assert can_revise_run(OP, op_own_done) is False
    assert can_revise_run(OP, op_other) is False
    assert can_revise_run(OP, legacy_review) is False
    assert can_revise_run(REV, rev_review) is True
    assert can_revise_run(REV, op_other) is True
    assert can_revise_run(REV, rev_done) is False
    assert can_revise_run(REV, legacy_review) is False
    assert can_revise_run(ADM, op_other) is True
    assert can_revise_run(ADM, legacy_review) is True
    assert can_revise_run(ADM, legacy_done) is False
    assert can_revise_run(UNKNOWN, op_own_review) is False
    assert can_revise_run(ADM, None) is False


def test_can_retry_parent_matrix():
    op_own = make_run("op-1", "review")
    op_other = make_run("op-2", "review")
    rev_own = make_run("rev-1", "review")
    legacy = make_run(None, "review")
    assert can_retry_parent(OP, op_own) is True
    assert can_retry_parent(OP, op_other) is False
    assert can_retry_parent(OP, legacy) is False
    assert can_retry_parent(REV, rev_own) is False
    assert can_retry_parent(REV, op_own) is False
    assert can_retry_parent(ADM, op_own) is True
    assert can_retry_parent(ADM, op_other) is True
    assert can_retry_parent(ADM, legacy) is True
    assert can_retry_parent(OP, None) is False
    assert can_retry_parent(ADM, None) is False
    assert can_retry_parent(UNKNOWN, op_own) is False


def test_can_link_upstream_matrix():
    op_own = make_run("op-1", "review")
    op_other = make_run("op-2", "review")
    rev_own = make_run("rev-1", "review")
    legacy = make_run(None, "review")
    assert can_link_upstream(OP, op_own) is True
    assert can_link_upstream(OP, op_other) is False
    assert can_link_upstream(OP, legacy) is False
    assert can_link_upstream(REV, rev_own) is False
    assert can_link_upstream(REV, op_own) is False
    assert can_link_upstream(REV, legacy) is False
    assert can_link_upstream(ADM, op_own) is True
    assert can_link_upstream(ADM, legacy) is True
    assert can_link_upstream(OP, None) is False
    assert can_link_upstream(UNKNOWN, op_own) is False


def test_export_run_and_tasks_and_admin_features():
    op_own = make_run("op-1")
    op_other = make_run("op-2")
    rev_own = make_run("rev-1")
    legacy = make_run(None)
    assert can_export_run(OP, op_own) is True
    assert can_export_run(OP, op_other) is False
    assert can_export_run(OP, legacy) is False
    assert can_export_run(REV, rev_own) is True
    assert can_export_run(REV, op_other) is True
    assert can_export_run(REV, legacy) is False
    assert can_export_run(ADM, legacy) is True
    assert can_export_run(UNKNOWN, op_own) is False
    assert can_export_run(OP, None) is False

    for actor in (OP, REV, ADM):
        assert can_view_tasks(actor) is True
    assert can_view_tasks(UNKNOWN) is False

    assert can_manage_index(ADM) is True
    assert can_manage_index(OP) is False
    assert can_manage_index(REV) is False
    assert can_manage_index(UNKNOWN) is False
    assert can_manage_users(ADM) is True
    assert can_manage_users(OP) is False
    assert can_manage_users(REV) is False
    assert can_manage_users(UNKNOWN) is False
    assert can_export_audit(ADM) is True
    assert can_export_audit(OP) is False
    assert can_export_audit(REV) is False
    assert can_export_audit(UNKNOWN) is False
    assert can_verify_audit(ADM) is True
    assert can_verify_audit(OP) is False
    assert can_verify_audit(REV) is False
    assert can_verify_audit(UNKNOWN) is False


def test_can_view_audit_matrix():
    op_entry = {"id": 1, "actor_id": "op-1"}
    rev_entry = {"id": 2, "actor_id": "rev-1"}
    system_entry = {"id": 3, "actor_id": None}
    assert can_view_audit(OP, op_entry) is True
    assert can_view_audit(OP, rev_entry) is False
    assert can_view_audit(OP, system_entry) is False
    assert can_view_audit(REV, rev_entry) is True
    assert can_view_audit(REV, op_entry) is False
    assert can_view_audit(REV, system_entry) is False
    for entry in (op_entry, rev_entry, system_entry):
        assert can_view_audit(ADM, entry) is True
        assert can_view_audit(UNKNOWN, entry) is False
    assert can_view_audit(OP, None) is False
    assert can_view_audit(ADM, SimpleNamespace(actor_id="op-1")) is True


def test_visibility_sql_fragments():
    assert runs_visibility(ADM) == ("1=1", ())
    assert runs_visibility(REV) == ("owner_id IS NOT NULL", ())
    assert runs_visibility(OP) == ("owner_id IS ?", ("op-1",))
    assert runs_visibility(UNKNOWN) == ("0=1", ())

    assert tasks_visibility(ADM) == ("1=1", ())
    assert tasks_visibility(REV) == ("owner_id IS NOT NULL", ())
    assert tasks_visibility(OP) == ("owner_id IS ?", ("op-1",))
    assert tasks_visibility(UNKNOWN) == ("0=1", ())

    assert audit_visibility(ADM) == ("1=1", ())
    assert audit_visibility(REV) == ("actor_id = ?", ("rev-1",))
    assert audit_visibility(OP) == ("actor_id = ?", ("op-1",))
    assert audit_visibility(UNKNOWN) == ("0=1", ())


def test_visibility_sql_executes_with_null_safety():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE runs(id INTEGER, owner_id TEXT)")
        conn.executemany(
            "INSERT INTO runs VALUES(?,?)",
            [(1, "op-1"), (2, "rev-1"), (3, None)],
        )
        expected = {
            OP: [1],
            REV: [2, 1],
            ADM: [1, 2, 3],
            UNKNOWN: [],
        }
        for actor, ids in expected.items():
            clause, params = runs_visibility(actor)
            got = [
                r[0]
                for r in conn.execute(
                    f"SELECT id FROM runs WHERE {clause} ORDER BY id", params
                )
            ]
            assert got == sorted(ids)

        conn.execute("CREATE TABLE audit_log(id INTEGER, actor_id TEXT)")
        conn.executemany(
            "INSERT INTO audit_log VALUES(?,?)",
            [(1, "op-1"), (2, "rev-1"), (3, None)],
        )
        expected_audit = {
            OP: [1],
            REV: [2],
            ADM: [1, 2, 3],
            UNKNOWN: [],
        }
        for actor, ids in expected_audit.items():
            clause, params = audit_visibility(actor)
            got = [
                r[0]
                for r in conn.execute(
                    f"SELECT id FROM audit_log WHERE {clause} ORDER BY id", params
                )
            ]
            assert got == sorted(ids)
    finally:
        conn.close()

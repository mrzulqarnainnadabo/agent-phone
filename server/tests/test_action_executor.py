"""Tests for the transaction-safe approved action executor (workspace.create_task)."""
import asyncio
import json
import uuid

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

from app import action_executor, core_helpers
from app.main import app
from app.workspace import ensure_workspace_tables
import app.auth as auth_module


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(core_helpers, "DB_PATH", tmp_path / "action-executor-test.sqlite3")
    monkeypatch.setattr(core_helpers, "APP_LOGIN_PASSWORD", "test-owner-password")
    monkeypatch.setattr(core_helpers, "SESSION_SECRET", "test-session-secret-at-least-32-characters")
    monkeypatch.setattr(auth_module, "APP_LOGIN_PASSWORD", "test-owner-password")
    monkeypatch.setattr(auth_module, "SESSION_SECRET", "test-session-secret-at-least-32-characters")
    with TestClient(app) as test_client:
        async def init_workspace():
            db = await core_helpers.get_db()
            try:
                await ensure_workspace_tables(db)
            finally:
                await db.close()

        asyncio.run(init_workspace())
        yield test_client


def headers():
    return {"Authorization": f"Bearer {core_helpers.create_session_token()}"}


def _create_agent(client, handle="worker"):
    response = client.post(
        "/api/v1/agents",
        headers=headers(),
        json={"name": handle.title(), "handle": handle, "purpose": "Execute approved workspace tasks"},
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _grant(agent_id, capability="workspace", level="consequential"):
    async def run():
        db = await core_helpers.get_db()
        try:
            await db.execute(
                "INSERT OR REPLACE INTO agent_permissions (id,agent_id,capability,level) VALUES (?,?,?,?)",
                (f"perm-{uuid.uuid4().hex[:8]}", agent_id, capability, level),
            )
            await db.commit()
        finally:
            await db.close()

    asyncio.run(run())


def _create_approval(client, agent_id, payload=None, action_type="workspace.create_task"):
    body = {
        "agent_id": agent_id,
        "title": "Create follow-up task",
        "description": "Owner-approved internal workspace task creation",
        "action_type": action_type,
        "action_level": "consequential",
        "action_payload": payload if payload is not None else {
            "title": "Follow up with partner",
            "description": "Send the approved project summary",
            "priority": "high",
        },
    }
    response = client.post("/api/v1/approvals", headers=headers(), json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _approve(client, approval_id):
    response = client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        headers=headers(),
        json={"note": "Reviewed and approved"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _execute(client, approval_id):
    return client.post(f"/api/v1/approvals/{approval_id}/execute", headers=headers())


async def _fetch_one(sql, params=()):
    db = await core_helpers.get_db()
    try:
        cur = await db.execute(sql, params)
        row = await cur.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def _fetch_all(sql, params=()):
    db = await core_helpers.get_db()
    try:
        cur = await db.execute(sql, params)
        return [dict(row) for row in await cur.fetchall()]
    finally:
        await db.close()


async def _execute_sql(sql, params=()):
    db = await core_helpers.get_db()
    try:
        await db.execute(sql, params)
        await db.commit()
    finally:
        await db.close()


async def _execute_without_foreign_keys(sql, params=()):
    db = await core_helpers.get_db()
    try:
        await db.execute("PRAGMA foreign_keys = OFF")
        await db.execute(sql, params)
        await db.commit()
    finally:
        await db.close()


def _task_count():
    return asyncio.run(_fetch_one("SELECT COUNT(*) AS c FROM workspace_tasks"))["c"]


def _approval(approval_id):
    return asyncio.run(_fetch_one("SELECT * FROM approvals WHERE id=?", (approval_id,)))


def _executions(approval_id):
    return asyncio.run(_fetch_all(
        "SELECT * FROM approval_executions WHERE approval_id=? ORDER BY created_at",
        (approval_id,),
    ))


def test_approved_action_creates_task_exactly_once_with_audit(client):
    project = client.post(
        "/api/v1/workspace/projects",
        headers=headers(),
        json={"name": "Milestone Project"},
    ).json()
    agent_id = _create_agent(client, "executor")
    _grant(agent_id)
    assignee_id = _create_agent(client, "assignee")
    payload = {
        "title": "Verify approved task execution",
        "description": "Created only through the approval-bound executor",
        "project_id": project["id"],
        "priority": "urgent",
        "due_date": "2026-12-31",
        "assigned_agent_id": assignee_id,
    }
    approval = _create_approval(client, agent_id, payload)
    _approve(client, approval["id"])

    response = _execute(client, approval["id"])
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["execution_status"] == "executed"
    assert result["action_type"] == "workspace.create_task"
    assert result["approval_id"] == approval["id"]
    assert result["payload_hash"] == approval["payload_hash"]
    task_id = result["task_id"]
    assert task_id.startswith("tsk-")

    tasks = client.get(f"/api/v1/workspace/tasks?project_id={project['id']}", headers=headers())
    assert tasks.status_code == 200
    assert len(tasks.json()) == 1
    task = tasks.json()[0]
    assert task["id"] == task_id
    assert task["title"] == payload["title"]
    assert task["description"] == payload["description"]
    assert task["priority"] == "urgent"
    assert task["due_date"] == "2026-12-31"
    assert task["assigned_agent_id"] == assignee_id
    assert task["status"] == "todo"

    stored = _approval(approval["id"])
    assert stored["executed_at"] is not None
    assert json.loads(stored["execution_result_json"])["task_id"] == task_id

    audits = _executions(approval["id"])
    assert len(audits) == 1
    audit = audits[0]
    assert audit["approval_id"] == approval["id"]
    assert audit["agent_id"] == agent_id
    assert audit["action_type"] == "workspace.create_task"
    assert audit["payload_hash"] == approval["payload_hash"]
    assert audit["status"] == "executed"
    assert audit["task_id"] == task_id
    assert audit["failure_code"] is None
    assert audit["created_at"]

    replay = _execute(client, approval["id"])
    assert replay.status_code == 409
    assert _task_count() == 1
    assert len([row for row in _executions(approval["id"]) if row["status"] == "executed"]) == 1


def test_execution_endpoint_requires_owner_authentication(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    response = client.post(f"/api/v1/approvals/{approval['id']}/execute")
    assert response.status_code == 401
    assert _task_count() == 0


def test_pending_approval_is_rejected(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)

    response = _execute(client, approval["id"])
    assert response.status_code == 409
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["status"] == "pending"
    assert stored["executed_at"] is None


def test_rejected_approval_is_rejected(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    rejected = client.post(
        f"/api/v1/approvals/{approval['id']}/reject",
        headers=headers(),
        json={"note": "No"},
    )
    assert rejected.status_code == 200

    response = _execute(client, approval["id"])
    assert response.status_code == 409
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["status"] == "rejected"
    assert stored["executed_at"] is None


def test_expired_approval_is_rejected(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])
    asyncio.run(_execute_sql(
        "UPDATE approvals SET expires_at=? WHERE id=?",
        ("2000-01-01T00:00:00+00:00", approval["id"]),
    ))

    response = _execute(client, approval["id"])
    assert response.status_code == 409
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["status"] == "expired"
    assert stored["executed_at"] is None


def test_modified_payload_is_rejected(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])
    altered = json.dumps({"title": "Changed after approval", "priority": "low"})
    asyncio.run(_execute_sql(
        "UPDATE approvals SET action_payload_json=? WHERE id=?",
        (altered, approval["id"]),
    ))

    response = _execute(client, approval["id"])
    assert response.status_code == 409
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["executed_at"] is None


@pytest.mark.parametrize("action_type,payload", [
    ("workspace.delete_task", {"title": "Delete something"}),
    ("messaging.send", {"body": "hello"}),
    ("shell.exec", {"command": "id"}),
    ("unknown.action", {"title": "Something"}),
])
def test_wrong_or_unknown_action_type_is_rejected(client, action_type, payload):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id, payload=payload, action_type=action_type)
    _approve(client, approval["id"])

    response = _execute(client, approval["id"])
    assert response.status_code == 400
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["executed_at"] is None


@pytest.mark.parametrize("payload", [
    {"title": "Valid title", "status": "done"},
    {"title": "Valid title", "unexpected": True},
    {"title": "x"},
    {"title": "   "},
    {"description": "Missing title"},
    {"title": "Valid title", "priority": "critical"},
    {"title": "Valid title", "due_date": "tomorrow"},
    {"title": "Valid title", "due_date": "2026-1-1"},
    {"title": "Valid title", "project_id": 123},
])
def test_invalid_or_unexpected_payload_fields_are_rejected(client, payload):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id, payload=payload)
    _approve(client, approval["id"])

    response = _execute(client, approval["id"])
    assert response.status_code == 422
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["executed_at"] is None


def test_inactive_agent_is_rejected(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])
    paused = client.patch(
        f"/api/v1/agents/{agent_id}",
        headers=headers(),
        json={"status": "paused"},
    )
    assert paused.status_code == 200

    response = _execute(client, approval["id"])
    assert response.status_code == 403
    assert _task_count() == 0
    assert _approval(approval["id"])["executed_at"] is None


def test_missing_agent_is_rejected(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])
    asyncio.run(_execute_without_foreign_keys(
        "UPDATE approvals SET agent_id=? WHERE id=?",
        ("agent-missing", approval["id"]),
    ))

    response = _execute(client, approval["id"])
    assert response.status_code == 403
    assert _task_count() == 0
    assert _approval(approval["id"])["executed_at"] is None


def test_missing_capability_is_rejected(client):
    agent_id = _create_agent(client)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])

    response = _execute(client, approval["id"])
    assert response.status_code == 403
    assert _task_count() == 0
    assert _approval(approval["id"])["executed_at"] is None


@pytest.mark.parametrize("level", ["read", "draft"])
def test_insufficient_permission_level_is_rejected(client, level):
    agent_id = _create_agent(client)
    _grant(agent_id, "workspace", level)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])

    response = _execute(client, approval["id"])
    assert response.status_code == 403
    assert _task_count() == 0
    assert _approval(approval["id"])["executed_at"] is None


def test_approval_belonging_to_another_agent_is_rejected(client):
    owner_agent = _create_agent(client, "owner-agent")
    other_agent = _create_agent(client, "other-agent")
    _grant(owner_agent)
    _grant(other_agent)
    approval = _create_approval(client, owner_agent)
    _approve(client, approval["id"])

    async def execute_as_other_agent():
        db = await core_helpers.get_db()
        try:
            return await action_executor.execute_approved_action(
                db,
                approval_id=approval["id"],
                expected_agent_id=other_agent,
            )
        finally:
            await db.close()

    with pytest.raises(HTTPException) as exc:
        asyncio.run(execute_as_other_agent())
    assert exc.value.status_code == 403
    assert _task_count() == 0
    assert _approval(approval["id"])["executed_at"] is None


def test_replay_attempt_is_rejected(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])

    first = _execute(client, approval["id"])
    assert first.status_code == 200
    second = _execute(client, approval["id"])
    assert second.status_code == 409
    assert _task_count() == 1
    statuses = [row["status"] for row in _executions(approval["id"])]
    assert statuses.count("executed") == 1


def test_concurrent_execution_attempts_create_one_task(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])

    async def execute_one():
        db = await core_helpers.get_db()
        try:
            return await action_executor.execute_approved_action(
                db,
                approval_id=approval["id"],
            )
        finally:
            await db.close()

    async def execute_many():
        return await asyncio.gather(*(execute_one() for _ in range(8)), return_exceptions=True)

    results = asyncio.run(execute_many())
    successes = [item for item in results if isinstance(item, dict)]
    failures = [item for item in results if isinstance(item, HTTPException)]
    assert len(successes) == 1
    assert len(failures) == 7
    assert all(item.status_code == 409 for item in failures)
    assert _task_count() == 1
    executed = [row for row in _executions(approval["id"]) if row["status"] == "executed"]
    assert len(executed) == 1
    assert _approval(approval["id"])["executed_at"] is not None


def test_task_insertion_failure_rolls_back_approval_consumption(client, monkeypatch):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])

    async def fail_task_insert(*args, **kwargs):
        raise RuntimeError("simulated task insertion failure")

    monkeypatch.setattr(action_executor, "_insert_workspace_task", fail_task_insert)
    response = _execute(client, approval["id"])
    assert response.status_code == 500
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["status"] == "approved"
    assert stored["executed_at"] is None
    assert stored["execution_result_json"] is None
    audits = _executions(approval["id"])
    assert len(audits) == 1
    assert audits[0]["status"] == "failed"
    assert audits[0]["failure_code"] == "execution_failed"
    assert audits[0]["task_id"] is None


def test_audit_insertion_failure_rolls_back_task_and_approval_consumption(client, monkeypatch):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])

    async def fail_audit_insert(*args, **kwargs):
        raise RuntimeError("simulated audit insertion failure")

    monkeypatch.setattr(action_executor, "_insert_execution_audit", fail_audit_insert)
    response = _execute(client, approval["id"])
    assert response.status_code == 500
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["status"] == "approved"
    assert stored["executed_at"] is None
    assert stored["execution_result_json"] is None
    assert _executions(approval["id"]) == []


def _set_policy(agent_id, field="consequential_action", value="deny", ignore_check=False):
    async def run():
        db = await core_helpers.get_db()
        try:
            if ignore_check:
                await db.execute("PRAGMA ignore_check_constraints = ON")
            await db.execute(
                f"UPDATE approval_policies SET {field}=? WHERE agent_id=?",
                (value, agent_id),
            )
            await db.commit()
        finally:
            await db.close()

    asyncio.run(run())


def _delete_policy(agent_id):
    asyncio.run(_execute_sql("DELETE FROM approval_policies WHERE agent_id=?", (agent_id,)))


def test_approval_detail_exposes_exact_stored_payload_for_owner_review(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    payload = {
        "title": "Review exact payload",
        "description": "All fields must be visible before approval",
        "project_id": None,
        "priority": "high",
        "due_date": "2026-12-31",
        "assigned_agent_id": None,
    }
    approval = _create_approval(client, agent_id, payload)
    stored = _approval(approval["id"])

    response = client.get(f"/api/v1/approvals/{approval['id']}", headers=headers())
    assert response.status_code == 200, response.text
    detail = response.json()
    assert detail["action_type"] == "workspace.create_task"
    assert detail["action_level"] == "consequential"
    assert detail["action_payload_json"] == stored["action_payload_json"]
    assert detail["action_payload_json"] == approval["action_payload_json"]
    assert json.loads(detail["action_payload_json"]) == payload
    assert detail["payload_hash"] == stored["payload_hash"] == approval["payload_hash"]
    assert detail["expires_at"] == stored["expires_at"] == approval["expires_at"]
    assert detail["payload_verified"] is True
    assert detail["payload_error"] is None
    assert detail["payload_expired"] is False


def test_approval_detail_requires_owner_authentication(client):
    agent_id = _create_agent(client)
    approval = _create_approval(client, agent_id)
    response = client.get(f"/api/v1/approvals/{approval['id']}")
    assert response.status_code == 401


def test_approval_detail_reports_payload_integrity_failure(client):
    agent_id = _create_agent(client)
    approval = _create_approval(client, agent_id)
    asyncio.run(_execute_sql(
        "UPDATE approvals SET action_payload_json=? WHERE id=?",
        (json.dumps({"title": "Changed after review"}), approval["id"]),
    ))

    response = client.get(f"/api/v1/approvals/{approval['id']}", headers=headers())
    assert response.status_code == 200
    detail = response.json()
    assert detail["payload_verified"] is False
    assert detail["payload_error"]


def test_matching_action_level_executes(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])

    response = _execute(client, approval["id"])
    assert response.status_code == 200, response.text
    assert response.json()["execution_status"] == "executed"
    assert _task_count() == 1


@pytest.mark.parametrize("action_level", ["read", "draft"])
def test_action_level_mismatch_is_rejected(client, action_level):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    asyncio.run(_execute_sql(
        "UPDATE approvals SET action_level=? WHERE id=?",
        (action_level, approval["id"]),
    ))
    _approve(client, approval["id"])

    response = _execute(client, approval["id"])
    assert response.status_code == 409
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["executed_at"] is None
    audits = _executions(approval["id"])
    assert len(audits) == 1
    assert audits[0]["status"] == "rejected"
    assert audits[0]["failure_code"] == "action_level_mismatch"


@pytest.mark.parametrize("policy_value", ["allow", "ask"])
def test_permitted_policy_allows_execution(client, policy_value):
    agent_id = _create_agent(client)
    _grant(agent_id)
    _set_policy(agent_id, "consequential_action", policy_value)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])

    response = _execute(client, approval["id"])
    assert response.status_code == 200, response.text
    assert _task_count() == 1


def test_explicit_policy_deny_blocks_execution_and_cannot_be_bypassed(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])
    _set_policy(agent_id, "consequential_action", "deny")

    response = _execute(client, approval["id"])
    assert response.status_code == 403
    assert _task_count() == 0
    stored = _approval(approval["id"])
    assert stored["status"] == "approved"
    assert stored["executed_at"] is None
    audits = _executions(approval["id"])
    assert len(audits) == 1
    assert audits[0]["status"] == "rejected"
    assert audits[0]["failure_code"] == "policy_denied"

    async def execute_directly():
        db = await core_helpers.get_db()
        try:
            return await action_executor.execute_approved_action(
                db,
                approval_id=approval["id"],
            )
        finally:
            await db.close()

    with pytest.raises(HTTPException) as exc:
        asyncio.run(execute_directly())
    assert exc.value.status_code == 403
    assert _task_count() == 0


def test_missing_policy_fails_closed(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])
    _delete_policy(agent_id)

    response = _execute(client, approval["id"])
    assert response.status_code == 403
    assert _task_count() == 0
    assert _approval(approval["id"])["executed_at"] is None
    audits = _executions(approval["id"])
    assert audits[0]["failure_code"] == "policy_missing"


def test_invalid_policy_fails_closed(client):
    agent_id = _create_agent(client)
    _grant(agent_id)
    approval = _create_approval(client, agent_id)
    _approve(client, approval["id"])
    _set_policy(agent_id, "consequential_action", "invalid", ignore_check=True)

    response = _execute(client, approval["id"])
    assert response.status_code == 403
    assert _task_count() == 0
    assert _approval(approval["id"])["executed_at"] is None
    audits = _executions(approval["id"])
    assert audits[0]["failure_code"] == "policy_invalid"

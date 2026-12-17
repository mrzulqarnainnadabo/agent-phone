"""Transaction-safe executor for approved internal actions.

Only actions explicitly registered in ACTION_REGISTRY can be executed.
The executor never makes external network calls inside its transaction.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal, Optional
import json
import uuid

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.approval_create import (
    ApprovalConsumeError,
    consume_verified_approval_in_tx,
    now_iso,
    validate_approved_action_in_tx,
)
from app.workspace import TaskCreate


class CreateTaskActionPayload(BaseModel):
    """Strict payload for the single registered action workspace.create_task."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., max_length=200)
    description: str = Field(default="", max_length=8000)
    project_id: Optional[str] = Field(default=None, max_length=100)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    due_date: Optional[str] = None
    assigned_agent_id: Optional[str] = Field(default=None, max_length=100)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2 or len(cleaned) > 200:
            raise ValueError("title must be between 2 and 200 characters")
        return cleaned

    @field_validator("project_id", "assigned_agent_id")
    @classmethod
    def validate_identifier(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if (
            not cleaned
            or len(cleaned) > 100
            or any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in cleaned)
        ):
            raise ValueError("identifier is invalid")
        return cleaned

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        try:
            parsed = date.fromisoformat(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("due_date must be an ISO date (YYYY-MM-DD)") from exc
        if parsed.isoformat() != value:
            raise ValueError("due_date must be an ISO date (YYYY-MM-DD)")
        return value


@dataclass(frozen=True)
class ActionSpec:
    action_type: str
    required_capability: str
    required_level: str
    policy_field: str
    payload_model: type[BaseModel]
    executor: object


PERMISSION_LEVELS = {"read": 0, "draft": 1, "consequential": 2}


async def _insert_workspace_task(db, *, task_id: str, task_body: TaskCreate, now: str) -> None:
    completed_at = now if task_body.status == "done" else None
    await db.execute(
        "INSERT INTO workspace_tasks "
        "(id,project_id,title,description,status,priority,due_date,assigned_agent_id,created_at,updated_at,completed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (
            task_id,
            task_body.project_id,
            task_body.title.strip(),
            task_body.description,
            task_body.status,
            task_body.priority,
            task_body.due_date,
            task_body.assigned_agent_id,
            now,
            now,
            completed_at,
        ),
    )


async def _execute_workspace_create_task(db, *, task_body: TaskCreate, now: str) -> str:
    task_id = f"tsk-{uuid.uuid4().hex[:10]}"
    await _insert_workspace_task(db, task_id=task_id, task_body=task_body, now=now)
    return task_id


async def _insert_execution_audit(
    db,
    *,
    audit_id: str,
    approval_id: str,
    agent_id: Optional[str],
    action_type: str,
    payload_hash: Optional[str],
    status: str,
    task_id: Optional[str],
    failure_code: Optional[str],
    created_at: str,
) -> None:
    await db.execute(
        "INSERT INTO approval_executions "
        "(id,approval_id,agent_id,action_type,payload_hash,status,task_id,failure_code,created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (
            audit_id,
            approval_id,
            agent_id,
            action_type,
            payload_hash,
            status,
            task_id,
            failure_code,
            created_at,
        ),
    )


ACTION_REGISTRY: dict[str, ActionSpec] = {
    "workspace.create_task": ActionSpec(
        action_type="workspace.create_task",
        required_capability="workspace",
        required_level="consequential",
        policy_field="consequential_action",
        payload_model=CreateTaskActionPayload,
        executor=_execute_workspace_create_task,
    ),
}


async def _record_failure_audit_best_effort(
    db,
    *,
    context: dict,
    status: str,
    failure_code: str,
) -> None:
    if not context.get("approval_loaded"):
        return
    try:
        if db.in_transaction:
            await db.rollback()
        await _insert_execution_audit(
            db,
            audit_id=f"aex-{uuid.uuid4().hex[:12]}",
            approval_id=context["approval_id"],
            agent_id=context.get("agent_id"),
            action_type=context.get("action_type") or "unknown",
            payload_hash=context.get("payload_hash"),
            status=status,
            task_id=None,
            failure_code=failure_code,
            created_at=now_iso(),
        )
        await db.commit()
    except Exception:
        try:
            await db.rollback()
        except Exception:
            pass


async def _mark_expired_best_effort(db, approval_id: str) -> None:
    try:
        if db.in_transaction:
            await db.rollback()
        await db.execute(
            "UPDATE approvals SET status='expired', decided_at=?, decision_note=? "
            "WHERE id=? AND status='approved' AND executed_at IS NULL",
            (now_iso(), "Approval expired before execution.", approval_id),
        )
        await db.commit()
    except Exception:
        try:
            await db.rollback()
        except Exception:
            pass


async def execute_approved_action(
    db,
    *,
    approval_id: str,
    expected_agent_id: Optional[str] = None,
) -> dict:
    """Execute one immutable, owner-approved action exactly once.

    The full sequence runs under one BEGIN IMMEDIATE transaction:
    load and verify approval, authorize the stored agent, consume the approval,
    create the task, persist the result, write the audit row, and commit once.
    """
    if db.in_transaction:
        raise HTTPException(500, "Action executor requires a clean database connection")

    context = {
        "approval_loaded": False,
        "approval_id": approval_id,
        "agent_id": None,
        "action_type": "unknown",
        "payload_hash": None,
    }

    await db.execute("BEGIN IMMEDIATE")
    try:
        pending_row = await (await db.execute(
            "SELECT * FROM approvals WHERE id=?", (approval_id,)
        )).fetchone()
        if pending_row is None:
            raise ApprovalConsumeError(404, "Approval not found", "approval_not_found")
        context.update(
            approval_loaded=True,
            agent_id=pending_row["agent_id"],
            action_type=pending_row["action_type"],
            payload_hash=pending_row["payload_hash"],
        )

        row, payload = await validate_approved_action_in_tx(
            db,
            approval_id=approval_id,
            expected_agent_id=expected_agent_id,
        )
        context.update(
            agent_id=row["agent_id"],
            action_type=row["action_type"],
            payload_hash=row["payload_hash"],
        )

        spec = ACTION_REGISTRY.get(row["action_type"])
        if spec is None:
            raise ApprovalConsumeError(
                400,
                "Action type is not registered for execution",
                "unsupported_action",
            )
        if row["action_level"] != spec.required_level:
            raise ApprovalConsumeError(
                409,
                "Approval action level does not match the registered action",
                "action_level_mismatch",
            )

        try:
            validated = spec.payload_model.model_validate(payload)
            task_body = TaskCreate(**validated.model_dump())
        except (ValidationError, TypeError, ValueError) as exc:
            raise ApprovalConsumeError(
                422,
                "Approved action payload is invalid for this action",
                "invalid_action_payload",
            ) from exc

        agent = await (await db.execute(
            "SELECT * FROM agents WHERE id=?", (row["agent_id"],)
        )).fetchone()
        if agent is None:
            raise ApprovalConsumeError(
                403,
                "Agent not found or not active",
                "agent_unavailable",
            )
        if agent["status"] != "active":
            raise ApprovalConsumeError(403, "Agent is not active", "agent_inactive")

        permission = await (await db.execute(
            "SELECT level FROM agent_permissions WHERE agent_id=? AND capability=?",
            (row["agent_id"], spec.required_capability),
        )).fetchone()
        if (
            permission is None
            or PERMISSION_LEVELS.get(permission["level"], -1)
            < PERMISSION_LEVELS[spec.required_level]
        ):
            raise ApprovalConsumeError(
                403,
                "Agent does not have the required permission",
                "permission_denied",
            )

        policy_row = await (await db.execute(
            "SELECT * FROM approval_policies WHERE agent_id=?",
            (row["agent_id"],),
        )).fetchone()
        if policy_row is None:
            raise ApprovalConsumeError(
                403,
                "Approval policy is missing for this agent",
                "policy_missing",
            )
        try:
            policy_decision = policy_row[spec.policy_field]
        except (IndexError, KeyError):
            raise ApprovalConsumeError(
                403,
                "Approval policy configuration is invalid",
                "policy_invalid",
            )
        if policy_decision not in ("allow", "ask", "deny"):
            raise ApprovalConsumeError(
                403,
                "Approval policy configuration is invalid",
                "policy_invalid",
            )
        if policy_decision == "deny":
            raise ApprovalConsumeError(
                403,
                "Approval policy denies this action",
                "policy_denied",
            )

        if task_body.project_id:
            project = await (await db.execute(
                "SELECT id FROM workspace_projects WHERE id=?",
                (task_body.project_id,),
            )).fetchone()
            if project is None:
                raise ApprovalConsumeError(404, "Project not found", "project_not_found")
        if task_body.assigned_agent_id:
            assignee = await (await db.execute(
                "SELECT id FROM agents WHERE id=? AND status!='archived'",
                (task_body.assigned_agent_id,),
            )).fetchone()
            if assignee is None:
                raise ApprovalConsumeError(
                    404,
                    "Assigned agent not found",
                    "assigned_agent_not_found",
                )

        await consume_verified_approval_in_tx(
            db,
            approval_id=approval_id,
            payload_hash=row["payload_hash"],
        )

        now = now_iso()
        task_id = await spec.executor(db, task_body=task_body, now=now)
        result = {
            "status": "executed",
            "action_type": row["action_type"],
            "task_id": task_id,
            "executed_at": now,
        }
        cur = await db.execute(
            "UPDATE approvals SET execution_result_json=? "
            "WHERE id=? AND executed_at IS NOT NULL",
            (json.dumps(result, ensure_ascii=False)[:12000], approval_id),
        )
        if cur.rowcount != 1:
            raise RuntimeError("Failed to persist approval execution result")

        await _insert_execution_audit(
            db,
            audit_id=f"aex-{uuid.uuid4().hex[:12]}",
            approval_id=approval_id,
            agent_id=row["agent_id"],
            action_type=row["action_type"],
            payload_hash=row["payload_hash"],
            status="executed",
            task_id=task_id,
            failure_code=None,
            created_at=now,
        )
        await db.commit()
        return {
            "ok": True,
            "approval_id": approval_id,
            "action_type": row["action_type"],
            "payload_hash": row["payload_hash"],
            "execution_status": "executed",
            "task_id": task_id,
            "executed_at": now,
        }
    except ApprovalConsumeError as exc:
        await db.rollback()
        if exc.code == "expired":
            await _mark_expired_best_effort(db, approval_id)
        await _record_failure_audit_best_effort(
            db,
            context=context,
            status="rejected",
            failure_code=exc.code,
        )
        raise HTTPException(exc.status_code, exc.detail) from exc
    except Exception as exc:
        await db.rollback()
        await _record_failure_audit_best_effort(
            db,
            context=context,
            status="failed",
            failure_code="execution_failed",
        )
        raise HTTPException(
            500,
            "Approved action execution failed and was rolled back",
        ) from exc

from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from .. import config
from ..assistant.provider import get_provider_status, stream_assistant_response
from ..assistant.rate_limiter import SlidingWindowRateLimiter
from ..assistant.service import MODULE_SUGGESTED_QUESTIONS, build_assistant_turn
from ..auth import format_actor, get_current_user
from ..database import get_active_dataset, record_audit_event, sqlite_cursor
from ..models import AssistantChatRequest

router = APIRouter(prefix="/api/assistant", tags=["assistant"])

_rate_limiter = SlidingWindowRateLimiter(
    max_requests=config.CHAT_RATE_LIMIT_PER_MINUTE,
    window_seconds=60,
)


def get_chat_rate_limiter() -> SlidingWindowRateLimiter:
    return _rate_limiter


@router.get("/context")
def get_assistant_context(
    module: Literal[
        "executive", "forensics", "customers", "initiatives", "simulator", "evidence", "admin"
    ] = Query(default="executive"),
    current_user: dict = Depends(get_current_user),
):
    with sqlite_cursor(config.DB_PATH) as conn:
        active_ds = get_active_dataset(conn)

    provider = get_provider_status()
    suggestions = list(MODULE_SUGGESTED_QUESTIONS.get(module, MODULE_SUGGESTED_QUESTIONS["executive"]))

    if current_user["role"] == "vp_finance" and module == "simulator":
        suggestions = [
            "What permissions does VP Finance / Manager have in Evidence & Decisions?",
            "What are the current management decisions awaiting approval?",
        ]

    return {
        "active_module": module,
        "suggested_questions": suggestions,
        "user_role": current_user["role"],
        "user_role_label": current_user["role_label"],
        "dataset": {
            "name": active_ds["name"] if active_ds else None,
            "is_synthetic": active_ds["is_synthetic"] if active_ds else True,
        },
        "provider": provider,
    }


@router.post("/chat")
async def chat_stream(
    payload: AssistantChatRequest,
    current_user: dict = Depends(get_current_user),
):
    allowed, retry_after = _rate_limiter.check(current_user["user_id"])
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Please wait {retry_after} seconds before sending another message.",
            headers={"Retry-After": str(retry_after)},
        )

    meta, system_instruction, prompt_input, live_context, rag_docs = build_assistant_turn(
        payload=payload,
        current_user=current_user,
    )

    with sqlite_cursor(config.DB_PATH) as conn:
        ds = get_active_dataset(conn)
        record_audit_event(
            conn,
            event_type="assistant_query",
            summary=f"AI Assistant query in '{payload.active_module}' ({meta['provider_mode']})",
            details={
                "active_module": payload.active_module,
                "provider_mode": meta["provider_mode"],
                "sources_used": meta["sources_used"],
                "user_id": current_user["user_id"],
            },
            dataset_id=ds["dataset_id"] if ds else None,
            actor=format_actor(current_user),
        )

    async def event_generator():
        yield f"event: meta\ndata: {json.dumps(meta)}\n\n"
        try:
            async for chunk in stream_assistant_response(
                system_instruction=system_instruction,
                prompt_input=prompt_input,
                question=payload.message,
                active_module=payload.active_module,
                live_context=live_context,
                rag_docs=rag_docs,
                current_user=current_user,
            ):
                yield f"event: delta\ndata: {json.dumps({'text': chunk})}\n\n"
            yield f"event: done\ndata: {json.dumps({'completed': True})}\n\n"
        except Exception as exc:
            yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

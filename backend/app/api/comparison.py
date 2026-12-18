from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.api.deps import PaginationParams, get_admin_user
from app.db import db
from app.services.news_comparison_service import (
    CandidateAlreadyReviewedError,
    CandidateEventConflictError,
    CandidateNotFoundError,
    get_match_candidates,
    review_match_candidate,
    scan_and_save_candidates,
)


router = APIRouter()


CandidateStatus = Literal[
    "pending",
    "accepted",
    "related",
    "rejected",
]


class CandidateReviewRequest(BaseModel):
    review_status: Literal[
        "accepted",
        "related",
        "rejected",
    ]


@router.post("/candidates/scan/{article_id}")
async def scan_article_candidates(
    article_id: str,
    window_hours: int = Query(72, ge=1, le=168),
    min_score: float = Query(0.40, ge=0, le=1),
    min_text_score: float = Query(0.08, ge=0, le=1),
    candidate_limit: int = Query(100, ge=1, le=500),
    admin=Depends(get_admin_user),
):
    """Запускает поиск и сохранение кандидатов для одной статьи."""

    try:
        return await scan_and_save_candidates(
            db=db,
            article_id=article_id,
            window_hours=window_hours,
            min_score=min_score,
            min_text_score=min_text_score,
            limit=candidate_limit,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@router.get("/candidates")
async def list_candidates(
    review_status: CandidateStatus | None = Query(None),
    admin=Depends(get_admin_user),
    pagination: PaginationParams = Depends(),
):
    """Возвращает список кандидатов на объединение."""

    candidates, total = await get_match_candidates(
        db=db,
        review_status=review_status,
        skip=pagination.skip,
        take=pagination.limit,
    )

    return {
        "data": candidates,
        "page": pagination.page,
        "limit": pagination.limit,
        "total": total,
    }


@router.post("/candidates/{candidate_id}/review")
async def review_candidate(
    candidate_id: str,
    data: CandidateReviewRequest,
    admin=Depends(get_admin_user),
):
    """Подтверждает или отклоняет совпадение."""

    try:
        return await review_match_candidate(
            db=db,
            candidate_id=candidate_id,
            review_status=data.review_status,
            reviewer_id=admin.id,
        )

    except CandidateNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except CandidateAlreadyReviewedError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except CandidateEventConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

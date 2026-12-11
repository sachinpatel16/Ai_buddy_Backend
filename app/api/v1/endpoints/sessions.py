# app/api/v1/endpoints/sessions.py

from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.session_service import session_service
from app.schemas.session import SessionOut, SessionDetail

router = APIRouter()


@router.get("/", response_model=List[SessionOut], summary="List conversation sessions")
def list_sessions(
    limit: int = Query(50, ge=1, le=100, description="Max sessions to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db),
):
    """
    Returns a list of all conversation sessions with their thread IDs, titles, and message counts,
    ordered by most recent activity.
    """
    return session_service.list_sessions(db=db, limit=limit, offset=offset)


@router.get("/{thread_id}", response_model=SessionDetail, summary="Get session message history")
def get_session_history(
    thread_id: str,
    db: Session = Depends(get_db),
):
    """
    Retrieves full message history (all user turns and AI responses) for a given thread_id.
    """
    session = session_service.get_session_detail(db=db, thread_id=thread_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session with thread_id '{thread_id}' not found.")
    return session


@router.delete("/{thread_id}", summary="Delete conversation session")
def delete_session(
    thread_id: str,
    db: Session = Depends(get_db),
):
    """
    Permanently deletes a conversation session and all its associated messages.
    """
    deleted = session_service.delete_session(db=db, thread_id=thread_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Session with thread_id '{thread_id}' not found.")
    return {"status": "ok", "message": f"Session '{thread_id}' deleted successfully."}

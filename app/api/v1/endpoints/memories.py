# app/api/v1/endpoints/memories.py

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.memory import MemoryCreate, MemoryUpdate, MemoryOut
from app.services.memory_service import memory_service

router = APIRouter()


@router.get("/", response_model=List[MemoryOut], summary="List stored memories from the Memory Vault")
def list_memories(
    category: Optional[str] = Query(None, description="Optional category filter ('Personal Facts', 'Important Dates', 'Emotional Preferences')"),
    db: Session = Depends(get_db),
):
    """
    Returns memories stored in the user's Memory Vault, ordered by most recently created.
    """
    return memory_service.list_memories(db=db, category=category)


@router.post("/", response_model=MemoryOut, status_code=status.HTTP_201_CREATED, summary="Create a new memory")
def create_memory(
    payload: MemoryCreate,
    db: Session = Depends(get_db),
):
    """
    Manually creates a new memory in the vault.
    """
    return memory_service.create_memory(
        db=db,
        category=payload.category,
        title=payload.title,
        tags=payload.tags,
        source=payload.source or "manual",
    )


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a memory")
def delete_memory(
    memory_id: int,
    db: Session = Depends(get_db),
):
    """
    Permanently deletes a memory from the vault.
    """
    success = memory_service.delete_memory(db=db, memory_id=memory_id)
    if not success:
        raise HTTPException(status_code=404, detail="Memory not found")
    return None


@router.put("/{memory_id}", response_model=MemoryOut, summary="Update a memory")
def update_memory(
    memory_id: int,
    payload: MemoryUpdate,
    db: Session = Depends(get_db),
):
    """
    Updates an existing memory's category, title, or tags.
    """
    updated = memory_service.update_memory(
        db=db,
        memory_id=memory_id,
        category=payload.category,
        title=payload.title,
        tags=payload.tags,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Memory not found")
    return updated

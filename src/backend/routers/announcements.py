"""
Announcements endpoints for the High School Management System API
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, Optional, List
from datetime import date, datetime
import uuid

from ..database import announcements_collection, teachers_collection

router = APIRouter(
    prefix="/announcements",
    tags=["announcements"]
)


def serialize_announcement(announcement: dict) -> dict:
    """Convert MongoDB document to JSON-serializable format"""
    result = dict(announcement)
    result["id"] = str(result.pop("_id"))
    return result


@router.get("", response_model=List[Dict[str, Any]])
@router.get("/", response_model=List[Dict[str, Any]])
def get_active_announcements() -> List[Dict[str, Any]]:
    """
    Get all currently active announcements.

    An announcement is active when:
    - Its expiry_date is today or in the future
    - Its start_date is null, or is today or in the past
    """
    today = date.today().isoformat()

    query = {
        "expiry_date": {"$gte": today},
        "$or": [
            {"start_date": None},
            {"start_date": {"$lte": today}}
        ]
    }

    announcements = []
    for ann in announcements_collection.find(query).sort("created_at", -1):
        announcements.append(serialize_announcement(ann))

    return announcements


@router.get("/all", response_model=List[Dict[str, Any]])
def get_all_announcements(teacher_username: str = Query(...)) -> List[Dict[str, Any]]:
    """
    Get all announcements, including expired and future ones.
    Requires teacher authentication.
    """
    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(status_code=401, detail="Authentication required")

    announcements = []
    for ann in announcements_collection.find().sort("created_at", -1):
        announcements.append(serialize_announcement(ann))

    return announcements


@router.post("", response_model=Dict[str, Any])
def create_announcement(
    message: str,
    expiry_date: str,
    teacher_username: str = Query(...),
    start_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Create a new announcement. Requires teacher authentication.

    - message: The announcement text
    - expiry_date: Required. Date when the announcement expires (YYYY-MM-DD)
    - start_date: Optional. Date when the announcement becomes active (YYYY-MM-DD)
    """
    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        date.fromisoformat(expiry_date)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid expiry_date format. Use YYYY-MM-DD (e.g., 2026-05-31)",
        )

    if start_date:
        try:
            date.fromisoformat(start_date)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid start_date format. Use YYYY-MM-DD (e.g., 2026-05-31)",
            )

    announcement_id = str(uuid.uuid4())
    announcement = {
        "_id": announcement_id,
        "message": message,
        "start_date": start_date or None,
        "expiry_date": expiry_date,
        "created_by": teacher_username,
        "created_at": datetime.utcnow().isoformat()
    }

    announcements_collection.insert_one(announcement)
    return serialize_announcement(announcement)


@router.put("/{announcement_id}", response_model=Dict[str, Any])
def update_announcement(
    announcement_id: str,
    message: str,
    expiry_date: str,
    teacher_username: str = Query(...),
    start_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Update an existing announcement. Requires teacher authentication.

    - message: The announcement text
    - expiry_date: Required. Date when the announcement expires (YYYY-MM-DD)
    - start_date: Optional. Date when the announcement becomes active (YYYY-MM-DD)
    """
    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        date.fromisoformat(expiry_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid expiry_date format. Use YYYY-MM-DD")

    if start_date:
        try:
            date.fromisoformat(start_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start_date format. Use YYYY-MM-DD")

    existing = announcements_collection.find_one({"_id": announcement_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Announcement not found")

    update_data = {
        "message": message,
        "start_date": start_date or None,
        "expiry_date": expiry_date,
    }

    announcements_collection.update_one(
        {"_id": announcement_id},
        {"$set": update_data}
    )

    updated = announcements_collection.find_one({"_id": announcement_id})
    return serialize_announcement(updated)


@router.delete("/{announcement_id}", response_model=Dict[str, Any])
def delete_announcement(
    announcement_id: str,
    teacher_username: str = Query(...)
) -> Dict[str, Any]:
    """Delete an announcement. Requires teacher authentication."""
    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(status_code=401, detail="Authentication required")

    result = announcements_collection.delete_one({"_id": announcement_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    return {"message": "Announcement deleted successfully"}

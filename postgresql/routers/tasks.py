import asyncio
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, status

from ..models import UserDB
from .auth import get_current_user

router = APIRouter(prefix="/tasks", tags=["Background tasks"])
logger = logging.getLogger("uvicorn.error")


async def finish_demo_task(user_id: int) -> None:
    """Simulate a small follow-up job and write its completion to the server log."""
    await asyncio.sleep(3)
    logger.info("Demo background task completed for user_id=%s", user_id)


@router.post("/demo", status_code=status.HTTP_202_ACCEPTED)
def queue_demo_task(
    background_tasks: BackgroundTasks,
    current_user: UserDB = Depends(get_current_user),
):
    background_tasks.add_task(finish_demo_task, current_user.user_id)
    return {"message": "Demo task accepted. Check the server log in a few seconds."}

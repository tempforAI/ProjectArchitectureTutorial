from fastapi import APIRouter

from shop.shared import db, events
from shop.shared.reset import ResetRequested

router = APIRouter()


@router.post("/admin/reset")
def reset():
    events.clear()
    with db.transaction():
        events.publish(ResetRequested())      # 每个模块收到后各自重置自己的表
    return {"message": "数据已重置"}


@router.get("/admin/events/incomplete")
def incomplete():
    return events.incomplete()


@router.post("/admin/events/resubmit")
def resubmit():
    return {"resubmitted": events.resubmit()}

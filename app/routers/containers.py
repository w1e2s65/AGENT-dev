"""容器接口（F2 开瓶余量管理）：整瓶/整支/整盒领用 + 开瓶后按 mL/g/mg 扣减 + 气瓶独立管理"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, ROLE_OPERATOR, require_roles
from ..clock import today
from ..database import get_db
from ..models import Batch, Container, Material
from ..schemas import ContainerCreate, ContainerOpenCreate, ContainerOut
from ..services import inventory
from ..services.audit import record_audit

router = APIRouter(prefix="/api/containers", tags=["容器"])

operator_only = require_roles(ROLE_OPERATOR)
admin_only = require_roles(ROLE_ADMIN)


def _out(c: Container) -> ContainerOut:
    b = c.batch
    m = b.material if b else None
    eff = inventory.effective_expiry(b, c) if b else c.opened_expiry_date
    return ContainerOut(
        id=c.id, batch_id=c.batch_id, container_code=c.container_code,
        initial_quantity=c.initial_quantity, remaining_quantity=c.remaining_quantity,
        quantity_unit=c.quantity_unit, opened_at=c.opened_at, opened_by=c.opened_by,
        opened_expiry_date=c.opened_expiry_date, effective_expiry_date=eff,
        location=c.location, status=c.status,
        status_name=inventory.CONTAINER_STATUS_NAME.get(c.status, str(c.status)),
        quantity_status=c.quantity_status, low_quantity=c.low_quantity,
        remark=c.remark, batch_no=b.batch_no if b else None,
        material_code=m.code if m else None, material_name=m.name if m else None,
        batch_expiry_date=b.expiry_date if b else None, created_at=c.created_at,
    )


@router.get("", summary="容器列表", response_model=list[ContainerOut])
def list_containers(
    batch_id: int = Query(0, description="按批次过滤，0=全部"),
    status: int = Query(0, description="0=全部 1未开封 2使用中 3已耗尽 4已报废 5待盘点"),
    keyword: str = Query("", description="按容器编号/物资名搜索"),
    db: Session = Depends(get_db),
):
    q = db.query(Container).join(Batch, Container.batch_id == Batch.id).join(Material, Batch.material_id == Material.id)
    if batch_id:
        q = q.filter(Container.batch_id == batch_id)
    if status:
        q = q.filter(Container.status == status)
    if keyword:
        q = q.filter(Container.container_code.like(f"%{keyword}%")
                     | Material.name.like(f"%{keyword}%"))
    return [_out(c) for c in q.order_by(Container.id).all()]


@router.get("/{container_id}", summary="容器详情", response_model=ContainerOut)
def get_container(container_id: int, db: Session = Depends(get_db)):
    c = db.get(Container, container_id)
    if c is None:
        raise HTTPException(404, "容器不存在")
    return _out(c)


@router.post("", summary="登记容器（初始数量/单位/位置；bottle 模式批次有库存时需先迁移）",
             response_model=ContainerOut, status_code=201)
def create_container(body: ContainerCreate, db: Session = Depends(get_db),
                     user=Depends(operator_only)):
    c = inventory.add_container(db, body, user)
    db.refresh(c)
    return _out(c)


@router.post("/{container_id}/open", summary="开瓶（记录开瓶时间/经手人/开瓶有效期）",
             response_model=ContainerOut)
def open_container(container_id: int, body: ContainerOpenCreate = None,
                   db: Session = Depends(get_db), user=Depends(operator_only)):
    body = body or ContainerOpenCreate()
    c = inventory.open_container(db, container_id, body, user)
    db.refresh(c)
    return _out(c)


@router.post("/{container_id}/finish", summary="一次性使用物质容器使用结束（剩余量报废/待处置，与实验消耗分开记录）")
def finish_container(container_id: int, reason: str = Query("", description="结束/报废原因"),
                     request_id: str = Query(None, description="幂等ID"),
                     db: Session = Depends(get_db), user=Depends(operator_only)):
    r = inventory.finish_container(db, container_id, user, reason, request_id)
    db.commit()
    return r

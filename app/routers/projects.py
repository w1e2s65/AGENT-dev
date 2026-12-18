"""检定项目接口（F1）：项目 CRUD + 项目-物质/项目-设备关联 + 项目任务一查（F2）"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, require_roles
from ..clock import today
from ..database import get_db
from ..models import (Device, Material, Project, ProjectDevice,
                      ProjectMaterial)
from ..schemas import (ProjectCreate, ProjectDeviceLink, ProjectMaterialLink,
                       ProjectOut, ProjectTaskBrief, ProjectUpdate)
from ..services.audit import record_audit
from ..services.taskbrief import project_task_brief

router = APIRouter(prefix="/api/projects", tags=["检定项目"])

admin_only = require_roles(ROLE_ADMIN)


@router.get("", summary="检定项目列表", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    return db.execute(select(Project).order_by(Project.id)).scalars().all()


@router.get("/{project_id}", summary="项目详情", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)):
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "检定项目不存在")
    return p


@router.post("", summary="新增检定项目", response_model=ProjectOut, status_code=201)
def create_project(body: ProjectCreate, db: Session = Depends(get_db),
                   user=Depends(admin_only)):
    if body.code:
        exist = db.execute(select(Project).where(Project.code == body.code)).scalar_one_or_none()
        if exist:
            raise HTTPException(409, f"项目编号 {body.code} 已存在")
    p = Project(**body.model_dump())
    p.updated_by = user.actor_name
    db.add(p)
    db.flush()
    record_audit(db, user, "project_create", "project", p.id,
                 None, {"code": p.code, "name": p.name})
    db.commit()
    return p


@router.put("/{project_id}", summary="编辑项目", response_model=ProjectOut)
def update_project(project_id: int, body: ProjectUpdate, db: Session = Depends(get_db),
                   user=Depends(admin_only)):
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "检定项目不存在")
    changes = body.model_dump(exclude_unset=True)
    before = {k: str(getattr(p, k)) for k in changes}
    for k, v in changes.items():
        setattr(p, k, v)
    p.updated_by = user.actor_name
    record_audit(db, user, "project_update", "project", project_id,
                 before, {k: str(changes[k]) for k in changes})
    db.commit()
    return p


@router.post("/{project_id}/disable", summary="停用项目", response_model=ProjectOut)
def disable_project(project_id: int, db: Session = Depends(get_db),
                    user=Depends(admin_only)):
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "检定项目不存在")
    p.status = 2
    p.updated_by = user.actor_name
    record_audit(db, user, "project_disable", "project", project_id, {"status": 1}, {"status": 2})
    db.commit()
    return p


@router.post("/{project_id}/enable", summary="启用项目", response_model=ProjectOut)
def enable_project(project_id: int, db: Session = Depends(get_db),
                   user=Depends(admin_only)):
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "检定项目不存在")
    p.status = 1
    p.updated_by = user.actor_name
    record_audit(db, user, "project_enable", "project", project_id, {"status": 2}, {"status": 1})
    db.commit()
    return p


@router.delete("/{project_id}", summary="删除项目（仅限无关联的）")
def delete_project(project_id: int, db: Session = Depends(get_db),
                   user=Depends(admin_only)):
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "检定项目不存在")
    if db.execute(select(ProjectMaterial).where(ProjectMaterial.project_id == project_id)).first() \
            or db.execute(select(ProjectDevice).where(ProjectDevice.project_id == project_id)).first():
        raise HTTPException(409, "该项目已有物质/设备关联，请先解除关联或改用停用")
    record_audit(db, user, "project_delete", "project", project_id, {"name": p.name}, None)
    db.delete(p)
    db.commit()
    return {"ok": True, "deleted_id": project_id}


# ---------------------------------------------------------------- 项目-物质
@router.get("/{project_id}/materials", summary="项目所需标准物质")
def project_materials(project_id: int, db: Session = Depends(get_db)):
    if db.get(Project, project_id) is None:
        raise HTTPException(404, "检定项目不存在")
    rows = db.execute(
        select(ProjectMaterial, Material)
        .join(Material, ProjectMaterial.material_id == Material.id)
        .where(ProjectMaterial.project_id == project_id).order_by(ProjectMaterial.id)
    ).all()
    return [
        {"link_id": pm.id, "material_id": m.id, "material_code": m.code,
         "material_name": m.name, "requirement_type": pm.requirement_type,
         "expected_usage": str(pm.expected_usage) if pm.expected_usage is not None else None,
         "usage_unit": pm.usage_unit, "concentration_requirement": pm.concentration_requirement,
         "usage_note": pm.usage_note, "basis": pm.basis,
         "verification_status": pm.verification_status}
        for pm, m in rows
    ]


@router.post("/{project_id}/materials", summary="关联标准物质（必需/可选、预计用量、浓度要求、依据）")
def link_material(project_id: int, body: ProjectMaterialLink, db: Session = Depends(get_db),
                  user=Depends(admin_only)):
    if db.get(Project, project_id) is None:
        raise HTTPException(404, "检定项目不存在")
    if db.get(Material, body.material_id) is None:
        raise HTTPException(404, "标准物质不存在")
    exist = db.execute(select(ProjectMaterial).where(
        ProjectMaterial.project_id == project_id,
        ProjectMaterial.material_id == body.material_id)).scalar_one_or_none()
    if exist:
        raise HTTPException(409, "该物质已关联此项目")
    pm = ProjectMaterial(project_id=project_id, **body.model_dump())
    db.add(pm)
    db.flush()
    record_audit(db, user, "project_material_link", "project", project_id,
                 None, {"material_id": body.material_id, "requirement_type": body.requirement_type,
                        "basis": body.basis})
    db.commit()
    return {"ok": True, "link_id": pm.id}


@router.put("/{project_id}/materials/{material_id}", summary="维护项目-物质配置（预计用量/浓度要求/依据/适用条件）")
def update_project_material(project_id: int, material_id: int, body: ProjectMaterialLink,
                            db: Session = Depends(get_db), user=Depends(admin_only)):
    if db.get(Project, project_id) is None:
        raise HTTPException(404, "检定项目不存在")
    pm = db.execute(select(ProjectMaterial).where(
        ProjectMaterial.project_id == project_id,
        ProjectMaterial.material_id == material_id)).scalar_one_or_none()
    if pm is None:
        raise HTTPException(404, "关联不存在，请先调用 POST /{project_id}/materials 建立关联")
    before = {"expected_usage": str(pm.expected_usage) if pm.expected_usage is not None else None,
              "usage_unit": pm.usage_unit, "concentration_requirement": pm.concentration_requirement,
              "basis": pm.basis, "requirement_type": pm.requirement_type,
              "verification_status": pm.verification_status}
    for f in ("requirement_type", "expected_usage", "usage_unit", "concentration_requirement",
              "usage_note", "basis", "verification_status"):
        v = getattr(body, f)
        if v is not None:
            setattr(pm, f, v)
    record_audit(db, user, "project_material_update", "project", project_id, before,
                 {"expected_usage": str(body.expected_usage) if body.expected_usage is not None else None,
                  "usage_unit": body.usage_unit, "concentration_requirement": body.concentration_requirement,
                  "basis": body.basis})
    db.commit()
    return {"ok": True, "link_id": pm.id}


@router.delete("/{project_id}/materials/{material_id}", summary="解除项目-物质关联")
def unlink_material(project_id: int, material_id: int, db: Session = Depends(get_db),
                    user=Depends(admin_only)):
    pm = db.execute(select(ProjectMaterial).where(
        ProjectMaterial.project_id == project_id,
        ProjectMaterial.material_id == material_id)).scalar_one_or_none()
    if pm is None:
        raise HTTPException(404, "关联不存在")
    record_audit(db, user, "project_material_unlink", "project", project_id,
                 {"material_id": material_id}, None)
    db.delete(pm)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- 项目-设备
@router.get("/{project_id}/devices", summary="项目所需设备")
def project_devices(project_id: int, db: Session = Depends(get_db)):
    if db.get(Project, project_id) is None:
        raise HTTPException(404, "检定项目不存在")
    rows = db.execute(
        select(ProjectDevice, Device)
        .join(Device, ProjectDevice.device_id == Device.id)
        .where(ProjectDevice.project_id == project_id).order_by(ProjectDevice.id)
    ).all()
    return [
        {"link_id": pd_.id, "device_id": d.id, "name": d.name,
         "device_type": d.device_type, "relation_role": pd_.relation_role,
         "requirement_type": pd_.requirement_type, "usage_note": pd_.usage_note,
         "basis": pd_.basis, "verification_status": pd_.verification_status,
         "asset_no": d.asset_no, "model": d.model, "manufacturer": d.manufacturer,
         "serial_no": d.serial_no}
        for pd_, d in rows
    ]


@router.post("/{project_id}/devices", summary="关联设备（主标准/配套，必需或可选）")
def link_device(project_id: int, body: ProjectDeviceLink, db: Session = Depends(get_db),
                user=Depends(admin_only)):
    if db.get(Project, project_id) is None:
        raise HTTPException(404, "检定项目不存在")
    if db.get(Device, body.device_id) is None:
        raise HTTPException(404, "设备不存在")
    exist = db.execute(select(ProjectDevice).where(
        ProjectDevice.project_id == project_id,
        ProjectDevice.device_id == body.device_id)).scalar_one_or_none()
    if exist:
        raise HTTPException(409, "该设备已关联此项目")
    pd_ = ProjectDevice(project_id=project_id, **body.model_dump())
    db.add(pd_)
    db.flush()
    record_audit(db, user, "project_device_link", "project", project_id,
                 None, {"device_id": body.device_id, "relation_role": body.relation_role,
                        "basis": body.basis})
    db.commit()
    return {"ok": True, "link_id": pd_.id}


@router.delete("/{project_id}/devices/{device_id}", summary="解除项目-设备关联")
def unlink_device(project_id: int, device_id: int, db: Session = Depends(get_db),
                  user=Depends(admin_only)):
    pd_ = db.execute(select(ProjectDevice).where(
        ProjectDevice.project_id == project_id,
        ProjectDevice.device_id == device_id)).scalar_one_or_none()
    if pd_ is None:
        raise HTTPException(404, "关联不存在")
    record_audit(db, user, "project_device_unlink", "project", project_id,
                 {"device_id": device_id}, None)
    db.delete(pd_)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- 任务一查
@router.get("/{project_id}/task-brief", summary="项目任务一查：物质+批次+推荐+设备+能否开展",
            response_model=ProjectTaskBrief)
def project_task_brief_endpoint(
    project_id: int,
    planned_date: Optional[date] = Query(None, description="计划使用日期，默认今天"),
    task_quantity: int = Query(1, ge=1, le=1000, description="任务数量"),
    db: Session = Depends(get_db),
):
    return project_task_brief(db, project_id, planned_date or today(), task_quantity)

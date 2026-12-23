"""Pydantic schemas for Warehouse Labor, Shift Scheduling & Productivity Metrics."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class WarehouseWorkerCreate(BaseModel):
    warehouse_id: str
    worker_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=160)
    role_specialty: Literal["picker", "packer", "receiver", "dispatcher", "lead"] = "picker"
    hourly_capacity_units: int = Field(default=60, ge=1, le=5000)
    user_id: Optional[str] = None


class WarehouseWorkerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    warehouse_id: str
    user_id: Optional[str]
    worker_code: str
    full_name: str
    role_specialty: str
    hourly_capacity_units: int
    is_active: bool
    created_at: datetime


class WarehouseShiftCreate(BaseModel):
    warehouse_id: str
    shift_name: str = Field(min_length=2, max_length=100)
    shift_date: date
    start_hour: int = Field(default=8, ge=0, le=23)
    end_hour: int = Field(default=16, ge=0, le=23)
    planned_headcount: int = Field(default=5, ge=1, le=500)
    sla_target_minutes: int = Field(default=45, ge=1, le=1440)


class WarehouseShiftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    warehouse_id: str
    shift_name: str
    shift_date: date
    start_hour: int
    end_hour: int
    planned_headcount: int
    sla_target_minutes: int
    status: str
    created_at: datetime


class WorkerAssignmentCreate(BaseModel):
    shift_id: str
    worker_id: str
    warehouse_task_id: Optional[str] = None
    task_type: Literal["picking", "packing", "receiving", "putaway", "dispatch", "cycle_count"] = "picking"
    notes: Optional[str] = None


class WorkerAssignmentCompleteRequest(BaseModel):
    units_processed: int = Field(ge=1, le=100000)
    accurate_units: Optional[int] = Field(default=None, ge=0)
    error_units: int = Field(default=0, ge=0)
    completion_minutes: int = Field(ge=1, le=1440)
    notes: Optional[str] = None


class WorkerAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    warehouse_id: str
    shift_id: str
    worker_id: str
    warehouse_task_id: Optional[str]
    task_type: str
    status: str
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime


class WorkerProductivityRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    warehouse_id: str
    worker_id: str
    shift_id: Optional[str]
    warehouse_task_id: Optional[str]
    task_type: str
    units_processed: int
    accurate_units: int
    error_units: int
    completion_minutes: int
    sla_target_minutes: int
    met_sla: bool
    recorded_at: datetime


class WorkerProductivityIndicator(BaseModel):
    worker_id: str
    worker_code: str
    full_name: str
    role_specialty: str
    tasks_completed: int
    total_units_processed: int
    avg_completion_minutes: float
    accuracy_pct: float
    sla_compliance_pct: float
    units_per_hour_indicator: float


class WarehouseLaborAnalyticsResponse(BaseModel):
    total_active_workers: int
    total_shifts: int
    tasks_completed: int
    avg_completion_minutes: float
    pick_accuracy_pct: float
    pack_accuracy_pct: float
    shift_utilization_pct: float
    sla_compliance_pct: float
    methodology_note: str
    workers: list[WorkerProductivityIndicator]

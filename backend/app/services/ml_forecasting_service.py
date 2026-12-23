"""Scikit-learn & statistical time-series Demand Forecasting service layer."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import date, datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.intelligence import DemandForecastResult
from app.models.procurement import PurchaseOrder, PurchaseOrderItem
from app.models.warehouse_inventory import StockMovement, Warehouse
from app.schemas.intelligence import (
    DemandForecastRequest,
    DemandForecastResponse,
    ForecastPeriodPoint,
)
from app.services.auth_service import record_audit_event
from app.services.ml_runtime import fit_demand_regressor

_FREQ_MAP = {"daily": "D", "weekly": "W-MON", "monthly": "MS"}
_STEP_DAYS = {"daily": 1, "weekly": 7, "monthly": 30}
_MIN_HISTORY_POINTS = 16


def _extract_features(series: np.ndarray, dates: list[date], granularity: str) -> tuple[np.ndarray, np.ndarray]:
    """Build supervised lag, rolling mean, trend index, and cyclical seasonality features."""
    rows: list[list[float]] = []
    targets: list[float] = []
    for idx in range(3, len(series)):
        lag1 = float(series[idx - 1])
        lag2 = float(series[idx - 2])
        lag3 = float(series[idx - 3])
        roll_mean = float(np.mean(series[max(0, idx - 4) : idx]))
        d = dates[idx]
        if granularity == "daily":
            phase = (2.0 * math.pi * d.timetuple().tm_yday) / 365.25
            sub_phase = (2.0 * math.pi * d.weekday()) / 7.0
        elif granularity == "weekly":
            week_num = d.isocalendar()[1]
            phase = (2.0 * math.pi * week_num) / 52.0
            sub_phase = phase * 2.0
        else:
            phase = (2.0 * math.pi * d.month) / 12.0
            sub_phase = phase * 2.0
        rows.append(
            [
                lag1,
                lag2,
                lag3,
                roll_mean,
                float(idx),
                math.sin(phase),
                math.cos(phase),
                math.sin(sub_phase),
            ]
        )
        targets.append(float(series[idx]))
    return np.asarray(rows, dtype=float), np.asarray(targets, dtype=float)


def _generate_synthetic_series(
    seed_key: str,
    observed_series: pd.Series,
    granularity: str,
    end_dt: date,
) -> tuple[list[date], np.ndarray]:
    """Generate deterministic seasonal synthetic baseline blended with any observed tenant signal."""
    digest = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:8], 16)
    rng = np.random.default_rng(digest)

    total_periods = 36 if granularity != "daily" else 60
    step = _STEP_DAYS[granularity]
    start_dt = end_dt - timedelta(days=step * (total_periods - 1))
    dates = [start_dt + timedelta(days=step * i) for i in range(total_periods)]

    base_level = float(observed_series.mean()) if len(observed_series) > 0 and observed_series.mean() > 0 else float(rng.integers(45, 160))
    trend_slope = float(rng.uniform(-0.2, 0.8))
    season_amp = max(4.0, base_level * 0.18)

    values: list[float] = []
    for i, d in enumerate(dates):
        if granularity == "daily":
            seasonal = season_amp * math.sin(2 * math.pi * d.weekday() / 7.0)
        elif granularity == "weekly":
            seasonal = season_amp * math.sin(2 * math.pi * d.isocalendar()[1] / 52.0)
        else:
            seasonal = season_amp * math.sin(2 * math.pi * d.month / 12.0)
        noise = float(rng.normal(0.0, max(2.0, base_level * 0.06)))
        val = max(1.0, base_level + trend_slope * i + seasonal + noise)
        values.append(round(val, 2))

    # Overlay actual observed values onto the matching tail buckets when present
    if len(observed_series) > 0:
        obs_vals = observed_series.to_list()
        tail_n = min(len(obs_vals), len(values))
        for k in range(tail_n):
            if obs_vals[-1 - k] > 0:
                values[-1 - k] = round(float(obs_vals[-1 - k]), 2)

    return dates, np.asarray(values, dtype=float)


def generate_demand_forecast(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: DemandForecastRequest,
) -> DemandForecastResponse:
    """Train time-series demand model, evaluate holdout error, and persist forecast horizon."""
    # Gather historical demand signals from outbound stock movements & PO item quantities
    wh_ids: set[str] | None = None
    if payload.region:
        wh_rows = db.scalars(
            select(Warehouse.id).where(
                Warehouse.organization_id == organization_id,
                Warehouse.region == payload.region,
            )
        ).all()
        wh_ids = set(wh_rows)

    mov_stmt = select(StockMovement).where(StockMovement.organization_id == organization_id)
    if payload.product_id:
        mov_stmt = mov_stmt.where(StockMovement.product_id == payload.product_id)
    if payload.warehouse_id:
        mov_stmt = mov_stmt.where(StockMovement.warehouse_id == payload.warehouse_id)
    movements = db.scalars(mov_stmt).all()

    records: list[tuple[pd.Timestamp, float]] = []
    for m in movements:
        if wh_ids is not None and m.warehouse_id not in wh_ids:
            continue
        if float(m.quantity_delta or 0) < 0:
            records.append((pd.Timestamp(m.created_at).tz_localize(None).normalize(), abs(float(m.quantity_delta))))

    # Supplement with PO line quantities if outbound movements are scarce
    po_stmt = (
        select(PurchaseOrder.order_date, PurchaseOrderItem.quantity_ordered)
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .where(PurchaseOrder.organization_id == organization_id)
    )
    if payload.product_id:
        po_stmt = po_stmt.where(PurchaseOrderItem.product_id == payload.product_id)
    for ord_dt, qty in db.execute(po_stmt).all():
        if ord_dt is not None and float(qty or 0) > 0:
            records.append((pd.Timestamp(ord_dt).normalize(), float(qty)))

    today = datetime.now(timezone.utc).date()
    if records:
        df = pd.DataFrame(records, columns=["dt", "qty"])
        freq = _FREQ_MAP[payload.granularity]
        grouped = df.set_index("dt")["qty"].resample(freq).sum().fillna(0.0)
    else:
        grouped = pd.Series(dtype=float)

    non_zero_buckets = int((grouped > 0).sum()) if len(grouped) > 0 else 0
    uses_synthetic = non_zero_buckets < _MIN_HISTORY_POINTS

    if uses_synthetic:
        seed_key = f"{organization_id}:{payload.product_id or 'all'}:{payload.warehouse_id or 'all'}:{payload.region or 'all'}:{payload.granularity}"
        hist_dates, hist_vals = _generate_synthetic_series(seed_key, grouped, payload.granularity, today)
        disclosure = (
            f"Augmented sparse tenant history ({non_zero_buckets} observed buckets) with deterministic "
            "synthetic seasonal baseline for statistically valid holdout training."
        )
    else:
        hist_dates = [ts.date() for ts in grouped.index]
        hist_vals = grouped.to_numpy(dtype=float)
        disclosure = f"Trained directly on {len(hist_vals)} observed historical demand buckets."

    X, y = _extract_features(hist_vals, hist_dates, payload.granularity)
    holdout_n = max(4, min(len(y) // 5, 10))
    split_idx = max(4, len(y) - holdout_n)

    X_train, y_train = X[:split_idx], y[:split_idx]
    X_val, y_val = X[split_idx:], y[split_idx:]

    feature_names = [
        "lag_1",
        "lag_2",
        "lag_3",
        "rolling_mean_4",
        "trend_index",
        "seasonality_sin",
        "seasonality_cos",
        "subcycle_sin",
    ]
    val_model, _, _ = fit_demand_regressor(X_train, y_train, payload.algorithm, feature_names)
    val_preds = np.maximum(0.0, val_model.predict(X_val))

    mae = round(float(np.mean(np.abs(y_val - val_preds))), 3)
    rmse = round(float(np.sqrt(np.mean((y_val - val_preds) ** 2))), 3)
    nonzero_mask = y_val > 0
    mape_pct = (
        round(float(np.mean(np.abs((y_val[nonzero_mask] - val_preds[nonzero_mask]) / y_val[nonzero_mask])) * 100.0), 2)
        if np.any(nonzero_mask)
        else 0.0
    )

    # Refit on full available dataset before forecasting forward horizon
    model, feature_imp, runtime_backend = fit_demand_regressor(X, y, payload.algorithm, feature_names)

    # Compute trend & seasonality strength
    x_idx = np.arange(len(hist_vals), dtype=float)
    slope = float(np.polyfit(x_idx, hist_vals, 1)[0]) if len(hist_vals) > 2 else 0.0
    mean_val = float(np.mean(hist_vals)) or 1.0
    rel_slope = slope / mean_val
    if rel_slope > 0.004:
        trend_direction = "increasing"
    elif rel_slope < -0.004:
        trend_direction = "decreasing"
    else:
        trend_direction = "stable"

    seasonality_strength = round(min(1.0, float(np.std(hist_vals) / max(mean_val, 1.0))), 3)

    # Build history points (last 8) + recursive forward forecast
    points: list[ForecastPeriodPoint] = []
    tail_hist = min(8, len(hist_vals))
    for i in range(len(hist_vals) - tail_hist, len(hist_vals)):
        d = hist_dates[i]
        points.append(
            ForecastPeriodPoint(
                period_label=d.isoformat(),
                period_start=d,
                predicted_demand=round(float(hist_vals[i]), 2),
                lower_bound=round(float(hist_vals[i]), 2),
                upper_bound=round(float(hist_vals[i]), 2),
                is_historical=True,
                actual_demand=round(float(hist_vals[i]), 2),
            )
        )

    rolling_buffer = list(hist_vals.astype(float))
    step_days = _STEP_DAYS[payload.granularity]
    last_date = hist_dates[-1]
    base_idx = len(hist_vals)

    for h in range(1, payload.horizon_periods + 1):
        target_dt = last_date + timedelta(days=step_days * h)
        if payload.granularity == "daily":
            phase = (2.0 * math.pi * target_dt.timetuple().tm_yday) / 365.25
            sub_phase = (2.0 * math.pi * target_dt.weekday()) / 7.0
        elif payload.granularity == "weekly":
            phase = (2.0 * math.pi * target_dt.isocalendar()[1]) / 52.0
            sub_phase = phase * 2.0
        else:
            phase = (2.0 * math.pi * target_dt.month) / 12.0
            sub_phase = phase * 2.0

        row = np.asarray(
            [
                [
                    rolling_buffer[-1],
                    rolling_buffer[-2],
                    rolling_buffer[-3],
                    float(np.mean(rolling_buffer[-4:])),
                    float(base_idx + h - 1),
                    math.sin(phase),
                    math.cos(phase),
                    math.sin(sub_phase),
                ]
            ],
            dtype=float,
        )
        pred = max(0.0, float(model.predict(row)[0]))
        margin = 1.645 * max(rmse, 1.0) * math.sqrt(1.0 + (h - 1) * 0.08)
        points.append(
            ForecastPeriodPoint(
                period_label=target_dt.isoformat(),
                period_start=target_dt,
                predicted_demand=round(pred, 2),
                lower_bound=round(max(0.0, pred - margin), 2),
                upper_bound=round(pred + margin, 2),
                is_historical=False,
                actual_demand=None,
            )
        )
        rolling_buffer.append(pred)

    meta = {
        "observed_buckets": non_zero_buckets,
        "holdout_size": len(y_val),
        "slope_per_period": round(slope, 4),
        "runtime_backend": runtime_backend,
    }

    row_model = DemandForecastResult(
        organization_id=organization_id,
        product_id=payload.product_id,
        warehouse_id=payload.warehouse_id,
        region=payload.region,
        granularity=payload.granularity,
        horizon_periods=payload.horizon_periods,
        algorithm=payload.algorithm,
        uses_synthetic_baseline=uses_synthetic,
        training_sample_count=len(hist_vals),
        mae=mae,
        rmse=rmse,
        mape_pct=mape_pct,
        trend_direction=trend_direction,
        seasonality_strength=seasonality_strength,
        forecast_points_json=json.dumps([p.model_dump(mode="json") for p in points]),
        feature_notes_json=json.dumps(
            {
                "disclosure": disclosure,
                "feature_importance": feature_imp,
                "metadata": meta,
            }
        ),
        created_by_user_id=actor.id,
    )
    db.add(row_model)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="intelligence.demand_forecast.run",
        entity_type="demand_forecast_result",
        entity_id=row_model.id,
    )
    db.commit()
    db.refresh(row_model)
    return _to_response(row_model)


def _to_response(row: DemandForecastResult) -> DemandForecastResponse:
    pts = [ForecastPeriodPoint(**p) for p in json.loads(row.forecast_points_json)]
    notes = json.loads(row.feature_notes_json)
    return DemandForecastResponse(
        id=row.id,
        organization_id=row.organization_id,
        product_id=row.product_id,
        warehouse_id=row.warehouse_id,
        region=row.region,
        granularity=row.granularity,
        horizon_periods=row.horizon_periods,
        algorithm=row.algorithm,
        uses_synthetic_baseline=row.uses_synthetic_baseline,
        baseline_disclosure=notes.get("disclosure", ""),
        training_sample_count=row.training_sample_count,
        mae=row.mae,
        rmse=row.rmse,
        mape_pct=row.mape_pct,
        trend_direction=row.trend_direction,
        seasonality_strength=row.seasonality_strength,
        forecast_points=pts,
        feature_importance=notes.get("feature_importance", {}),
        metadata=notes.get("metadata", {}),
        created_at=row.created_at,
    )


def list_demand_forecasts(db: Session, *, organization_id: str) -> list[DemandForecastResponse]:
    rows = db.scalars(
        select(DemandForecastResult)
        .where(DemandForecastResult.organization_id == organization_id)
        .order_by(DemandForecastResult.created_at.desc())
        .limit(50)
    ).all()
    return [_to_response(r) for r in rows]

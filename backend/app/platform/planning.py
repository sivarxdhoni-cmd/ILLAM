"""
ILLAM Backend - House Planning & Cost Estimation Engine
backend/app/platform/planning.py

Converts land inputs (cents or sq.ft, dimensions, shape, budget, rooms,
floors, style) into 3 clearly-labeled CONCEPTUAL house planning
alternatives with setback-aware buildable area, estimated cost ranges,
and parametric room layouts ready for the Three.js 3D viewer.

NOTE: Planning guidance ONLY. Never represented as legally approved
architectural or structural drawings.
"""

from __future__ import annotations

import math
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth.deps import CurrentUser, get_current_user

router = APIRouter(prefix="/api/v1/planning", tags=["planning"])

SQFT_PER_CENT = 435.6

COST_TIERS = {
    "Economy": {"rate_per_sqft": 1850, "desc": "Functional finishes, standard RCC frame, vitrified tiles"},
    "Standard": {"rate_per_sqft": 2350, "desc": "Balanced modern finishes, teak main door, branded fixtures"},
    "Premium": {"rate_per_sqft": 3100, "desc": "Designer elevation, premium flooring, modular kitchen & bath fittings"},
}

DISCLAIMER = (
    "Conceptual planning estimate only. Local setback rules (CMDA/DTCP/local body), "
    "soil bearing capacity, structural design, and statutory approvals must be verified "
    "by a licensed engineer/architect before construction."
)


class PlanningInput(BaseModel):
    land_area: Optional[float] = Field(default=None, gt=0)
    land_unit: str = "sqft"  # "sqft" | "cents"
    plot_length_ft: Optional[float] = Field(default=None, gt=0)
    plot_width_ft: Optional[float] = Field(default=None, gt=0)
    plot_shape: str = "Rectangular"
    location: str = ""
    budget: float = Field(..., gt=0)
    floors: int = Field(default=1, ge=1, le=5)
    bedrooms: int = Field(default=2, ge=1, le=10)
    bathrooms: int = Field(default=2, ge=1, le=10)
    has_kitchen: bool = True
    has_parking: bool = True
    has_balcony: bool = True
    style: str = "Contemporary"
    extra_requirements: List[str] = Field(default_factory=list)


def _build_layout_rooms(built_up_length: float, built_up_width: float, floors: int, bedrooms: int, bathrooms: int, has_kitchen: bool, has_parking: bool, has_balcony: bool) -> list[dict]:
    rooms: list[dict] = []
    # Ground floor proportional layout
    w = max(18.0, round(built_up_width, 1))
    l = max(24.0, round(built_up_length, 1))

    if has_parking:
        rooms.append({"name": "Parking", "floor": 0, "x": 0, "z": 0, "w": round(w * 0.42, 1), "d": 14.0, "color": "#cbd5e1"})
    rooms.append({"name": "Living Hall", "floor": 0, "x": round(w * (0.42 if has_parking else 0), 1), "z": 0, "w": round(w * (0.58 if has_parking else 1.0), 1), "d": round(l * 0.42, 1), "color": "#fef3c7"})
    if has_kitchen:
        rooms.append({"name": "Kitchen", "floor": 0, "x": 0, "z": round(l * 0.42, 1), "w": round(w * 0.36, 1), "d": round(l * 0.25, 1), "color": "#dcfce7"})
    rooms.append({"name": "Dining", "floor": 0, "x": round(w * 0.36, 1), "z": round(l * 0.42, 1), "w": round(w * 0.64, 1), "d": round(l * 0.25, 1), "color": "#e0f2fe"})

    gf_beds = min(bedrooms, max(1, math.ceil(bedrooms / floors)))
    for i in range(gf_beds):
        bw = round(w / max(1, gf_beds), 1)
        rooms.append({
            "name": f"Bedroom {i + 1}",
            "floor": 0,
            "x": round(i * bw, 1),
            "z": round(l * 0.67, 1),
            "w": bw,
            "d": round(l * 0.33, 1),
            "color": "#ede9fe",
        })

    remaining_beds = bedrooms - gf_beds
    for f in range(1, floors):
        beds_here = remaining_beds if f == floors - 1 else min(remaining_beds, math.ceil(remaining_beds / max(1, floors - f)))
        remaining_beds -= beds_here
        count = max(1, beds_here)
        bw = round(w / count, 1)
        for i in range(count):
            rooms.append({
                "name": f"Bedroom {gf_beds + i + 1}" if beds_here > 0 else "Family Lounge",
                "floor": f,
                "x": round(i * bw, 1),
                "z": round(l * 0.12, 1),
                "w": bw,
                "d": round(l * 0.62, 1),
                "color": "#ede9fe" if beds_here > 0 else "#fef9c3",
            })
        if has_balcony:
            rooms.append({
                "name": "Balcony",
                "floor": f,
                "x": round(w * 0.1, 1),
                "z": 0,
                "w": round(w * 0.8, 1),
                "d": round(max(4.0, l * 0.12), 1),
                "color": "#bae6fd",
            })

    # Attached/common bathrooms summary marker
    for b in range(min(bathrooms, 4)):
        floor_idx = 0 if b < 2 or floors == 1 else 1
        rooms.append({
            "name": f"Bath {b + 1}",
            "floor": floor_idx,
            "x": round((b % 2) * (w - 6.0), 1),
            "z": round(l - 7.0, 1),
            "w": 6.0,
            "d": 7.0,
            "color": "#f1f5f9",
        })
    return rooms


@router.post("/evaluate")
def evaluate_plan(payload: PlanningInput, user: CurrentUser = Depends(get_current_user)):
    unit = payload.land_unit.lower().strip()
    if payload.plot_length_ft and payload.plot_width_ft:
        plot_l = payload.plot_length_ft
        plot_w = payload.plot_width_ft
        land_sqft = round(plot_l * plot_w, 1)
    elif payload.land_area:
        land_sqft = round(payload.land_area * SQFT_PER_CENT, 1) if unit == "cents" else round(payload.land_area, 1)
        plot_w = round(math.sqrt(land_sqft / 1.5), 1)
        plot_l = round(land_sqft / plot_w, 1)
    else:
        raise HTTPException(status_code=422, detail="Provide either land_area or both plot_length_ft and plot_width_ft.")

    # Indicative setbacks (conceptual only, not statutory approval)
    front_sb = 5.0 if land_sqft >= 1200 else 3.5
    rear_sb = 3.0 if land_sqft >= 1200 else 2.5
    side_sb = 3.0 if land_sqft >= 1800 else 2.0

    buildable_l = max(14.0, round(plot_l - front_sb - rear_sb, 1))
    buildable_w = max(12.0, round(plot_w - 2 * side_sb, 1))
    footprint_max_sqft = round(buildable_l * buildable_w, 1)

    desired_built_up_min = (
        payload.bedrooms * 165
        + payload.bathrooms * 45
        + (110 if payload.has_kitchen else 0)
        + 260  # living + dining + circulation
        + (140 if payload.has_parking else 0)
        + (80 if payload.has_balcony else 0)
    )

    alternatives = []
    configs = [
        ("Compact Value", "Economy", 0.82, "#f5f0e6", "#7c5832", "Flat Modern"),
        ("Balanced ILLAM Standard", "Standard", 0.92, "#fffdf9", "#1e3a5f", payload.style),
        ("Spacious Signature", "Premium", 1.0, "#f3f4f6", "#0f766e", "Contemporary Villa" if payload.style == "Contemporary" else payload.style),
    ]

    for idx, (label, tier, cov_factor, wall_color, accent_color, style_name) in enumerate(configs, start=1):
        tier_info = COST_TIERS[tier]
        per_floor_sqft = round(footprint_max_sqft * cov_factor, 1)
        total_built_up = round(per_floor_sqft * payload.floors, 1)
        est_cost = round(total_built_up * tier_info["rate_per_sqft"])
        budget_delta = round(payload.budget - est_cost)
        budget_fit = (
            "Within Budget" if budget_delta >= 0
            else "Slightly Over Budget" if abs(budget_delta) <= payload.budget * 0.15
            else "Over Budget"
        )
        alt_l = round(buildable_l * math.sqrt(cov_factor), 1)
        alt_w = round(buildable_w * math.sqrt(cov_factor), 1)

        alternatives.append({
            "option_id": f"alt-{idx}",
            "title": label,
            "tier": tier,
            "tier_description": tier_info["desc"],
            "style": style_name,
            "rate_per_sqft": tier_info["rate_per_sqft"],
            "plot_length_ft": plot_l,
            "plot_width_ft": plot_w,
            "land_area_sqft": land_sqft,
            "land_area_cents": round(land_sqft / SQFT_PER_CENT, 2),
            "built_up_length_ft": alt_l,
            "built_up_width_ft": alt_w,
            "per_floor_sqft": per_floor_sqft,
            "built_up_sqft": total_built_up,
            "floors": payload.floors,
            "bedrooms": payload.bedrooms,
            "bathrooms": payload.bathrooms,
            "parking": 1 if payload.has_parking else 0,
            "balcony": 1 if payload.has_balcony else 0,
            "estimated_cost": est_cost,
            "budget_delta": budget_delta,
            "budget_fit": budget_fit,
            "material_cost_estimate": round(est_cost * 0.62),
            "labour_cost_estimate": round(est_cost * 0.28),
            "misc_and_approvals_estimate": round(est_cost * 0.10),
            "setbacks_ft": {"front": front_sb, "rear": rear_sb, "left": side_sb, "right": side_sb},
            "feasible_rooms": total_built_up >= desired_built_up_min,
            "min_recommended_sqft": desired_built_up_min,
            "exterior": {
                "wall_color": wall_color,
                "accent_color": accent_color,
                "roof_type": "Sloped Tile" if "Traditional" in style_name or "Kerala" in style_name else "Flat Parapet",
                "window_tint": "#334155",
            },
            "layout": {
                "built_up_length_ft": alt_l,
                "built_up_width_ft": alt_w,
                "rooms": _build_layout_rooms(
                    alt_l, alt_w, payload.floors, payload.bedrooms, payload.bathrooms,
                    payload.has_kitchen, payload.has_parking, payload.has_balcony,
                ),
            },
        })

    return {
        "input_summary": {
            "land_area_sqft": land_sqft,
            "land_area_cents": round(land_sqft / SQFT_PER_CENT, 2),
            "plot_length_ft": plot_l,
            "plot_width_ft": plot_w,
            "plot_shape": payload.plot_shape,
            "budget": payload.budget,
            "floors": payload.floors,
            "bedrooms": payload.bedrooms,
            "bathrooms": payload.bathrooms,
            "style": payload.style,
        },
        "alternatives": alternatives,
        "disclaimer": DISCLAIMER,
    }

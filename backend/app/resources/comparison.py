"""
ILLAM Backend - Resource Discovery Foundation
app/resources/comparison.py + public serialization

Task 10 - Material Comparison Foundation
Task 12 - Private contact info must never appear in public output
"""

from __future__ import annotations

from dataclasses import asdict
from typing import List, Optional

from .models import Engineer, LabourTeam, MaterialCategory, Supplier


def build_material_comparison(
    suppliers: List[Supplier], category: MaterialCategory
) -> List[dict]:
    """
    Task 10: build a comparison table row per supplier for a given
    material category. Only suppliers that actually list a matching
    material contribute a row - never fabricated/inferred data.
    """
    rows = []
    for supplier in suppliers:
        matching = [m for m in supplier.materials if m.category == category]
        if not matching:
            continue

        # If a supplier lists multiple products in this category, show
        # the cheapest priced one as the headline row (still real data,
        # not invented).
        matching_with_price = [m for m in matching if m.price is not None]
        headline = min(matching_with_price, key=lambda m: m.price) if matching_with_price else matching[0]

        rows.append(
            {
                "supplier_id": supplier.supplier_id,
                "supplier_name": supplier.business_name,
                "material": headline.product_name,
                "unit": headline.unit,
                "price": headline.price,  # None if not provided - never guessed
                "price_data_source": "supplier_provided",
                "quality_notes": headline.quality_notes,
                "quality_verified": headline.quality_evidence_source is not None,
                "availability": headline.availability_status.value,
                "delivery_available": headline.delivery_available,
                "rating": supplier.rating,
                "rating_review_count": supplier.review_count,
                "is_demo_data": headline.is_demo_data,
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Public-facing serialization (Task 12: never expose private fields)
# ---------------------------------------------------------------------------

PRIVATE_SUPPLIER_FIELDS = {"contact_info", "owner_user_id"}
PRIVATE_ENGINEER_FIELDS = {"contact_info", "owner_user_id"}
PRIVATE_LABOUR_TEAM_FIELDS = {"contact_info", "owner_user_id"}


def _strip_private_fields(data: dict, private_fields: set, include_private: bool) -> dict:
    if include_private:
        return data
    return {k: v for k, v in data.items() if k not in private_fields}


def to_public_dict(resource, include_private: bool = False) -> dict:
    """
    Serialize a Supplier/Engineer/LabourTeam to a plain dict.

    `include_private=True` is only intended to be passed by a caller
    that has already confirmed authorization (the resource owner, or an
    admin) - this function itself does not check authorization, that is
    the API layer's job (see routers - Task 4/12).
    """
    if isinstance(resource, Supplier):
        private_fields = PRIVATE_SUPPLIER_FIELDS
    elif isinstance(resource, Engineer):
        private_fields = PRIVATE_ENGINEER_FIELDS
    elif isinstance(resource, LabourTeam):
        private_fields = PRIVATE_LABOUR_TEAM_FIELDS
    else:
        raise TypeError(f"Unsupported resource type: {type(resource)}")

    data = asdict(resource)

    # Location: only expose approximate location publicly (Day 6 Sec 26).
    if not include_private and data.get("location") is not None:
        loc = data["location"]
        loc["latitude"] = round(loc["latitude"], 2)  # coarsened
        loc["longitude"] = round(loc["longitude"], 2)
        loc["address_text"] = ""  # exact address withheld publicly

    # Flatten availability summary fields alongside the nested record so
    # both schema consumers (availability_status) and nested consumers
    # (availability.status) receive consistent real values.
    if isinstance(resource, (Engineer, LabourTeam)) and isinstance(data.get("availability"), dict):
        avail = data["availability"]
        data.setdefault("availability_status", avail.get("status"))
        data.setdefault("current_project_ref", avail.get("current_project_ref"))
        data.setdefault("expected_completion", avail.get("expected_completion"))
        data.setdefault("next_available_date", avail.get("next_available_date"))

    return _strip_private_fields(data, private_fields, include_private)

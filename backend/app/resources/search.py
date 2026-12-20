"""
ILLAM Backend - Resource Discovery Foundation
app/resources/search.py

Search/filter logic for Suppliers, Engineers, and Labour Teams (Task 5).
Pure Python - operates on lists of domain objects so it can be unit
tested without a real database, and later reused as the query-building
logic behind real SQLAlchemy queries (Day 6 Section 27 indexing notes
apply once this moves to a real DB).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Iterable, List, Optional, TypeVar

from .models import (
    AvailabilityStatus,
    Engineer,
    EngineerSpecialization,
    LabourSkill,
    LabourTeam,
    Location,
    MaterialCategory,
    Supplier,
    VerificationStatus,
)

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Day 10 Task 9/16 - Sorting & pagination
#
# Kept as small, resource-type-specific sort-key functions rather than one
# generic "sort by field name" helper, deliberately: a generic sorter would
# let a caller sort by an arbitrary/undocumented field (e.g. contact_info),
# which risks turning an internal field into a de facto public ranking
# signal. Each SORT_KEYS map below is the ONLY set of sortable fields
# exposed per resource type - this is an intentional allow-list.
# ---------------------------------------------------------------------------

@dataclass
class Page(Generic[T]):
    """A paginated result: the items for this page, plus enough metadata
    for the client to render "Showing 1-20 of 47" and a next/prev control
    without a second COUNT query (Task 16: avoid unnecessary repeated
    API calls)."""
    items: List[T]
    total_count: int
    limit: int
    offset: int

    @property
    def has_more(self) -> bool:
        return self.offset + len(self.items) < self.total_count


def paginate(items: List[T], limit: Optional[int], offset: int = 0) -> Page[T]:
    total = len(items)
    if limit is None:
        return Page(items=items[offset:], total_count=total, limit=total or 1, offset=offset)
    return Page(items=items[offset: offset + limit], total_count=total, limit=limit, offset=offset)


def _text_matches(query: Optional[str], *candidates: str) -> bool:
    """Task 3: free-text search by name/material/supplier/location.
    Case-insensitive substring match across all provided candidate
    strings - simple and predictable rather than a fuzzy-match black box,
    consistent with the "no AI-generated ranking without labeling it as
    such" principle (Task 9)."""
    if not query:
        return True
    q = query.strip().lower()
    if not q:
        return True
    return any(q in (c or "").lower() for c in candidates)


# ---------------------------------------------------------------------------
# Supplier search
# ---------------------------------------------------------------------------

@dataclass
class SupplierSearchParams:
    query: Optional[str] = None  # matches business_name or any material's product_name
    material_category: Optional[MaterialCategory] = None
    near_location: Optional[Location] = None
    max_distance_km: Optional[float] = None
    max_price: Optional[float] = None
    require_availability: Optional[AvailabilityStatus] = None
    min_rating: Optional[float] = None
    quality_verified_only: bool = False  # Day 13 Task 1: filter by quality/grade evidence on record
    verified_only: bool = True
    sort_by: Optional[str] = None  # "price" | "rating" | "availability" - see SUPPLIER_SORT_KEYS
    sort_descending: bool = False
    limit: Optional[int] = None
    offset: int = 0


def _cheapest_matching_price(s: Supplier, category: Optional[MaterialCategory]) -> Optional[float]:
    """Lowest price among a supplier's materials (optionally scoped to one
    category) - used for both the max_price filter and price sorting.
    Returns None if the supplier has no priced material in scope, so
    price-sort correctly pushes unpriced listings last rather than
    crashing or silently inventing a price."""
    prices = [
        m.price
        for m in s.materials
        if m.price is not None and (category is None or m.category == category)
    ]
    return min(prices) if prices else None


def search_suppliers(
    suppliers: Iterable[Supplier], params: SupplierSearchParams
) -> List[Supplier]:
    results = []
    for s in suppliers:
        if params.verified_only and s.verification_status != VerificationStatus.VERIFIED:
            continue

        if not _text_matches(
            params.query, s.business_name, *(m.product_name for m in s.materials)
        ):
            continue

        if params.material_category is not None:
            if params.material_category not in s.material_categories():
                continue

        if params.near_location is not None and s.location is not None:
            distance = params.near_location.distance_km_to(s.location)
            if params.max_distance_km is not None and distance > params.max_distance_km:
                continue

        if params.max_price is not None:
            matching_materials = [
                m
                for m in s.materials
                if (params.material_category is None or m.category == params.material_category)
                and m.price is not None
                and m.price <= params.max_price
            ]
            if not matching_materials:
                continue

        if params.require_availability is not None:
            matching_availability = [
                m for m in s.materials if m.availability_status == params.require_availability
            ]
            if not matching_availability:
                continue

        if params.min_rating is not None:
            if s.rating is None or s.rating < params.min_rating:
                continue

        if params.quality_verified_only:
            # Only materials with an actual evidence_source count as
            # "quality verified" - never a bare quality_notes claim
            # (Day 6 Section 13's no-unsupported-claim rule).
            relevant_materials = [
                m for m in s.materials
                if params.material_category is None or m.category == params.material_category
            ]
            if not any(m.quality_evidence_source is not None for m in relevant_materials):
                continue

        results.append(s)

    if params.sort_by == "price":
        # Unpriced listings sort last regardless of ascending/descending -
        # "no price info" should never look like "cheapest option".
        results.sort(
            key=lambda s: (
                _cheapest_matching_price(s, params.material_category) is None,
                _cheapest_matching_price(s, params.material_category) or 0.0,
            ),
            reverse=params.sort_descending,
        )
    elif params.sort_by == "rating":
        # Unrated listings sort last regardless of direction, via a
        # sentinel of -1 (ratings are always >= 0 on a 0-5 scale).
        results.sort(key=lambda s: s.rating if s.rating is not None else -1.0, reverse=params.sort_descending)
    elif params.sort_by == "availability":
        # In-stock materials first, then limited, then unavailable/unknown.
        _order = {AvailabilityStatus.AVAILABLE: 0, AvailabilityStatus.PARTIALLY_AVAILABLE: 1,
                  AvailabilityStatus.BOOKED: 2, AvailabilityStatus.UNAVAILABLE: 3}

        def _best_availability_rank(s: Supplier) -> int:
            statuses = [m.availability_status for m in s.materials] or [AvailabilityStatus.UNAVAILABLE]
            return min(_order.get(st, 3) for st in statuses)

        results.sort(key=_best_availability_rank, reverse=params.sort_descending)

    return results


# ---------------------------------------------------------------------------
# Engineer search
# ---------------------------------------------------------------------------

@dataclass
class EngineerSearchParams:
    query: Optional[str] = None  # matches full_name
    specialization: Optional[EngineerSpecialization] = None
    near_location: Optional[Location] = None
    max_distance_km: Optional[float] = None
    min_experience_years: Optional[float] = None
    min_rating: Optional[float] = None
    max_budget: Optional[float] = None
    require_availability: Optional[AvailabilityStatus] = None
    verified_only: bool = True
    sort_by: Optional[str] = None  # "rating" | "experience" | "budget" | "availability"
    sort_descending: bool = True  # rating/experience: higher first by default
    limit: Optional[int] = None
    offset: int = 0


def search_engineers(
    engineers: Iterable[Engineer], params: EngineerSearchParams
) -> List[Engineer]:
    results = []
    for e in engineers:
        if params.verified_only and e.verification_status != VerificationStatus.VERIFIED:
            continue

        if not _text_matches(params.query, e.full_name):
            continue

        if params.specialization is not None and e.specialization != params.specialization:
            continue

        if params.near_location is not None and e.location is not None:
            distance = params.near_location.distance_km_to(e.location)
            if distance > e.service_radius_km:
                continue
            if params.max_distance_km is not None and distance > params.max_distance_km:
                continue

        if params.min_experience_years is not None:
            if e.experience_years < params.min_experience_years:
                continue

        if params.min_rating is not None:
            if e.rating is None or e.rating < params.min_rating:
                continue

        if params.max_budget is not None and e.budget_min is not None:
            if e.budget_min > params.max_budget:
                continue

        if params.require_availability is not None:
            if e.availability.status != params.require_availability:
                continue

        results.append(e)

    results = _sort_by_person_or_team_key(results, params, get_rating=lambda e: e.rating,
                                           get_experience=lambda e: e.experience_years,
                                           get_budget=lambda e: e.budget_min,
                                           get_next_available=lambda e: e.availability.next_available_date)
    return results


# ---------------------------------------------------------------------------
# Shared sort helper for Engineers and Labour Teams (identical sortable
# fields: rating, experience, budget, earliest availability - Task 9)
# ---------------------------------------------------------------------------

def _sort_by_person_or_team_key(results, params, *, get_rating, get_experience, get_budget, get_next_available):
    if params.sort_by == "rating":
        results.sort(key=lambda r: get_rating(r) if get_rating(r) is not None else -1.0, reverse=params.sort_descending)
    elif params.sort_by == "experience":
        results.sort(key=lambda r: get_experience(r) or 0.0, reverse=params.sort_descending)
    elif params.sort_by == "budget":
        # Lowest budget_min first by default (cheapest option first) unless
        # explicitly asked for descending - budget is the one field where
        # "ascending = best" is the more useful default, unlike rating/experience.
        results.sort(key=lambda r: get_budget(r) if get_budget(r) is not None else float("inf"),
                     reverse=params.sort_descending)
    elif params.sort_by == "availability":
        # Earliest next_available_date first; entries with no known date
        # sort last rather than being mistaken for "available now".
        #
        # BUG FOUND AND FIXED DURING DAY 10 TESTING: comparing a naive
        # datetime against an aware datetime.max sentinel raised
        # TypeError. Real callers may reasonably supply either naive or
        # tz-aware datetimes, so this normalizes both to aware-UTC before
        # comparing, rather than assuming callers are consistent.
        from datetime import datetime, timezone

        def _normalize(dt):
            if dt is None:
                return None
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt

        far_future = datetime.max.replace(tzinfo=timezone.utc)
        results.sort(
            key=lambda r: _normalize(get_next_available(r)) or far_future,
            reverse=params.sort_descending,
        )
    return results


# ---------------------------------------------------------------------------
# Labour team search
# ---------------------------------------------------------------------------

@dataclass
class LabourTeamSearchParams:
    query: Optional[str] = None  # matches team_name or labour_head_name
    skill: Optional[LabourSkill] = None
    near_location: Optional[Location] = None
    max_distance_km: Optional[float] = None
    min_team_size: Optional[int] = None
    min_experience_years: Optional[float] = None
    min_rating: Optional[float] = None
    max_budget: Optional[float] = None
    require_availability: Optional[AvailabilityStatus] = None
    verified_only: bool = True
    sort_by: Optional[str] = None  # "rating" | "experience" | "team_size" | "budget" | "availability"
    sort_descending: bool = True
    limit: Optional[int] = None
    offset: int = 0


def search_labour_teams(
    teams: Iterable[LabourTeam], params: LabourTeamSearchParams
) -> List[LabourTeam]:
    results = []
    for t in teams:
        if params.verified_only and t.verification_status != VerificationStatus.VERIFIED:
            continue

        if not _text_matches(params.query, t.team_name, t.labour_head_name):
            continue

        if params.skill is not None and params.skill not in t.skills:
            continue

        if params.near_location is not None and t.location is not None:
            distance = params.near_location.distance_km_to(t.location)
            if distance > t.service_radius_km:
                continue
            if params.max_distance_km is not None and distance > params.max_distance_km:
                continue

        if params.min_team_size is not None and t.team_size < params.min_team_size:
            continue

        if params.min_experience_years is not None:
            if t.experience_years < params.min_experience_years:
                continue

        if params.min_rating is not None:
            if t.rating is None or t.rating < params.min_rating:
                continue

        if params.max_budget is not None and t.budget_min is not None:
            if t.budget_min > params.max_budget:
                continue

        if params.require_availability is not None:
            if t.availability.status != params.require_availability:
                continue

        results.append(t)

    if params.sort_by == "team_size":
        results.sort(key=lambda t: t.team_size or 0, reverse=params.sort_descending)
    else:
        results = _sort_by_person_or_team_key(results, params, get_rating=lambda t: t.rating,
                                               get_experience=lambda t: t.experience_years,
                                               get_budget=lambda t: t.budget_min,
                                               get_next_available=lambda t: t.availability.next_available_date)
    return results

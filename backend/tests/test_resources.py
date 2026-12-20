"""
ILLAM Backend - Resource Discovery Foundation
tests/test_resources.py

REAL, EXECUTABLE tests (stdlib unittest, no external packages required)
covering Task 13's test list:
    1. Create a supplier.
    2. Create an engineer profile.
    3. Create a labour team profile.
    4. Search resources.
    5. Filter by location.
    6. Filter by specialization/skill.
    7. Filter by availability.
    8. Filter by rating.
    9. Filter by budget.
    10. Open resource details (public serialization).
    11. Verify authorization (ownership).
    12. Verify unverified professionals are not shown as verified /
        do not appear in default (verified_only) search results.
    13. (Responsive UI - not applicable to this backend-only test file;
        covered separately in the frontend component notes.)
    14. (Existing ILLAM features still work - not applicable here since
        no prior backend code exists to regress against; see the Day 9
        report for this caveat.)

Run with (from backend/ directory):
    python -m unittest tests.test_resources -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.resources.comparison import build_material_comparison, to_public_dict
from app.resources.models import (
    AvailabilityRecord,
    AvailabilityStatus,
    Engineer,
    EngineerSpecialization,
    LabourSkill,
    LabourTeam,
    Location,
    MaterialCategory,
    MaterialListing,
    RequestStatus,
    ResourceRequest,
    ResourceType,
    Supplier,
    VerificationStatus,
)
from app.resources.repository import (
    AuthorizationError,
    InvalidTransitionError,
    NotFoundError,
    ResourceRepository,
    UnavailableResourceError,
)
from app.resources.search import (
    EngineerSearchParams,
    LabourTeamSearchParams,
    Page,
    SupplierSearchParams,
    paginate,
    search_engineers,
    search_labour_teams,
    search_suppliers,
)

CHENNAI = Location(latitude=13.0827, longitude=80.2707, city="Chennai")
COIMBATORE = Location(latitude=11.0168, longitude=76.9558, city="Coimbatore")
CHENNAI_NEARBY = Location(latitude=13.05, longitude=80.25, city="Chennai (nearby)")


class TestSupplierCRUD(unittest.TestCase):
    """Task 13, item 1: Create a supplier."""

    def setUp(self):
        self.repo = ResourceRepository()

    def test_create_supplier(self):
        supplier = Supplier(
            business_name="Chennai Cement Depot",
            contact_info="9999900000",
            location=CHENNAI,
            materials=[
                MaterialListing(
                    material_id="m1",
                    category=MaterialCategory.CEMENT,
                    product_name="UltraTech OPC 53",
                    unit="bag",
                    price=380.0,
                    quality_notes="ISI marked",
                    quality_evidence_source="ISI certification on file",
                    availability_status=AvailabilityStatus.AVAILABLE,
                    delivery_available=True,
                )
            ],
        )
        created = self.repo.create_supplier(supplier, acting_user_id="user-1")

        self.assertEqual(created.owner_user_id, "user-1")
        # Task 8: new resources must start unverified, never auto-verified.
        self.assertEqual(created.verification_status, VerificationStatus.PENDING_VERIFICATION)
        self.assertEqual(self.repo.get_supplier(created.supplier_id).business_name,
                          "Chennai Cement Depot")


class TestEngineerCRUD(unittest.TestCase):
    """Task 13, item 2: Create an engineer profile."""

    def setUp(self):
        self.repo = ResourceRepository()

    def test_create_engineer(self):
        engineer = Engineer(
            full_name="Rakesh Kumar",
            contact_info="9999911111",
            specialization=EngineerSpecialization.STRUCTURAL_ENGINEER,
            experience_years=8,
            location=CHENNAI,
            service_radius_km=20,
        )
        created = self.repo.create_engineer(engineer, acting_user_id="user-2")

        self.assertEqual(created.owner_user_id, "user-2")
        self.assertEqual(created.verification_status, VerificationStatus.PENDING_VERIFICATION)
        self.assertEqual(self.repo.get_engineer(created.engineer_id).full_name, "Rakesh Kumar")


class TestLabourTeamCRUD(unittest.TestCase):
    """Task 13, item 3: Create a labour team profile."""

    def setUp(self):
        self.repo = ResourceRepository()

    def test_create_labour_team(self):
        team = LabourTeam(
            labour_head_name="Suresh",
            contact_info="9999922222",
            team_name="Team Alpha",
            skills=[LabourSkill.MASON, LabourSkill.TILE_WORKER],
            team_size=5,
            location=CHENNAI,
        )
        created = self.repo.create_labour_team(team, acting_user_id="user-3")

        self.assertEqual(created.owner_user_id, "user-3")
        self.assertEqual(created.verification_status, VerificationStatus.PENDING_VERIFICATION)
        self.assertIn(LabourSkill.MASON, self.repo.get_labour_team(created.team_id).skills)


class TestSearchAndFilters(unittest.TestCase):
    """
    Task 13, items 4-9: search, filter by location, specialization/skill,
    availability, rating, budget.
    """

    def setUp(self):
        self.repo = ResourceRepository()

        # A verified, nearby, available, well-rated engineer.
        e1 = Engineer(
            full_name="Rakesh Kumar",
            specialization=EngineerSpecialization.STRUCTURAL_ENGINEER,
            experience_years=8,
            location=CHENNAI,
            service_radius_km=30,
            rating=4.8,
            budget_min=2000,
            budget_max=5000,
            availability=AvailabilityRecord(status=AvailabilityStatus.AVAILABLE),
        )
        self.e1 = self.repo.create_engineer(e1, "owner-e1")
        self.repo.set_verification_status("engineer", self.e1.engineer_id,
                                           VerificationStatus.VERIFIED, acting_role="admin")

        # A verified but far-away, lower-rated, booked engineer.
        e2 = Engineer(
            full_name="Priya S",
            specialization=EngineerSpecialization.STRUCTURAL_ENGINEER,
            experience_years=3,
            location=COIMBATORE,
            service_radius_km=20,
            rating=3.5,
            budget_min=1500,
            budget_max=3000,
            availability=AvailabilityRecord(status=AvailabilityStatus.BOOKED),
        )
        self.e2 = self.repo.create_engineer(e2, "owner-e2")
        self.repo.set_verification_status("engineer", self.e2.engineer_id,
                                           VerificationStatus.VERIFIED, acting_role="admin")

        # An UNVERIFIED engineer (should never appear in default search).
        e3 = Engineer(
            full_name="Unverified Eng",
            specialization=EngineerSpecialization.STRUCTURAL_ENGINEER,
            experience_years=10,
            location=CHENNAI,
            rating=5.0,
        )
        self.e3 = self.repo.create_engineer(e3, "owner-e3")
        # NOTE: intentionally left PENDING_VERIFICATION - not verified.

        # Labour team
        t1 = LabourTeam(
            team_name="Team Alpha",
            skills=[LabourSkill.MASON],
            team_size=5,
            location=CHENNAI,
            service_radius_km=25,
            rating=4.6,
            availability=AvailabilityRecord(status=AvailabilityStatus.AVAILABLE),
        )
        self.t1 = self.repo.create_labour_team(t1, "owner-t1")
        self.repo.set_verification_status("labour_team", self.t1.team_id,
                                           VerificationStatus.VERIFIED, acting_role="admin")

        # Supplier
        s1 = Supplier(
            business_name="Chennai Cement Depot",
            location=CHENNAI,
            materials=[
                MaterialListing(
                    material_id="m1", category=MaterialCategory.CEMENT,
                    product_name="UltraTech OPC 53", unit="bag", price=380.0,
                    availability_status=AvailabilityStatus.AVAILABLE,
                )
            ],
            rating=4.5,
        )
        self.s1 = self.repo.create_supplier(s1, "owner-s1")
        self.repo.set_verification_status("supplier", self.s1.supplier_id,
                                           VerificationStatus.VERIFIED, acting_role="admin")

    def test_search_returns_verified_results(self):
        results = search_engineers(self.repo.list_engineers(), EngineerSearchParams())
        ids = {r.engineer_id for r in results}
        self.assertIn(self.e1.engineer_id, ids)
        self.assertIn(self.e2.engineer_id, ids)
        # Task 13 item 12 / Task 8: unverified professional must be excluded.
        self.assertNotIn(self.e3.engineer_id, ids)

    def test_filter_by_location(self):
        results = search_engineers(
            self.repo.list_engineers(),
            EngineerSearchParams(near_location=CHENNAI_NEARBY, max_distance_km=50),
        )
        ids = {r.engineer_id for r in results}
        self.assertIn(self.e1.engineer_id, ids)   # within range
        self.assertNotIn(self.e2.engineer_id, ids)  # Coimbatore is far from Chennai

    def test_filter_by_specialization(self):
        results = search_engineers(
            self.repo.list_engineers(),
            EngineerSearchParams(specialization=EngineerSpecialization.ARCHITECT),
        )
        self.assertEqual(len(results), 0)  # none of the seeded engineers are Architects

    def test_filter_by_skill(self):
        results = search_labour_teams(
            self.repo.list_labour_teams(),
            LabourTeamSearchParams(skill=LabourSkill.ELECTRICIAN),
        )
        self.assertEqual(len(results), 0)  # Team Alpha only has Mason

        results2 = search_labour_teams(
            self.repo.list_labour_teams(),
            LabourTeamSearchParams(skill=LabourSkill.MASON),
        )
        self.assertEqual(len(results2), 1)

    def test_filter_by_availability(self):
        results = search_engineers(
            self.repo.list_engineers(),
            EngineerSearchParams(require_availability=AvailabilityStatus.AVAILABLE),
        )
        ids = {r.engineer_id for r in results}
        self.assertIn(self.e1.engineer_id, ids)
        self.assertNotIn(self.e2.engineer_id, ids)  # booked

    def test_filter_by_rating(self):
        results = search_engineers(
            self.repo.list_engineers(), EngineerSearchParams(min_rating=4.0)
        )
        ids = {r.engineer_id for r in results}
        self.assertIn(self.e1.engineer_id, ids)     # 4.8
        self.assertNotIn(self.e2.engineer_id, ids)  # 3.5

    def test_filter_by_budget(self):
        results = search_engineers(
            self.repo.list_engineers(), EngineerSearchParams(max_budget=1800)
        )
        ids = {r.engineer_id for r in results}
        # e1's budget_min (2000) exceeds 1800 -> excluded
        self.assertNotIn(self.e1.engineer_id, ids)
        # e2's budget_min (1500) is <= 1800 -> included
        self.assertIn(self.e2.engineer_id, ids)

    def test_supplier_search_by_material_category(self):
        results = search_suppliers(
            self.repo.list_suppliers(),
            SupplierSearchParams(material_category=MaterialCategory.STEEL),
        )
        self.assertEqual(len(results), 0)  # supplier only lists Cement

        results2 = search_suppliers(
            self.repo.list_suppliers(),
            SupplierSearchParams(material_category=MaterialCategory.CEMENT),
        )
        self.assertEqual(len(results2), 1)


class TestResourceDetailAndPrivacy(unittest.TestCase):
    """Task 13, item 10: open resource details, and Task 12: no private
    contact info leakage in public views."""

    def setUp(self):
        self.repo = ResourceRepository()
        engineer = Engineer(
            full_name="Rakesh Kumar",
            contact_info="9999911111",  # PRIVATE - must never appear publicly
            specialization=EngineerSpecialization.STRUCTURAL_ENGINEER,
            location=CHENNAI,
        )
        self.engineer = self.repo.create_engineer(engineer, "owner-e1")

    def test_public_view_hides_contact_info(self):
        public = to_public_dict(self.engineer, include_private=False)
        self.assertNotIn("contact_info", public)
        self.assertNotIn("owner_user_id", public)
        self.assertEqual(public["full_name"], "Rakesh Kumar")

    def test_public_view_coarsens_location(self):
        public = to_public_dict(self.engineer, include_private=False)
        # exact coords should be rounded (coarsened), address withheld
        self.assertEqual(public["location"]["address_text"], "")
        self.assertNotEqual(public["location"]["latitude"], CHENNAI.latitude)

    def test_owner_view_includes_contact_info(self):
        private = to_public_dict(self.engineer, include_private=True)
        self.assertEqual(private["contact_info"], "9999911111")


class TestAuthorization(unittest.TestCase):
    """Task 13, item 11: verify authorization (ownership enforcement)."""

    def setUp(self):
        self.repo = ResourceRepository()
        supplier = Supplier(business_name="X Cement", location=CHENNAI)
        self.supplier = self.repo.create_supplier(supplier, acting_user_id="owner-user")

    def test_owner_can_update_own_resource(self):
        updated = self.repo.update_supplier(
            self.supplier.supplier_id,
            {"business_name": "X Cement Updated"},
            acting_user_id="owner-user",
        )
        self.assertEqual(updated.business_name, "X Cement Updated")

    def test_other_user_cannot_update_resource(self):
        with self.assertRaises(AuthorizationError):
            self.repo.update_supplier(
                self.supplier.supplier_id,
                {"business_name": "Hacked Name"},
                acting_user_id="some-other-user",
            )

    def test_admin_can_update_any_resource(self):
        updated = self.repo.update_supplier(
            self.supplier.supplier_id,
            {"business_name": "Admin Updated"},
            acting_user_id="admin-user",
            acting_role="admin",
        )
        self.assertEqual(updated.business_name, "Admin Updated")

    def test_update_cannot_smuggle_verification_status_change(self):
        """Task 8 + 12: verification_status must be un-settable via update()."""
        updated = self.repo.update_supplier(
            self.supplier.supplier_id,
            {"verification_status": VerificationStatus.VERIFIED, "business_name": "Still X"},
            acting_user_id="owner-user",
        )
        self.assertEqual(updated.verification_status, VerificationStatus.PENDING_VERIFICATION)
        self.assertEqual(updated.business_name, "Still X")


class TestVerification(unittest.TestCase):
    """
    Task 13, item 12: verify unverified professionals are not shown as
    verified, and that only admins can change verification status.
    """

    def setUp(self):
        self.repo = ResourceRepository()
        engineer = Engineer(full_name="New Engineer", location=CHENNAI)
        self.engineer = self.repo.create_engineer(engineer, "owner-e")

    def test_new_resource_defaults_to_pending(self):
        self.assertEqual(
            self.repo.get_engineer(self.engineer.engineer_id).verification_status,
            VerificationStatus.PENDING_VERIFICATION,
        )

    def test_owner_cannot_self_verify(self):
        with self.assertRaises(AuthorizationError):
            self.repo.set_verification_status(
                "engineer", self.engineer.engineer_id,
                VerificationStatus.VERIFIED, acting_role="user",
            )

    def test_admin_can_verify(self):
        updated = self.repo.set_verification_status(
            "engineer", self.engineer.engineer_id,
            VerificationStatus.VERIFIED, acting_role="admin",
        )
        self.assertEqual(updated.verification_status, VerificationStatus.VERIFIED)

    def test_unverified_excluded_from_default_search(self):
        results = search_engineers(self.repo.list_engineers(), EngineerSearchParams())
        self.assertEqual(len(results), 0)  # still pending - must not appear

        self.repo.set_verification_status(
            "engineer", self.engineer.engineer_id,
            VerificationStatus.VERIFIED, acting_role="admin",
        )
        results_after = search_engineers(self.repo.list_engineers(), EngineerSearchParams())
        self.assertEqual(len(results_after), 1)


class TestMaterialComparison(unittest.TestCase):
    """Task 10: material comparison foundation - real data only."""

    def setUp(self):
        self.repo = ResourceRepository()

        s1 = Supplier(
            business_name="Cheap Cement Co",
            location=CHENNAI,
            materials=[
                MaterialListing(
                    material_id="m1", category=MaterialCategory.CEMENT,
                    product_name="Budget OPC", unit="bag", price=360.0,
                    availability_status=AvailabilityStatus.AVAILABLE,
                )
            ],
            rating=4.0,
        )
        s2 = Supplier(
            business_name="Premium Cement Co",
            location=CHENNAI,
            materials=[
                MaterialListing(
                    material_id="m2", category=MaterialCategory.CEMENT,
                    product_name="UltraTech OPC 53", unit="bag", price=395.0,
                    quality_evidence_source="ISI cert on file",
                    availability_status=AvailabilityStatus.AVAILABLE,
                )
            ],
            rating=4.8,
        )
        s3 = Supplier(
            business_name="Steel Only Co",
            location=CHENNAI,
            materials=[
                MaterialListing(
                    material_id="m3", category=MaterialCategory.STEEL,
                    product_name="TMT Bars", unit="ton", price=55000.0,
                )
            ],
        )

        self.s1 = self.repo.create_supplier(s1, "o1")
        self.s2 = self.repo.create_supplier(s2, "o2")
        self.s3 = self.repo.create_supplier(s3, "o3")

    def test_comparison_only_includes_matching_category(self):
        rows = build_material_comparison(
            self.repo.list_suppliers(), MaterialCategory.CEMENT
        )
        supplier_names = {r["supplier_name"] for r in rows}
        self.assertIn("Cheap Cement Co", supplier_names)
        self.assertIn("Premium Cement Co", supplier_names)
        self.assertNotIn("Steel Only Co", supplier_names)  # no cement listing

    def test_comparison_never_fabricates_price(self):
        rows = build_material_comparison(
            self.repo.list_suppliers(), MaterialCategory.CEMENT
        )
        for row in rows:
            # every price in this test data is real (supplier-provided);
            # confirm the field is sourced, not silently defaulted/guessed
            self.assertEqual(row["price_data_source"], "supplier_provided")

    def test_quality_verified_flag_requires_evidence(self):
        rows = build_material_comparison(
            self.repo.list_suppliers(), MaterialCategory.CEMENT
        )
        by_name = {r["supplier_name"]: r for r in rows}
        self.assertFalse(by_name["Cheap Cement Co"]["quality_verified"])
        self.assertTrue(by_name["Premium Cement Co"]["quality_verified"])


class TestNotFound(unittest.TestCase):
    def test_get_nonexistent_supplier_raises(self):
        repo = ResourceRepository()
        with self.assertRaises(NotFoundError):
            repo.get_supplier("does-not-exist")


# ---------------------------------------------------------------------------
# DAY 10 additions: free-text search, sorting, and pagination (Tasks 3, 9, 16)
# ---------------------------------------------------------------------------

class TestDay10TextSearch(unittest.TestCase):
    """Task 3: search by name/material/supplier/skill-holder name."""

    def setUp(self):
        self.repo = ResourceRepository()
        self.repo.create_supplier(
            Supplier(business_name="Chennai Cement Depot", location=CHENNAI,
                      materials=[MaterialListing(material_id="m1", category=MaterialCategory.CEMENT,
                                                  product_name="UltraTech PPC", unit="bag", price=380.0)]),
            acting_user_id="sup-1",
        )
        self.repo.set_verification_status("supplier", self.repo.list_suppliers()[0].supplier_id,
                                           VerificationStatus.VERIFIED, acting_role="admin")
        self.repo.create_supplier(
            Supplier(business_name="Coimbatore Steel Traders", location=COIMBATORE,
                      materials=[MaterialListing(material_id="m2", category=MaterialCategory.STEEL,
                                                  product_name="TATA Tiscon", unit="ton", price=65000.0)]),
            acting_user_id="sup-2",
        )
        self.repo.set_verification_status("supplier", self.repo.list_suppliers()[1].supplier_id,
                                           VerificationStatus.VERIFIED, acting_role="admin")

        self.repo.create_engineer(
            Engineer(full_name="Priya Raman", specialization=EngineerSpecialization.STRUCTURAL_ENGINEER,
                     location=CHENNAI, experience_years=8,
                     availability=AvailabilityRecord(status=AvailabilityStatus.AVAILABLE)),
            acting_user_id="eng-1",
        )
        self.repo.set_verification_status("engineer", self.repo.list_engineers()[0].engineer_id,
                                           VerificationStatus.VERIFIED, acting_role="admin")

    def test_search_supplier_by_business_name(self):
        params = SupplierSearchParams(query="cement depot")
        results = search_suppliers(self.repo.list_suppliers(), params)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].business_name, "Chennai Cement Depot")

    def test_search_supplier_by_product_name(self):
        """Search should also match on material product name, not just business name."""
        params = SupplierSearchParams(query="tiscon")
        results = search_suppliers(self.repo.list_suppliers(), params)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].business_name, "Coimbatore Steel Traders")

    def test_search_supplier_query_is_case_insensitive_and_no_match_returns_empty(self):
        results_upper = search_suppliers(self.repo.list_suppliers(), SupplierSearchParams(query="CEMENT"))
        self.assertEqual(len(results_upper), 1)
        results_none = search_suppliers(self.repo.list_suppliers(), SupplierSearchParams(query="nonexistent-xyz"))
        self.assertEqual(len(results_none), 0)

    def test_search_engineer_by_name(self):
        params = EngineerSearchParams(query="priya")
        results = search_engineers(self.repo.list_engineers(), params)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].full_name, "Priya Raman")


class TestDay10Sorting(unittest.TestCase):
    """Task 9: sort engineers/labour teams/suppliers by rating, experience,
    budget, team size, price, and earliest availability."""

    def setUp(self):
        self.repo = ResourceRepository()

        def make_engineer(name, rating, experience, budget_min, next_available):
            e = Engineer(full_name=name, specialization=EngineerSpecialization.CIVIL_ENGINEER,
                         location=CHENNAI, experience_years=experience, budget_min=budget_min,
                         availability=AvailabilityRecord(status=AvailabilityStatus.AVAILABLE,
                                                          next_available_date=next_available))
            e.rating = rating
            self.repo.create_engineer(e, acting_user_id=f"owner-{name}")
            self.repo.set_verification_status("engineer", e.engineer_id, VerificationStatus.VERIFIED, "admin")
            return e

        import datetime
        self.eng_a = make_engineer("Engineer A (4.8 rating, 10yr, cheap, avail Sep1)", 4.8, 10, 500,
                                    datetime.datetime(2026, 9, 1))
        self.eng_b = make_engineer("Engineer B (4.2 rating, 3yr, expensive, avail Aug20)", 4.2, 3, 2000,
                                    datetime.datetime(2026, 8, 20))
        self.eng_c = make_engineer("Engineer C (unrated, 15yr, mid, avail unknown)", None, 15, 1000, None)

    def test_sort_engineers_by_rating_descending_default_unrated_last(self):
        results = search_engineers(self.repo.list_engineers(),
                                    EngineerSearchParams(sort_by="rating", sort_descending=True))
        self.assertEqual([e.rating for e in results], [4.8, 4.2, None])

    def test_sort_engineers_by_experience_ascending(self):
        results = search_engineers(self.repo.list_engineers(),
                                    EngineerSearchParams(sort_by="experience", sort_descending=False))
        self.assertEqual([e.experience_years for e in results], [3, 10, 15])

    def test_sort_engineers_by_budget_ascending_cheapest_first(self):
        results = search_engineers(self.repo.list_engineers(),
                                    EngineerSearchParams(sort_by="budget", sort_descending=False))
        self.assertEqual([e.budget_min for e in results], [500, 1000, 2000])

    def test_sort_engineers_by_earliest_availability(self):
        results = search_engineers(self.repo.list_engineers(),
                                    EngineerSearchParams(sort_by="availability", sort_descending=False))
        # Engineer B (Aug 20) should come before Engineer A (Sep 1); the
        # engineer with an unknown next_available_date must sort LAST,
        # never first (Task 7: never imply immediate availability when
        # the date is simply unknown).
        self.assertEqual(results[0].full_name, self.eng_b.full_name)
        self.assertEqual(results[1].full_name, self.eng_a.full_name)
        self.assertEqual(results[2].full_name, self.eng_c.full_name)


class TestDay10SupplierSorting(unittest.TestCase):
    def setUp(self):
        self.repo = ResourceRepository()
        cheap = Supplier(business_name="Budget Cement", location=CHENNAI,
                          materials=[MaterialListing(material_id="m1", category=MaterialCategory.CEMENT,
                                                      product_name="Basic PPC", unit="bag", price=350.0,
                                                      availability_status=AvailabilityStatus.AVAILABLE)])
        pricey = Supplier(business_name="Premium Cement", location=CHENNAI,
                           materials=[MaterialListing(material_id="m2", category=MaterialCategory.CEMENT,
                                                       product_name="Premium PPC", unit="bag", price=420.0,
                                                       availability_status=AvailabilityStatus.AVAILABLE)])
        no_price = Supplier(business_name="Unlisted Price Cement", location=CHENNAI,
                             materials=[MaterialListing(material_id="m3", category=MaterialCategory.CEMENT,
                                                         product_name="Mystery PPC", unit="bag", price=None,
                                                         availability_status=AvailabilityStatus.AVAILABLE)])
        for s in (cheap, pricey, no_price):
            self.repo.create_supplier(s, acting_user_id=f"owner-{s.business_name}")
            self.repo.set_verification_status("supplier", s.supplier_id, VerificationStatus.VERIFIED, "admin")

    def test_sort_suppliers_by_price_ascending_unpriced_last(self):
        results = search_suppliers(self.repo.list_suppliers(),
                                    SupplierSearchParams(material_category=MaterialCategory.CEMENT,
                                                          sort_by="price", sort_descending=False))
        names = [s.business_name for s in results]
        self.assertEqual(names, ["Budget Cement", "Premium Cement", "Unlisted Price Cement"])


class TestDay10Pagination(unittest.TestCase):
    """Task 16: pagination so the client never loads the entire result set."""

    def test_paginate_basic_slicing(self):
        items = list(range(1, 48))  # 47 items
        page1 = paginate(items, limit=20, offset=0)
        self.assertEqual(page1.items, list(range(1, 21)))
        self.assertEqual(page1.total_count, 47)
        self.assertTrue(page1.has_more)

        page3 = paginate(items, limit=20, offset=40)
        self.assertEqual(page3.items, list(range(41, 48)))  # last 7 items
        self.assertFalse(page3.has_more)

    def test_paginate_empty_input(self):
        page = paginate([], limit=20, offset=0)
        self.assertEqual(page.items, [])
        self.assertEqual(page.total_count, 0)
        self.assertFalse(page.has_more)


class TestDay10AvailabilityHonesty(unittest.TestCase):
    """Task 7: availability must never be fabricated - an engineer/team
    with no availability record set should be distinguishable from one
    that is genuinely confirmed available, at the data level."""

    def test_default_availability_is_unavailable_not_available(self):
        """A newly created Engineer with no availability explicitly set
        must NOT default to AVAILABLE - that would be fabricating a
        positive availability claim with no backing data."""
        e = Engineer(full_name="No Availability Set", specialization=EngineerSpecialization.CIVIL_ENGINEER)
        self.assertEqual(e.availability.status, AvailabilityStatus.UNAVAILABLE)
        self.assertIsNone(e.availability.next_available_date)

    def test_demo_data_flag_exists_and_defaults_false(self):
        record = AvailabilityRecord(status=AvailabilityStatus.AVAILABLE)
        self.assertFalse(record.is_demo_data)
        demo_record = AvailabilityRecord(status=AvailabilityStatus.AVAILABLE, is_demo_data=True)
        self.assertTrue(demo_record.is_demo_data)


class TestDay10Authorization(unittest.TestCase):
    """Task 18: re-confirm authorization rules specifically in the
    context of Day 10's new search/sort code paths (i.e. sorting/paging
    must not bypass the verified_only default or leak private fields)."""

    def setUp(self):
        self.repo = ResourceRepository()
        s = Supplier(business_name="Unverified Supplier", contact_info="secret-phone",
                     location=CHENNAI,
                     materials=[MaterialListing(material_id="m1", category=MaterialCategory.CEMENT,
                                                 product_name="X", unit="bag", price=100.0)])
        self.repo.create_supplier(s, acting_user_id="owner-1")
        # Deliberately left at PENDING_VERIFICATION - never verified.

    def test_sorting_does_not_bypass_verified_only_default(self):
        results = search_suppliers(self.repo.list_suppliers(),
                                    SupplierSearchParams(sort_by="price", sort_descending=False))
        self.assertEqual(len(results), 0, "An unverified supplier must not appear even when sorting is requested")

    def test_public_dict_never_includes_contact_info_regardless_of_sort(self):
        from app.resources.comparison import to_public_dict
        supplier = self.repo.list_suppliers()[0]
        public_view = to_public_dict(supplier, include_private=False)
        self.assertNotIn("contact_info", public_view)



class TestDay11Requests(unittest.TestCase):
    """Task 11: request creation, validation, status changes,
    unavailable-resource handling, invalid resource IDs."""

    def setUp(self):
        self.repo = ResourceRepository()

        self.engineer = Engineer(full_name="Priya Raman", specialization=EngineerSpecialization.CIVIL_ENGINEER,
                                  location=CHENNAI, experience_years=8,
                                  availability=AvailabilityRecord(status=AvailabilityStatus.AVAILABLE))
        self.repo.create_engineer(self.engineer, acting_user_id="eng-owner")
        self.repo.set_verification_status("engineer", self.engineer.engineer_id, VerificationStatus.VERIFIED, "admin")

        self.unavailable_engineer = Engineer(full_name="Busy Engineer", specialization=EngineerSpecialization.CIVIL_ENGINEER,
                                              location=CHENNAI,
                                              availability=AvailabilityRecord(status=AvailabilityStatus.UNAVAILABLE))
        self.repo.create_engineer(self.unavailable_engineer, acting_user_id="busy-owner")

    def make_request(self, resource_id, resource_type=ResourceType.ENGINEER, requested_by="client-1"):
        req = ResourceRequest(project_id="proj-1", stage="Brickwork", resource_type=resource_type,
                               resource_id=resource_id, budget=5000, notes="Need for brickwork stage")
        return self.repo.create_request(req, acting_user_id=requested_by)

    def test_create_request_success(self):
        req = self.make_request(self.engineer.engineer_id)
        self.assertEqual(req.status, RequestStatus.PENDING)
        self.assertEqual(req.requested_by, "client-1")
        self.assertEqual(req.resource_type, ResourceType.ENGINEER)

    def test_create_request_ignores_client_supplied_status(self):
        req_in = ResourceRequest(project_id="proj-1", stage="Foundation", resource_type=ResourceType.ENGINEER,
                                  resource_id=self.engineer.engineer_id, status=RequestStatus.COMPLETED)
        req = self.repo.create_request(req_in, acting_user_id="client-1")
        self.assertEqual(req.status, RequestStatus.PENDING, "status must never be client-settable at creation")

    def test_create_request_invalid_resource_id_raises_not_found(self):
        with self.assertRaises(NotFoundError):
            self.make_request("does-not-exist")

    def test_create_request_blocked_for_unavailable_engineer(self):
        with self.assertRaises(UnavailableResourceError):
            self.make_request(self.unavailable_engineer.engineer_id)

    def test_status_flow_pending_to_accepted_to_completed(self):
        req = self.make_request(self.engineer.engineer_id)
        accepted = self.repo.update_request_status(req.request_id, RequestStatus.ACCEPTED,
                                                     acting_user_id="eng-owner", acting_role="user")
        self.assertEqual(accepted.status, RequestStatus.ACCEPTED)
        completed = self.repo.update_request_status(req.request_id, RequestStatus.COMPLETED,
                                                      acting_user_id="client-1", acting_role="user")
        self.assertEqual(completed.status, RequestStatus.COMPLETED)

    def test_status_flow_pending_to_rejected(self):
        req = self.make_request(self.engineer.engineer_id)
        rejected = self.repo.update_request_status(req.request_id, RequestStatus.REJECTED,
                                                     acting_user_id="eng-owner", acting_role="user")
        self.assertEqual(rejected.status, RequestStatus.REJECTED)

    def test_invalid_transition_rejected_to_accepted_raises(self):
        req = self.make_request(self.engineer.engineer_id)
        self.repo.update_request_status(req.request_id, RequestStatus.REJECTED, "eng-owner", "user")
        with self.assertRaises(InvalidTransitionError):
            self.repo.update_request_status(req.request_id, RequestStatus.ACCEPTED, "eng-owner", "user")

    def test_invalid_transition_pending_to_completed_raises(self):
        req = self.make_request(self.engineer.engineer_id)
        with self.assertRaises(InvalidTransitionError):
            self.repo.update_request_status(req.request_id, RequestStatus.COMPLETED, "eng-owner", "user")

    def test_only_resource_owner_can_accept(self):
        req = self.make_request(self.engineer.engineer_id)
        with self.assertRaises(AuthorizationError):
            self.repo.update_request_status(req.request_id, RequestStatus.ACCEPTED, "random-user", "user")

    def test_requester_cannot_accept_own_request(self):
        req = self.make_request(self.engineer.engineer_id)
        with self.assertRaises(AuthorizationError):
            self.repo.update_request_status(req.request_id, RequestStatus.ACCEPTED, "client-1", "user")

    def test_admin_can_accept_on_behalf(self):
        req = self.make_request(self.engineer.engineer_id)
        accepted = self.repo.update_request_status(req.request_id, RequestStatus.ACCEPTED, "platform-admin", "admin")
        self.assertEqual(accepted.status, RequestStatus.ACCEPTED)

    def test_only_party_can_mark_completed(self):
        req = self.make_request(self.engineer.engineer_id)
        self.repo.update_request_status(req.request_id, RequestStatus.ACCEPTED, "eng-owner", "user")
        with self.assertRaises(AuthorizationError):
            self.repo.update_request_status(req.request_id, RequestStatus.COMPLETED, "unrelated-user", "user")

    def test_get_nonexistent_request_raises(self):
        with self.assertRaises(NotFoundError):
            self.repo.get_request("nope")

    def test_list_requests_for_project(self):
        self.make_request(self.engineer.engineer_id)
        other_engineer = Engineer(full_name="Other Eng", specialization=EngineerSpecialization.CIVIL_ENGINEER,
                                   availability=AvailabilityRecord(status=AvailabilityStatus.AVAILABLE))
        self.repo.create_engineer(other_engineer, acting_user_id="other-owner")
        req2 = ResourceRequest(project_id="proj-2", stage="Roofing", resource_type=ResourceType.ENGINEER,
                                resource_id=other_engineer.engineer_id)
        self.repo.create_request(req2, acting_user_id="client-2")

        proj1_requests = self.repo.list_requests_for_project("proj-1")
        self.assertEqual(len(proj1_requests), 1)
        self.assertEqual(proj1_requests[0].project_id, "proj-1")

    def test_list_requests_for_resource_owner(self):
        self.make_request(self.engineer.engineer_id)
        owner_requests = self.repo.list_requests_for_resource_owner("eng-owner")
        self.assertEqual(len(owner_requests), 1)
        unrelated = self.repo.list_requests_for_resource_owner("someone-else")
        self.assertEqual(len(unrelated), 0)

    def test_supplier_request_blocked_when_all_materials_unavailable(self):
        supplier = Supplier(business_name="Out Of Stock Co", location=CHENNAI,
                             materials=[MaterialListing(material_id="m1", category=MaterialCategory.CEMENT,
                                                          product_name="X", unit="bag",
                                                          availability_status=AvailabilityStatus.UNAVAILABLE)])
        self.repo.create_supplier(supplier, acting_user_id="sup-owner")
        with self.assertRaises(UnavailableResourceError):
            self.make_request(supplier.supplier_id, resource_type=ResourceType.SUPPLIER)

    def test_supplier_request_allowed_when_some_materials_available(self):
        supplier = Supplier(business_name="Mixed Stock Co", location=CHENNAI,
                             materials=[
                                 MaterialListing(material_id="m1", category=MaterialCategory.CEMENT, product_name="X",
                                                  unit="bag", availability_status=AvailabilityStatus.UNAVAILABLE),
                                 MaterialListing(material_id="m2", category=MaterialCategory.STEEL, product_name="Y",
                                                  unit="ton", availability_status=AvailabilityStatus.AVAILABLE),
                             ])
        self.repo.create_supplier(supplier, acting_user_id="sup-owner")
        req = self.make_request(supplier.supplier_id, resource_type=ResourceType.SUPPLIER)
        self.assertEqual(req.status, RequestStatus.PENDING)



class TestDay13QualityFilter(unittest.TestCase):
    """Day 13 Task 1: filter suppliers by quality/grade (evidence-backed only)."""

    def setUp(self):
        self.repo = ResourceRepository()
        verified_quality = Supplier(business_name="Verified Quality Co", location=CHENNAI,
                                     materials=[MaterialListing(material_id="m1", category=MaterialCategory.CEMENT,
                                                                  product_name="X", unit="bag", price=380.0,
                                                                  quality_notes="ISI certified",
                                                                  quality_evidence_source="ISI certificate scan")])
        no_evidence = Supplier(business_name="Unverified Quality Co", location=CHENNAI,
                                materials=[MaterialListing(material_id="m2", category=MaterialCategory.CEMENT,
                                                             product_name="Y", unit="bag", price=390.0,
                                                             quality_notes="good quality", quality_evidence_source=None)])
        for s in (verified_quality, no_evidence):
            self.repo.create_supplier(s, acting_user_id=f"owner-{s.business_name}")
            self.repo.set_verification_status("supplier", s.supplier_id, VerificationStatus.VERIFIED, "admin")

    def test_quality_verified_only_excludes_unsupported_claims(self):
        results = search_suppliers(self.repo.list_suppliers(),
                                    SupplierSearchParams(quality_verified_only=True))
        names = [s.business_name for s in results]
        self.assertEqual(names, ["Verified Quality Co"])

    def test_quality_filter_off_by_default_returns_both(self):
        results = search_suppliers(self.repo.list_suppliers(), SupplierSearchParams())
        self.assertEqual(len(results), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)

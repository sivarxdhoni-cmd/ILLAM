"""
ILLAM Backend - Resource Discovery Foundation
app/resources/repository.py

In-memory repository standing in for the real database layer during
this sandbox's testing (no network access here to install SQLAlchemy /
run PostgreSQL). Enforces the Task 12 security rules at the same layer
where the real DB-backed repository will enforce them later, so the
authorization LOGIC is genuinely tested now, even though the storage
backend will change.

Task 4 (CRUD) + Task 8 (verification) + Task 12 (security) live here.
"""

from __future__ import annotations

from typing import Dict, Optional

from .models import (
    Engineer,
    LabourTeam,
    Supplier,
    VerificationStatus,
    ResourceRequest,
    ResourceType,
    RequestStatus,
    VALID_REQUEST_TRANSITIONS,
    AvailabilityStatus,
    now,
)


class AuthorizationError(Exception):
    """Raised when a caller attempts an action they are not permitted to do."""


class NotFoundError(Exception):
    """Raised when a requested resource does not exist."""


class UnavailableResourceError(Exception):
    """Day 11 Task 8: raised when a request targets a clearly unavailable resource."""


class InvalidTransitionError(Exception):
    """Day 11 Task 4: raised on an illegal request status transition."""


class ResourceRepository:
    """
    A single repository handling Suppliers, Engineers, and Labour Teams.

    Ownership rule (Task 12): a resource can only be updated by the
    `owner_user_id` that created it, OR by a caller with the 'admin' role.

    Verification rule (Task 8 + 12): verification_status can ONLY be
    changed via `set_verification_status`, and ONLY by a caller with the
    'admin' role - never via the normal update() path, and never by the
    resource owner themselves.
    """

    def __init__(self):
        self._suppliers: Dict[str, Supplier] = {}
        self._engineers: Dict[str, Engineer] = {}
        self._labour_teams: Dict[str, LabourTeam] = {}
        self._requests: Dict[str, ResourceRequest] = {}

    # ------------------------------------------------------------------
    # Suppliers
    # ------------------------------------------------------------------

    def create_supplier(self, supplier: Supplier, acting_user_id: str) -> Supplier:
        supplier.owner_user_id = acting_user_id
        # Never allow a create call to set verification_status directly to
        # anything other than the default pending state (Task 8).
        supplier.verification_status = VerificationStatus.PENDING_VERIFICATION
        self._suppliers[supplier.supplier_id] = supplier
        return supplier

    def get_supplier(self, supplier_id: str) -> Supplier:
        supplier = self._suppliers.get(supplier_id)
        if supplier is None:
            raise NotFoundError(f"Supplier {supplier_id} not found")
        return supplier

    def list_suppliers(self) -> list:
        return list(self._suppliers.values())

    def update_supplier(
        self, supplier_id: str, updates: dict, acting_user_id: str, acting_role: str = "user"
    ) -> Supplier:
        supplier = self.get_supplier(supplier_id)
        self._enforce_ownership(supplier.owner_user_id, acting_user_id, acting_role)

        # Verification status is explicitly blocked from this path.
        updates = {k: v for k, v in updates.items() if k != "verification_status"}
        for key, value in updates.items():
            if hasattr(supplier, key):
                setattr(supplier, key, value)

        from .models import now
        supplier.updated_at = now()
        return supplier

    # ------------------------------------------------------------------
    # Engineers
    # ------------------------------------------------------------------

    def create_engineer(self, engineer: Engineer, acting_user_id: str) -> Engineer:
        engineer.owner_user_id = acting_user_id
        engineer.verification_status = VerificationStatus.PENDING_VERIFICATION
        self._engineers[engineer.engineer_id] = engineer
        return engineer

    def get_engineer(self, engineer_id: str) -> Engineer:
        engineer = self._engineers.get(engineer_id)
        if engineer is None:
            raise NotFoundError(f"Engineer {engineer_id} not found")
        return engineer

    def list_engineers(self) -> list:
        return list(self._engineers.values())

    def update_engineer(
        self, engineer_id: str, updates: dict, acting_user_id: str, acting_role: str = "user"
    ) -> Engineer:
        engineer = self.get_engineer(engineer_id)
        self._enforce_ownership(engineer.owner_user_id, acting_user_id, acting_role)

        updates = {k: v for k, v in updates.items() if k != "verification_status"}
        for key, value in updates.items():
            if hasattr(engineer, key):
                setattr(engineer, key, value)

        from .models import now
        engineer.updated_at = now()
        return engineer

    # ------------------------------------------------------------------
    # Labour Teams
    # ------------------------------------------------------------------

    def create_labour_team(self, team: LabourTeam, acting_user_id: str) -> LabourTeam:
        team.owner_user_id = acting_user_id
        team.verification_status = VerificationStatus.PENDING_VERIFICATION
        self._labour_teams[team.team_id] = team
        return team

    def get_labour_team(self, team_id: str) -> LabourTeam:
        team = self._labour_teams.get(team_id)
        if team is None:
            raise NotFoundError(f"Labour team {team_id} not found")
        return team

    def list_labour_teams(self) -> list:
        return list(self._labour_teams.values())

    def update_labour_team(
        self, team_id: str, updates: dict, acting_user_id: str, acting_role: str = "user"
    ) -> LabourTeam:
        team = self.get_labour_team(team_id)
        self._enforce_ownership(team.owner_user_id, acting_user_id, acting_role)

        updates = {k: v for k, v in updates.items() if k != "verification_status"}
        for key, value in updates.items():
            if hasattr(team, key):
                setattr(team, key, value)

        from .models import now
        team.updated_at = now()
        return team

    # ------------------------------------------------------------------
    # Verification (Task 8) - admin-only, separate from update()
    # ------------------------------------------------------------------

    def set_verification_status(
        self,
        resource_type: str,
        resource_id: str,
        new_status: VerificationStatus,
        acting_role: str,
    ):
        if acting_role != "admin":
            raise AuthorizationError(
                "Only an authorized admin may change verification status."
            )

        getters = {
            "supplier": self.get_supplier,
            "engineer": self.get_engineer,
            "labour_team": self.get_labour_team,
        }
        if resource_type not in getters:
            raise ValueError(f"Unknown resource_type: {resource_type}")

        resource = getters[resource_type](resource_id)
        resource.verification_status = new_status

        from .models import now
        resource.updated_at = now()
        return resource

    # ------------------------------------------------------------------
    # Day 11 - Resource Requests
    # ------------------------------------------------------------------

    def _get_resource_getter(self, resource_type: ResourceType):
        getters = {
            ResourceType.ENGINEER: self.get_engineer,
            ResourceType.LABOUR_TEAM: self.get_labour_team,
            ResourceType.SUPPLIER: self.get_supplier,
        }
        return getters[resource_type]

    def _is_clearly_unavailable(self, resource_type: ResourceType, resource) -> bool:
        """Task 8/9: block requesting a resource that is CLEARLY unavailable,
        without fabricating a block where the data doesn't support one.
        Deliberately conservative: only the unambiguous UNAVAILABLE state
        blocks a request - BOOKED may still be requestable for a later
        date range, which this task didn't ask us to resolve. Suppliers
        don't carry one top-level availability field (Day 9 models it
        per-material), so a supplier is blocked only if EVERY listed
        material is Unavailable.
        """
        if resource_type in (ResourceType.ENGINEER, ResourceType.LABOUR_TEAM):
            return resource.availability.status == AvailabilityStatus.UNAVAILABLE
        if resource_type == ResourceType.SUPPLIER:
            if not resource.materials:
                return False  # no data either way - don't fabricate a block
            return all(m.availability_status == AvailabilityStatus.UNAVAILABLE for m in resource.materials)
        return False

    def create_request(self, req: ResourceRequest, acting_user_id: str) -> ResourceRequest:
        req.requested_by = acting_user_id
        req.status = RequestStatus.PENDING  # never settable by the caller

        resource = self._get_resource_getter(req.resource_type)(req.resource_id)  # raises NotFoundError

        if self._is_clearly_unavailable(req.resource_type, resource):
            raise UnavailableResourceError(
                f"{req.resource_type.value} {req.resource_id} is not currently available for requests."
            )

        self._requests[req.request_id] = req
        return req

    def get_request(self, request_id: str) -> ResourceRequest:
        req = self._requests.get(request_id)
        if req is None:
            raise NotFoundError(f"Request {request_id} not found")
        return req

    def list_requests_for_project(self, project_id: str) -> list:
        return [r for r in self._requests.values() if r.project_id == project_id]

    def list_requests_for_resource_owner(self, owner_user_id: str) -> list:
        """Requests directed AT resources this user owns (e.g. an Engineer
        viewing incoming requests)."""
        result = []
        for r in self._requests.values():
            try:
                resource = self._get_resource_getter(r.resource_type)(r.resource_id)
            except NotFoundError:
                continue
            if resource.owner_user_id == owner_user_id:
                result.append(r)
        return result

    def update_request_status(
        self, request_id: str, new_status: RequestStatus, acting_user_id: str, acting_role: str = "user"
    ) -> ResourceRequest:
        req = self.get_request(request_id)

        if new_status not in VALID_REQUEST_TRANSITIONS.get(req.status, set()):
            raise InvalidTransitionError(
                f"Cannot move a request from {req.status.value} to {new_status.value}."
            )

        resource = self._get_resource_getter(req.resource_type)(req.resource_id)
        resource_owner_id = resource.owner_user_id

        if new_status in (RequestStatus.ACCEPTED, RequestStatus.REJECTED):
            if acting_role != "admin" and acting_user_id != resource_owner_id:
                raise AuthorizationError("Only the requested resource's owner may accept or reject a request.")
        elif new_status == RequestStatus.COMPLETED:
            if acting_role != "admin" and acting_user_id not in (resource_owner_id, req.requested_by):
                raise AuthorizationError("Only a party to this request may mark it completed.")

        req.status = new_status
        req.updated_at = now()
        return req

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _enforce_ownership(owner_user_id: str, acting_user_id: str, acting_role: str):
        if acting_role == "admin":
            return
        if acting_user_id != owner_user_id:
            raise AuthorizationError(
                "You are not authorized to modify another user's resource."
            )

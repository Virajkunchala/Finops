"""Organization and membership endpoints with server-side tenant checks."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finpilot.database import get_db
from finpilot.dependencies import (
    AuthContext,
    get_auth_context,
    get_organization_membership,
    require_csrf,
    require_member_manager,
)
from finpilot.models import FinancialRecord, Membership, Organization, User
from finpilot.schemas import (
    AddMemberRequest,
    ChangeRoleRequest,
    MemberResponse,
    MembershipResponse,
    MembershipRole,
    OrganizationCreateRequest,
    OrganizationResponse,
    OrganizationUpdateRequest,
)
from finpilot.services.auth import membership_response_rows

router = APIRouter(prefix="/api/v1/organizations", tags=["organizations"])


@router.get("", response_model=list[MembershipResponse])
def list_organizations(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[MembershipResponse]:
    """List only workspaces the authenticated user belongs to."""

    return [
        MembershipResponse(
            organization=OrganizationResponse.model_validate(organization),
            role=MembershipRole(membership.role),
        )
        for organization, membership in membership_response_rows(db, auth.user.id)
    ]


@router.post("", response_model=MembershipResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreateRequest,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> MembershipResponse:
    """Create a workspace and make the caller its owner."""

    organization = Organization(
        name=payload.name.strip(),
        industry=payload.industry.strip() if payload.industry else None,
        financial_year_start_month=payload.financial_year_start_month,
        currency=payload.currency,
        gstin=payload.gstin.strip().upper() if payload.gstin else None,
    )
    db.add(organization)
    db.flush()
    membership = Membership(
        organization_id=organization.id,
        user_id=auth.user.id,
        role=MembershipRole.OWNER.value,
    )
    db.add(membership)
    db.commit()
    db.refresh(organization)
    return MembershipResponse(
        organization=OrganizationResponse.model_validate(organization),
        role=MembershipRole.OWNER,
    )


@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    """Read a workspace only after confirming the caller's membership."""

    organization, _ = get_organization_membership(organization_id, auth, db)
    return OrganizationResponse.model_validate(organization)


@router.patch("/{organization_id}", response_model=OrganizationResponse)
def update_organization(
    organization_id: UUID,
    payload: OrganizationUpdateRequest,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    """Update workspace profile fields for its owner or admin."""

    organization, membership = get_organization_membership(organization_id, auth, db)
    require_member_manager(membership.role)
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("currency") not in (None, organization.currency):
        has_financial_records = db.scalar(
            select(FinancialRecord.id)
            .where(FinancialRecord.organization_id == organization_id)
            .limit(1)
        )
        if has_financial_records is not None:
            raise HTTPException(
                status_code=409,
                detail="Workspace currency cannot change after financial records are imported",
            )
    if "name" in changes and changes["name"] is not None:
        changes["name"] = changes["name"].strip()
    for key, value in changes.items():
        setattr(organization, key, value)
    db.commit()
    db.refresh(organization)
    return OrganizationResponse.model_validate(organization)


@router.get("/{organization_id}/members", response_model=list[MemberResponse])
def list_members(
    organization_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[MemberResponse]:
    """List members of a workspace after membership authorization."""

    get_organization_membership(organization_id, auth, db)
    rows = db.execute(
        select(User, Membership)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.organization_id == organization_id)
        .order_by(User.email)
    ).all()
    return [
        MemberResponse(
            user_id=user.id,
            email=user.email,
            role=MembershipRole(membership.role),
            joined_at=membership.created_at,
        )
        for user, membership in rows
    ]


@router.post(
    "/{organization_id}/members",
    response_model=MemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_existing_user(
    organization_id: UUID,
    payload: AddMemberRequest,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> MemberResponse:
    """Add a registered account to a workspace with a restricted role."""

    _, actor_membership = get_organization_membership(organization_id, auth, db)
    require_member_manager(actor_membership.role)
    if actor_membership.role == "admin" and payload.role.value == "admin":
        raise HTTPException(status_code=403, detail="Only an owner can assign the admin role")

    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None:
        raise HTTPException(status_code=404, detail="Registered user not found")

    membership = Membership(
        organization_id=organization_id,
        user_id=user.id,
        role=payload.role.value,
    )
    db.add(membership)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="User is already a member") from exc
    db.refresh(membership)
    return MemberResponse(
        user_id=user.id,
        email=user.email,
        role=MembershipRole(membership.role),
        joined_at=membership.created_at,
    )


@router.patch("/{organization_id}/members/{user_id}", response_model=MemberResponse)
def change_member_role(
    organization_id: UUID,
    user_id: UUID,
    payload: ChangeRoleRequest,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> MemberResponse:
    """Change a member role subject to the role hierarchy."""

    _, actor_membership = get_organization_membership(organization_id, auth, db)
    target = db.scalar(
        select(Membership).where(
            Membership.organization_id == organization_id,
            Membership.user_id == user_id,
        )
    )
    if target is None:
        raise HTTPException(status_code=404, detail="Member not found")
    require_member_manager(actor_membership.role, target.role)
    if actor_membership.role == "admin" and payload.role.value == "admin":
        raise HTTPException(status_code=403, detail="Only an owner can assign the admin role")

    target.role = payload.role.value
    db.commit()
    member = db.get(User, target.user_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found")
    return MemberResponse(
        user_id=member.id,
        email=member.email,
        role=MembershipRole(target.role),
        joined_at=target.created_at,
    )


@router.delete("/{organization_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    organization_id: UUID,
    user_id: UUID,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> None:
    """Remove a non-owner member from a workspace."""

    _, actor_membership = get_organization_membership(organization_id, auth, db)
    target = db.scalar(
        select(Membership).where(
            Membership.organization_id == organization_id,
            Membership.user_id == user_id,
        )
    )
    if target is None:
        raise HTTPException(status_code=404, detail="Member not found")
    require_member_manager(actor_membership.role, target.role)
    if target.role == "owner":
        raise HTTPException(status_code=400, detail="The owner cannot be removed")
    db.delete(target)
    db.commit()

"""Create the dedicated procurement agent identity.

Required environment:
  AGENTS_SERVICE_PASSWORD (16+ characters)
  AGENTS_SERVICE_COMPANY_IDS (comma-separated company UUIDs)
"""

import os

from sqlalchemy import select

from app.db import SessionLocal
from app.models import User
from app.procurement.models import Company, CompanyMembership
from app.security import hash_password

SERVICE_EMAIL = "agents-service@nova.local"


def main() -> None:
    password = os.getenv("AGENTS_SERVICE_PASSWORD", "")
    company_ids = [
        value.strip()
        for value in os.getenv("AGENTS_SERVICE_COMPANY_IDS", "").split(",")
        if value.strip()
    ]
    # Agent provisioning is optional during first-time setup. Never prevent
    # the API from starting merely because no approved company exists yet.
    if len(password) < 16 or len(password.encode("utf-8")) > 72:
        print("Agent service seed skipped: AGENTS_SERVICE_PASSWORD is not configured safely.")
        return
    if not company_ids:
        print("Agent service seed skipped: no company IDs are configured yet.")
        return

    db = SessionLocal()
    try:
        companies = list(
            db.scalars(select(Company).where(
                Company.id.in_(company_ids),
                Company.is_active.is_(True),
            )).all()
        )
        found_ids = {company.id for company in companies}
        missing = sorted(set(company_ids) - found_ids)
        if missing:
            print(
                "Agent service seed skipped: configured company IDs are not "
                "active in this database. No memberships were changed."
            )
            return

        user = db.scalar(select(User).where(User.email == SERVICE_EMAIL))
        if user is None:
            user = User(
                phone="NOVA-SVC-AGENT",
                email=SERVICE_EMAIL,
                email_verified=True,
                full_name="NOVA Procurement Agents",
                hashed_password=hash_password(password),
                role="service",
            )
            db.add(user)
            db.flush()
        elif user.role != "service":
            raise SystemExit(
                f"{SERVICE_EMAIL} already exists with role {user.role!r}; refusing to change another account."
            )
        else:
            user.email_verified = True
            user.hashed_password = hash_password(password)

        for old_membership in db.scalars(
            select(CompanyMembership).where(CompanyMembership.user_id == user.id)
        ).all():
            if old_membership.company_id not in found_ids:
                old_membership.is_active = False

        for company in companies:
            membership = db.scalar(select(CompanyMembership).where(
                CompanyMembership.company_id == company.id,
                CompanyMembership.user_id == user.id,
            ))
            if membership is None:
                db.add(CompanyMembership(
                    company_id=company.id,
                    user_id=user.id,
                    role="procurement_user",
                    can_approve_awards=False,
                    is_active=True,
                ))
            else:
                membership.role = "procurement_user"
                membership.can_approve_awards = False
                membership.is_active = True

        db.commit()
        print(f"Service account ready: {SERVICE_EMAIL} (user_id={user.id})")
        print(f"Active company memberships: {len(companies)}")
        print("Next: POST /auth/service-token, then POST /tokens to create an API key.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()

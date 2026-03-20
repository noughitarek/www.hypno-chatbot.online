"""
Auth CLI commands.
Usage:
  flask auth seed-roles        — bootstrap default roles & permissions
  flask auth create-admin      — create a superuser interactively
  flask auth verify-user <email> — manually verify an email address
"""
import click
from flask.cli import with_appcontext


@click.group("auth")
def cli_group():
    """Auth module management commands."""


@cli_group.command("seed-roles")
@with_appcontext
def seed_roles():
    """Bootstrap default roles and permissions (idempotent)."""
    from app.modules.auth.services.auth_service import seed_roles as _seed
    _seed()
    click.secho("✓ Roles and permissions seeded.", fg="green")


@cli_group.command("create-admin")
@with_appcontext
def create_admin():
    """Interactively create an admin user."""
    from app.modules.auth.services.auth_service import register, get_user_by_email
    from app.modules.auth.models.role import Role
    from app.extensions import db

    email = click.prompt("Admin email")
    password = click.prompt("Password", hide_input=True, confirmation_prompt=True)

    if get_user_by_email(email):
        click.secho(f"User {email} already exists.", fg="yellow")
        return

    user = register(email=email, password=password)
    # Force-verify and assign admin role
    user.is_verified = True
    admin_role = Role.query.filter_by(name="admin").first()
    if admin_role:
        user.add_role(admin_role)
    db.session.commit()
    click.secho(f"✓ Admin user {email} created.", fg="green")


@cli_group.command("verify-user")
@click.argument("email")
@with_appcontext
def verify_user(email: str):
    """Manually mark an email address as verified."""
    from app.modules.auth.services.auth_service import get_user_by_email
    from app.extensions import db

    user = get_user_by_email(email)
    if not user:
        click.secho(f"No user found for {email}.", fg="red")
        return
    user.is_verified = True
    user.verification_token = None
    db.session.commit()
    click.secho(f"✓ {email} is now verified.", fg="green")

@cli_group.command("grant-system-permissions")
@click.option("--dry-run", is_flag=True, help="Preview changes without committing.")
@with_appcontext
def grant_system_permissions(dry_run: bool):
    """Grant all permissions to every role held by users created by 'system'."""
    from app.modules.auth.models.user import User
    from app.modules.auth.models.role import Permission
    from app.extensions import db

    users = User.query.filter_by(created_by="system", is_deleted=False).all()
    if not users:
        click.secho("No users found with created_by='system'.", fg="yellow")
        return

    all_permissions = Permission.query.filter_by(is_deleted=False).all()
    if not all_permissions:
        click.secho("No permissions found. Run `flask auth seed-roles` first.", fg="red")
        return

    # Collect unique roles across all matching users
    roles_to_update = {role for user in users for role in user.roles if not role.is_deleted}
    if not roles_to_update:
        click.secho("Matching users have no roles assigned.", fg="yellow")
        return

    for role in roles_to_update:
        missing = [p for p in all_permissions if p not in role.permissions]
        if not missing:
            click.echo(f"  skip  {role.name} (already has all permissions)")
            continue
        click.echo(f"  {'[dry-run] ' if dry_run else ''}grant  {len(missing)} permission(s) → {role.name}")
        if not dry_run:
            for perm in missing:
                role.grant(perm)

    if not dry_run:
        db.session.commit()
        click.secho(f"✓ Done — {len(roles_to_update)} role(s) updated.", fg="green")
    else:
        click.secho(f"[dry-run] No changes written.", fg="cyan")
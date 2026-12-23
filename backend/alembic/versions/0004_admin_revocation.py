"""Revoke sessions on account transitions, including direct SQL updates."""

from alembic import op

revision = "0004_admin_revocation"
down_revision = "0003_product_revision"
branch_labels = None
depends_on = None


def upgrade():
    dialect = op.get_context().dialect.name
    if dialect == "sqlite":
        op.execute("""
            CREATE TRIGGER revoke_admin_session AFTER UPDATE OF role, is_active ON users
            WHEN OLD.role <> NEW.role OR OLD.is_active <> NEW.is_active
            BEGIN
                UPDATE admin_access SET token_digest = NULL WHERE user_id = NEW.id;
            END
        """)
        op.execute("""
            CREATE TRIGGER fresh_admin_grant AFTER INSERT ON admin_access
            WHEN NEW.token_digest IS NOT NULL
            BEGIN
                UPDATE admin_access SET token_digest = NULL WHERE user_id = NEW.user_id;
            END
        """)
        return
    if dialect != "postgresql":
        raise RuntimeError("Unsupported administrator session database")

    # The trigger must update the table in the user's own schema regardless
    # of the writer's search_path, including in isolated test schemas.
    op.execute("""
        CREATE FUNCTION revoke_admin_session() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            EXECUTE 'UPDATE ' || quote_ident(TG_TABLE_SCHEMA) ||
                    '.admin_access SET token_digest = NULL WHERE user_id = $1' USING NEW.id;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER revoke_admin_session AFTER UPDATE OF role, is_active ON users
        FOR EACH ROW WHEN (OLD.role <> NEW.role OR OLD.is_active <> NEW.is_active)
        EXECUTE FUNCTION revoke_admin_session()
    """)
    op.execute("""
        CREATE FUNCTION fresh_admin_grant() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            NEW.token_digest = NULL;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER fresh_admin_grant BEFORE INSERT ON admin_access
        FOR EACH ROW EXECUTE FUNCTION fresh_admin_grant()
    """)


def downgrade():
    raise RuntimeError("Forward-only: preserve administrator session revocation.")

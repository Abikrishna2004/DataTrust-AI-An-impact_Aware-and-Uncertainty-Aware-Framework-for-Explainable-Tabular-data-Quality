import os
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def test_alembic_migrations_up_and_down(tmp_path: pytest.TempPathFactory) -> None:
    """Verify Alembic migrations can upgrade to head and downgrade to base."""
    db_file = tmp_path / "test_migration.db"  # type: ignore[operator]
    sqlite_url = f"sqlite:///{db_file}"

    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    ini_path = os.path.join(backend_dir, "alembic.ini")

    alembic_cfg = Config(ini_path)
    alembic_cfg.set_main_option("sqlalchemy.url", sqlite_url)

    engine = create_engine(sqlite_url)

    expected_tables = {
        "users",
        "datasets",
        "dataset_versions",
        "dataset_columns",
        "quality_rules",
        "quality_profiles",
        "quality_analyses",
        "analysis_rule_results",
        "quality_issues",
        "duplicate_clusters",
        "repair_recommendations",
        "repair_batches",
        "repair_executions",
        "repair_cell_modifications",
        "repair_approvals",
        "downstream_models",
        "audit_logs",
    }

    # 1. Run upgrade to head using direct connection
    with engine.connect() as connection:
        alembic_cfg.attributes["connection"] = connection
        command.upgrade(alembic_cfg, "head")

    inspector = inspect(engine)
    tables = inspector.get_table_names()
    assert expected_tables.issubset(set(tables)), f"Missing tables: {expected_tables - set(tables)}"

    # 2. Run downgrade to base
    with engine.connect() as connection:
        alembic_cfg.attributes["connection"] = connection
        command.downgrade(alembic_cfg, "base")

    inspector_after_down = inspect(engine)
    remaining_tables = set(inspector_after_down.get_table_names()) - {"alembic_version"}
    assert len(remaining_tables) == 0, f"Tables remained after downgrade: {remaining_tables}"

    # 3. Upgrade back to head to verify idempotency
    with engine.connect() as connection:
        alembic_cfg.attributes["connection"] = connection
        command.upgrade(alembic_cfg, "head")

    inspector_reup = inspect(engine)
    assert expected_tables.issubset(set(inspector_reup.get_table_names()))
    engine.dispose()

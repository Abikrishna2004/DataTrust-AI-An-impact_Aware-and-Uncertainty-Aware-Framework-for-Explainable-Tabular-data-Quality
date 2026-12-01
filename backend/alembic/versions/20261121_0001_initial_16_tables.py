"""Initial migration for all 16 Data Trust tables.

Revision ID: 20261121_0001
Revises: None
Create Date: 2026-11-21 12:54:00

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261121_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Portable types
json_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")
uuid_type = postgresql.UUID(as_uuid=True).with_variant(sa.Uuid(as_uuid=True), "sqlite")


def upgrade() -> None:
    # 1. datasets
    op.create_table(
        "datasets",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("domain", sa.String(100), nullable=True),
        sa.Column("storage_uri", sa.String(1024), nullable=False),
        sa.Column("format", sa.String(50), nullable=False, server_default="csv"),
        sa.Column("metadata", json_type, nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_datasets_name", "datasets", ["name"])
    op.create_index("ix_datasets_domain", "datasets", ["domain"])
    op.create_index("ix_datasets_is_deleted", "datasets", ["is_deleted"])

    # 2. dataset_versions
    op.create_table(
        "dataset_versions",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("dataset_id", uuid_type, sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("parent_version_id", uuid_type, sa.ForeignKey("dataset_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("storage_uri", sa.String(1024), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("column_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("checksum_sha256", sa.String(64), nullable=False),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("dataset_id", "version_number", name="uq_dataset_version_number"),
        sa.CheckConstraint("parent_version_id != id", name="ck_dataset_version_no_self_parent"),
    )
    op.create_index("ix_dataset_versions_dataset_id", "dataset_versions", ["dataset_id"])
    op.create_index("ix_dataset_versions_parent_version_id", "dataset_versions", ["parent_version_id"])
    op.create_index("ix_dataset_versions_dataset_version", "dataset_versions", ["dataset_id", "version_number"])

    # 3. dataset_columns
    op.create_table(
        "dataset_columns",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("dataset_version_id", uuid_type, sa.ForeignKey("dataset_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("column_name", sa.String(255), nullable=False),
        sa.Column("ordinal_position", sa.Integer(), nullable=False),
        sa.Column("data_type", sa.String(100), nullable=False),
        sa.Column("semantic_type", sa.String(100), nullable=True),
        sa.Column("is_nullable", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("profile_summary", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("dataset_version_id", "column_name", name="uq_version_column_name"),
    )
    op.create_index("ix_dataset_columns_dataset_version_id", "dataset_columns", ["dataset_version_id"])

    # 4. quality_rules
    op.create_table(
        "quality_rules",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("rule_type", sa.String(100), nullable=False),
        sa.Column("dimension", sa.String(50), nullable=False),
        sa.Column("severity", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("parameters", json_type, nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_quality_rules_rule_type", "quality_rules", ["rule_type"])
    op.create_index("ix_quality_rules_dimension", "quality_rules", ["dimension"])

    # 5. quality_profiles
    op.create_table(
        "quality_profiles",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("dataset_version_id", uuid_type, sa.ForeignKey("dataset_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("profile_data", json_type, nullable=False),
        sa.Column("summary_stats", json_type, nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_quality_profiles_dataset_version_id", "quality_profiles", ["dataset_version_id"])

    # 6. quality_analyses
    op.create_table(
        "quality_analyses",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("dataset_version_id", uuid_type, sa.ForeignKey("dataset_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("trust_score", sa.Float(), nullable=True),
        sa.Column("score_breakdown", json_type, nullable=True),
        sa.Column("config", json_type, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_quality_analyses_dataset_version_id", "quality_analyses", ["dataset_version_id"])
    op.create_index("ix_quality_analyses_status", "quality_analyses", ["status"])
    op.create_index("ix_quality_analyses_version_status", "quality_analyses", ["dataset_version_id", "status"])

    # 7. analysis_rule_results
    op.create_table(
        "analysis_rule_results",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("quality_analysis_id", uuid_type, sa.ForeignKey("quality_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quality_rule_id", uuid_type, sa.ForeignKey("quality_rules.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("violation_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metric_value", sa.Float(), nullable=True),
        sa.Column("execution_time_ms", sa.Float(), nullable=True),
        sa.Column("details", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_analysis_rule_results_analysis_id", "analysis_rule_results", ["quality_analysis_id"])

    # 8. quality_issues
    op.create_table(
        "quality_issues",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("quality_analysis_id", uuid_type, sa.ForeignKey("quality_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rule_result_id", uuid_type, sa.ForeignKey("analysis_rule_results.id", ondelete="SET NULL"), nullable=True),
        sa.Column("issue_unit", sa.String(50), nullable=False, server_default="cell"),
        sa.Column("issue_type", sa.String(100), nullable=False),
        sa.Column("column_name", sa.String(255), nullable=True),
        sa.Column("row_index", sa.Integer(), nullable=True),
        sa.Column("column_index", sa.Integer(), nullable=True),
        sa.Column("severity", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("impact_score", sa.Float(), nullable=True),
        sa.Column("evidence", json_type, nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="detected"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_quality_issues_analysis_id", "quality_issues", ["quality_analysis_id"])
    op.create_index("ix_quality_issues_issue_type", "quality_issues", ["issue_type"])
    op.create_index("ix_quality_issues_status", "quality_issues", ["status"])
    op.create_index("ix_quality_issues_analysis_status", "quality_issues", ["quality_analysis_id", "status"])
    op.create_index("ix_quality_issues_analysis_impact", "quality_issues", ["quality_analysis_id", "impact_score"])

    # 9. duplicate_clusters
    op.create_table(
        "duplicate_clusters",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("quality_analysis_id", uuid_type, sa.ForeignKey("quality_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cluster_label", sa.String(100), nullable=False),
        sa.Column("record_indices", json_type, nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="unresolved"),
        sa.Column("evidence", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_duplicate_clusters_analysis_id", "duplicate_clusters", ["quality_analysis_id"])

    # 10. repair_recommendations
    op.create_table(
        "repair_recommendations",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("quality_issue_id", uuid_type, sa.ForeignKey("quality_issues.id", ondelete="CASCADE"), nullable=False),
        sa.Column("whitelisted_function", sa.String(255), nullable=False),
        sa.Column("candidate_value", json_type, nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("abstention_flag", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="proposed"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_repair_recommendations_issue_id", "repair_recommendations", ["quality_issue_id"])
    op.create_index("ix_repair_recommendations_status", "repair_recommendations", ["status"])
    op.create_index("ix_repair_recommendations_issue_status", "repair_recommendations", ["quality_issue_id", "status"])

    # 11. repair_batches
    op.create_table(
        "repair_batches",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("quality_analysis_id", uuid_type, sa.ForeignKey("quality_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("summary", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_repair_batches_analysis_id", "repair_batches", ["quality_analysis_id"])
    op.create_index("ix_repair_batches_status", "repair_batches", ["status"])

    # 12. repair_executions
    op.create_table(
        "repair_executions",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("repair_batch_id", uuid_type, sa.ForeignKey("repair_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_id", uuid_type, sa.ForeignKey("repair_recommendations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("target_version_id", uuid_type, sa.ForeignKey("dataset_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("execution_log", json_type, nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_repair_executions_batch_id", "repair_executions", ["repair_batch_id"])
    op.create_index("ix_repair_executions_recommendation_id", "repair_executions", ["recommendation_id"])
    op.create_index("ix_repair_executions_target_version_id", "repair_executions", ["target_version_id"])

    # 13. repair_cell_modifications
    op.create_table(
        "repair_cell_modifications",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("repair_execution_id", uuid_type, sa.ForeignKey("repair_executions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("row_index", sa.Integer(), nullable=False),
        sa.Column("column_name", sa.String(255), nullable=False),
        sa.Column("original_value", json_type, nullable=True),
        sa.Column("repaired_value", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_repair_cell_modifications_execution_id", "repair_cell_modifications", ["repair_execution_id"])

    # 14. repair_approvals
    op.create_table(
        "repair_approvals",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("recommendation_id", uuid_type, sa.ForeignKey("repair_recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("repair_execution_id", uuid_type, sa.ForeignKey("repair_executions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approver", sa.String(255), nullable=False),
        sa.Column("decision", sa.String(50), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("evidence_snapshot", json_type, nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_repair_approvals_recommendation_id", "repair_approvals", ["recommendation_id"])
    op.create_index("ix_repair_approvals_execution_id", "repair_approvals", ["repair_execution_id"])

    # 15. downstream_models
    op.create_table(
        "downstream_models",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("task_type", sa.String(50), nullable=False),
        sa.Column("target_column", sa.String(255), nullable=True),
        sa.Column("evaluation_metric", sa.String(50), nullable=False, server_default="f1"),
        sa.Column("feature_weights", json_type, nullable=True),
        sa.Column("model_config", json_type, nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_downstream_models_name", "downstream_models", ["name"])

    # 16. audit_logs
    op.create_table(
        "audit_logs",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("entity_type", sa.String(100), nullable=False),
        sa.Column("entity_id", uuid_type, nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("actor", sa.String(255), nullable=False),
        sa.Column("details", json_type, nullable=True),
        sa.Column("checksum", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity_type", "entity_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])


def downgrade() -> None:
    # Reverse topological drop order
    op.drop_table("audit_logs")
    op.drop_table("downstream_models")
    op.drop_table("repair_approvals")
    op.drop_table("repair_cell_modifications")
    op.drop_table("repair_executions")
    op.drop_table("repair_batches")
    op.drop_table("repair_recommendations")
    op.drop_table("duplicate_clusters")
    op.drop_table("quality_issues")
    op.drop_table("analysis_rule_results")
    op.drop_table("quality_analyses")
    op.drop_table("quality_profiles")
    op.drop_table("quality_rules")
    op.drop_table("dataset_columns")
    op.drop_table("dataset_versions")
    op.drop_table("datasets")

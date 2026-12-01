import uuid
from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.models.base import Base
from app.models.dataset import Dataset, DatasetColumn, DatasetVersion
from app.models.downstream import AuditLog, DownstreamModel
from app.models.issue import DuplicateCluster, QualityIssue
from app.models.quality import AnalysisRuleResult, QualityAnalysis, QualityProfile, QualityRule
from app.models.repair import (
    RepairApproval,
    RepairBatch,
    RepairCellModification,
    RepairExecution,
    RepairRecommendation,
)
from app.schemas.dataset import DatasetRead, DatasetVersionRead
from app.schemas.issue import QualityIssueRead
from app.schemas.repair import RepairRecommendationRead


@pytest.fixture
def db_session() -> Session:
    """In-memory SQLite synchronous session for model tests."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def test_create_and_query_dataset_and_versions(db_session: Session) -> None:
    """Test creation and relationship between Dataset and DatasetVersion."""
    dataset = Dataset(
        name="Hospital Quality Benchmark",
        description="Benchmark patient dataset with known error annotations",
        domain="healthcare",
        storage_uri="s3://datatrust-benchmarks/hospital.csv",
        format="csv",
        dataset_metadata={"source": "CMS", "rows": 1000},
    )
    db_session.add(dataset)
    db_session.commit()

    # Create root version (v1)
    v1 = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        storage_uri="s3://datatrust-benchmarks/hospital_v1.csv",
        row_count=1000,
        column_count=17,
        checksum_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        change_summary="Initial ingest of raw dirty dataset",
    )
    db_session.add(v1)
    db_session.commit()

    # Create derived version (v2) in version chain
    v2 = DatasetVersion(
        dataset_id=dataset.id,
        version_number=2,
        parent_version_id=v1.id,
        storage_uri="s3://datatrust-benchmarks/hospital_v2.csv",
        row_count=1000,
        column_count=17,
        checksum_sha256="a591a6d40bf420404a011733cfb7b190d62c65bf0bcda32b57b277d9ad9f146e",
        change_summary="Repaired 14 zip code typos",
    )
    db_session.add(v2)
    db_session.commit()

    # Query & assert relationships
    fetched_dataset = db_session.execute(select(Dataset).where(Dataset.id == dataset.id)).scalar_one()
    assert len(fetched_dataset.versions) == 2
    assert fetched_dataset.versions[0].version_number == 1
    assert fetched_dataset.versions[1].version_number == 2
    assert fetched_dataset.versions[1].parent_version_id == v1.id
    assert fetched_dataset.versions[1].parent_version.id == v1.id
    assert v1.child_versions[0].id == v2.id

    # Test Pydantic v2 validation from attributes
    schema = DatasetRead.model_validate(fetched_dataset)
    assert schema.name == "Hospital Quality Benchmark"
    assert schema.id == dataset.id
    assert schema.dataset_metadata == {"source": "CMS", "rows": 1000}

    version_schema = DatasetVersionRead.model_validate(v2)
    assert version_schema.version_number == 2
    assert version_schema.parent_version_id == v1.id


def test_version_chain_self_parent_constraint(db_session: Session) -> None:
    """Test that parent_version_id cannot reference itself (check constraint)."""
    dataset = Dataset(
        name="Self Parent Test",
        storage_uri="file:///data/test.csv",
    )
    db_session.add(dataset)
    db_session.commit()

    version_id = uuid.uuid4()
    # Explicitly setting parent_version_id == id violates ck_dataset_version_no_self_parent
    v_invalid = DatasetVersion(
        id=version_id,
        dataset_id=dataset.id,
        version_number=1,
        parent_version_id=version_id,
        storage_uri="file:///data/v1.csv",
        checksum_sha256="dummy",
    )
    db_session.add(v_invalid)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_version_number_uniqueness_per_dataset(db_session: Session) -> None:
    """Test unique constraint on (dataset_id, version_number)."""
    dataset = Dataset(name="Unique Version Test", storage_uri="file:///test.csv")
    db_session.add(dataset)
    db_session.commit()

    v1 = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        storage_uri="file:///v1.csv",
        checksum_sha256="hash1",
    )
    db_session.add(v1)
    db_session.commit()

    v1_duplicate = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        storage_uri="file:///v1_dup.csv",
        checksum_sha256="hash2",
    )
    db_session.add(v1_duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_full_pipeline_entities_and_cascades(db_session: Session) -> None:
    """Test analysis, issues, recommendations, approvals, and repair executions."""
    now = datetime.now(timezone.utc)

    # 1. Dataset & Version
    dataset = Dataset(name="Pipeline Test", storage_uri="s3://bucket/data.csv")
    db_session.add(dataset)
    db_session.commit()

    v1 = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        storage_uri="s3://bucket/v1.csv",
        checksum_sha256="sha256_v1",
    )
    db_session.add(v1)
    db_session.commit()

    # 2. Dataset Column
    col = DatasetColumn(
        dataset_version_id=v1.id,
        column_name="provider_zip",
        ordinal_position=1,
        data_type="varchar(10)",
        semantic_type="zip_code",
    )
    db_session.add(col)

    # 3. Quality Rule
    rule = QualityRule(
        name="valid_zip_code",
        rule_type="regex_match",
        dimension="validity",
        severity=1.0,
        parameters={"pattern": "^[0-9]{5}$"},
    )
    db_session.add(rule)
    db_session.commit()

    # 4. Quality Profile
    profile = QualityProfile(
        dataset_version_id=v1.id,
        profile_data={"null_count": 0, "distinct_count": 980},
        summary_stats={"mean": 54321.0},
        generated_at=now,
    )
    db_session.add(profile)

    # 5. Quality Analysis
    analysis = QualityAnalysis(
        dataset_version_id=v1.id,
        status="completed",
        trust_score=0.92,
        score_breakdown={"validity": 0.88, "completeness": 1.0},
        started_at=now,
        completed_at=now,
    )
    db_session.add(analysis)
    db_session.commit()

    # 6. Analysis Rule Result
    rule_result = AnalysisRuleResult(
        quality_analysis_id=analysis.id,
        quality_rule_id=rule.id,
        status="failed",
        violation_count=3,
        metric_value=0.97,
    )
    db_session.add(rule_result)
    db_session.commit()

    # 7. Quality Issue
    issue = QualityIssue(
        quality_analysis_id=analysis.id,
        rule_result_id=rule_result.id,
        issue_unit="cell",
        issue_type="regex_mismatch",
        column_name="provider_zip",
        row_index=42,
        severity=1.0,
        impact_score=0.85,
        evidence={"observed": "9021X", "expected_pattern": "^[0-9]{5}$"},
        status="detected",
    )
    db_session.add(issue)
    db_session.commit()

    # 8. Duplicate Cluster
    cluster = DuplicateCluster(
        quality_analysis_id=analysis.id,
        cluster_label="Hospital-A-Duplicate",
        record_indices=[42, 43],
        similarity_score=0.94,
        evidence={"matched_fields": ["name", "address"]},
    )
    db_session.add(cluster)

    # 9. Repair Recommendation
    rec = RepairRecommendation(
        quality_issue_id=issue.id,
        whitelisted_function="clean_zip_code",
        candidate_value={"corrected_zip": "90210"},
        confidence_score=0.95,
        abstention_flag=False,
        explanation="Mapped typo '9021X' to '90210' via USPS directory",
        status="approved",
    )
    db_session.add(rec)
    db_session.commit()

    # 10. Repair Batch
    batch = RepairBatch(
        quality_analysis_id=analysis.id,
        name="Zip Code Corrections Batch 1",
        status="completed",
    )
    db_session.add(batch)
    db_session.commit()

    # Target Version produced by approved repairs (v2)
    v2 = DatasetVersion(
        dataset_id=dataset.id,
        version_number=2,
        parent_version_id=v1.id,
        storage_uri="s3://bucket/v2.csv",
        checksum_sha256="sha256_v2",
        change_summary="Repaired zip code 9021X to 90210",
    )
    db_session.add(v2)
    db_session.commit()

    # 11. Repair Execution (links approved repair to the new version)
    execution = RepairExecution(
        repair_batch_id=batch.id,
        recommendation_id=rec.id,
        target_version_id=v2.id,
        status="success",
        execution_log={"rows_affected": 1},
        executed_at=now,
    )
    db_session.add(execution)
    db_session.commit()

    # 12. Repair Cell Modification (original value + repaired value)
    cell_mod = RepairCellModification(
        repair_execution_id=execution.id,
        row_index=42,
        column_name="provider_zip",
        original_value={"val": "9021X"},
        repaired_value={"val": "90210"},
    )
    db_session.add(cell_mod)

    # 13. Repair Approval (human approval record)
    approval = RepairApproval(
        recommendation_id=rec.id,
        repair_execution_id=execution.id,
        approver="reviewer@datatrust.org",
        decision="approved",
        rationale="Verified USPS matching address",
        evidence_snapshot={"candidate": "90210"},
        decided_at=now,
    )
    db_session.add(approval)

    # 14. Downstream Model
    downstream = DownstreamModel(
        name="readmission_predictor",
        task_type="classification",
        target_column="readmitted_30d",
        evaluation_metric="roc_auc",
        feature_weights={"provider_zip": 0.35},
    )
    db_session.add(downstream)

    # 15. Audit Log
    audit = AuditLog(
        entity_type="dataset_version",
        entity_id=v2.id,
        action="version_created_via_repair",
        actor="system",
        details={"originating_execution_id": str(execution.id)},
        checksum="sha256_v2",
    )
    db_session.add(audit)
    db_session.commit()

    # Verify deep relationships
    fetched_analysis = db_session.execute(
        select(QualityAnalysis).where(QualityAnalysis.id == analysis.id)
    ).scalar_one()

    assert len(fetched_analysis.issues) == 1
    assert fetched_analysis.issues[0].column_name == "provider_zip"
    assert len(fetched_analysis.issues[0].recommendations) == 1
    assert fetched_analysis.issues[0].recommendations[0].whitelisted_function == "clean_zip_code"

    # Verify approved repair link to new version
    assert execution.target_version.id == v2.id
    assert execution.target_version.version_number == 2
    assert len(v2.originating_repairs) == 1
    assert v2.originating_repairs[0].id == execution.id

    # Verify repair to original values + approval record
    assert len(execution.cell_modifications) == 1
    assert execution.cell_modifications[0].original_value == {"val": "9021X"}
    assert execution.cell_modifications[0].repaired_value == {"val": "90210"}
    assert len(execution.approvals) == 1
    assert execution.approvals[0].approver == "reviewer@datatrust.org"

    # Test Pydantic v2 schemas
    issue_schema = QualityIssueRead.model_validate(fetched_analysis.issues[0])
    assert issue_schema.issue_unit == "cell"
    assert issue_schema.severity == 1.0

    rec_schema = RepairRecommendationRead.model_validate(fetched_analysis.issues[0].recommendations[0])
    assert rec_schema.confidence_score == 0.95
    assert not rec_schema.abstention_flag

    # Test Cascade Deletion: Deleting QualityAnalysis cascades to issues and recommendations
    db_session.delete(fetched_analysis)
    db_session.commit()

    issues_remaining = db_session.execute(select(QualityIssue)).scalars().all()
    assert len(issues_remaining) == 0

    recs_remaining = db_session.execute(select(RepairRecommendation)).scalars().all()
    assert len(recs_remaining) == 0

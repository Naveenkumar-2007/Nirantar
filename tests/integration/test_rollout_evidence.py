from datetime import UTC, datetime, timedelta

from sqlalchemy import text

from nirantar.billing.service import create_tenant
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.ml.rollout import labelled_scores, paired


def test_only_distinct_verified_outcomes_at_the_evaluation_cutoff_can_promote(app_engine):
    tenant = new_id("ten")
    at = datetime.now(UTC)
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "Rollout evidence test", {"synthetic": True})
        for version, role, offset in [("prior", "decision", 0), ("candidate", "shadow", 0),
                                      ("late", "shadow", 2), ("stale", "shadow", -1)]:
            c.execute(text("INSERT INTO ai.predictions (tenant_id,prediction_id,model_name,model_version,"
                           "subject_id,features_hash,score,output,predicted_at) VALUES "
                           "(:t,:id,'m1_debit_failure',:v,'d1','hash',0.5,jsonb_build_object('role',CAST(:r AS text)),"
                           ":at)"), {"t": tenant, "id": new_id("prd"), "v": version, "r": role,
                                     "at": at + timedelta(hours=offset)})
        for value, hour in [("true", 1), ("true", 3), ("false", 4)]:
            c.execute(text("INSERT INTO ai.labels (tenant_id,label_id,subject_id,label_name,value,source,observed_at) "
                           "VALUES (:t,:id,'d1','debit_failed',jsonb_build_object('value',CAST(:v AS boolean)),"
                           "'verifier',:at)"), {"t": tenant, "id": new_id("lbl"), "v": value,
                                               "at": at + timedelta(hours=hour)})
        assert labelled_scores(c, tenant, as_of=at).empty
        df = labelled_scores(c, tenant, as_of=at + timedelta(hours=3))
        assert set(df.version) == {"prior", "candidate", "stale"} and len(df) == 3
        assert len(paired(df, "candidate")) == 1
        assert paired(df, "stale").empty
        assert labelled_scores(c, tenant, as_of=at + timedelta(hours=4)).empty

from app.db.models.benefit import Benefit


def seed(db):
    db.add_all(
        [
            Benefit(
                id=10,
                title="Компенсация лекарств",
                short_description="Про лекарства",
                full_description="Полное описание про лекарства",
                category="medical",
                level="federal",
                allowed_roles=["participant"],
                allowed_service_statuses=["active", "demobilized"],
                requires_disability=False,
                requires_veteran_status=False,
                requires_injury=False,
                requires_loan_or_credit=False,
                requires_own_housing=False,
                min_children_count=0,
                required_properties_any=[],
                required_region=None,
                region=None,
                required_documents=[],
                processing_time=None,
                source_link="",
            ),
            Benefit(
                id=11,
                title="Налоговая льгота",
                short_description="Про налоги",
                full_description="Полное описание про налоги",
                category="tax",
                level="regional",
                allowed_roles=["participant"],
                allowed_service_statuses=["demobilized"],
                requires_disability=False,
                requires_veteran_status=False,
                requires_injury=False,
                requires_loan_or_credit=False,
                requires_own_housing=False,
                min_children_count=0,
                required_properties_any=[],
                required_region="RM",
                region="Республика Мордовия",
                required_documents=[],
                processing_time=None,
                source_link="",
            ),
        ]
    )
    db.commit()


def test_search_q(client, db_session):
    seed(db_session)

    r = client.get("/api/v1/benefits", params={"q": "лекарств"})
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == 10

    r = client.get("/api/v1/benefits", params={"q": "налоги"})
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == 11
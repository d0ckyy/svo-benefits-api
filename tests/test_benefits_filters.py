from app.db.models.benefit import Benefit


def seed(db):
    db.add_all(
        [
            Benefit(
                id=1,
                title="Федеральная выплата",
                short_description="Кратко 1",
                full_description="Полно 1",
                category="financial",
                level="federal",
                allowed_roles=["participant"],
                allowed_service_statuses=["active"],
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
                id=2,
                title="Региональная льгота по жилью",
                short_description="Кратко 2",
                full_description="Полно 2",
                category="housing",
                level="regional",
                allowed_roles=["familyMember", "spouse"],
                allowed_service_statuses=["demobilized"],
                requires_disability=False,
                requires_veteran_status=False,
                requires_injury=False,
                requires_loan_or_credit=False,
                requires_own_housing=True,
                min_children_count=2,
                required_properties_any=["apartment"],
                required_region="RM",
                region="Республика Мордовия",
                required_documents=["паспорт"],
                processing_time="10 дней",
                source_link="",
            ),
        ]
    )
    db.commit()


def test_filter_category_level_role(client, db_session):
    seed(db_session)

    r = client.get("/api/v1/benefits", params={"category": "housing"})
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == 2

    r = client.get("/api/v1/benefits", params={"level": "federal"})
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == 1

    r = client.get("/api/v1/benefits", params={"role": "spouse"})
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == 2
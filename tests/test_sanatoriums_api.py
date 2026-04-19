from app.db.models.sanatorium import Sanatorium


def seed(db):
    db.add_all(
        [
            Sanatorium(
                name="Санаторий Волга",
                address="Саранск, ул. Лечебная, 1",
                latitude=54.1838,
                longitude=45.1749,
                treatment_direction="Реабилитация и физиотерапия",
                injury_types=["lower_limb", "musculoskeletal"],
                description="Круглогодичный санаторий для восстановительного лечения.",
            ),
            Sanatorium(
                name="Санаторий Сосновый бор",
                address="Пенза, ул. Курортная, 15",
                latitude=53.2007,
                longitude=45.0046,
                treatment_direction="Кардиология и неврология",
                injury_types=["spine", "peripheral_nervous_system"],
                description="Программы для сердечно-сосудистой реабилитации и восстановления нервной системы.",
            ),
        ]
    )
    db.commit()


def test_sanatoriums_list_search_and_injury_filter(client, db_session):
    seed(db_session)

    response = client.get("/api/v1/sanatoriums", params={"q": "невр"})
    assert response.status_code == 200

    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["name"] == "Санаторий Сосновый бор"
    assert payload["items"][0]["injuryTypes"] == ["spine", "peripheral_nervous_system"]

    response = client.get("/api/v1/sanatoriums", params={"injuryType": "lower_limb"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["name"] == "Санаторий Волга"


def test_admin_create_update_delete_sanatorium(client):
    create_response = client.post(
        "/api/v1/admin/sanatoriums",
        json={
            "name": "Санаторий Озерный",
            "address": "Казань, ул. Парковая, 7",
            "latitude": 55.7961,
            "longitude": 49.1064,
            "treatmentDirection": "Неврология",
            "injuryTypes": ["traumatic_brain_injury", "ptsd"],
            "description": "Санаторий с программами восстановления нервной системы.",
        },
    )
    assert create_response.status_code == 201

    created = create_response.json()
    assert created["id"] > 0
    assert created["injuryTypes"] == ["traumatic_brain_injury", "ptsd"]

    update_response = client.put(
        f"/api/v1/admin/sanatoriums/{created['id']}",
        json={
            "name": "Санаторий Озерный",
            "address": "Казань, ул. Парковая, 7",
            "latitude": 55.7961,
            "longitude": 49.1064,
            "treatmentDirection": "Неврология и психологическая реабилитация",
            "injuryTypes": ["ptsd", "polytrauma"],
            "description": "Обновлённая программа реабилитации.",
        },
    )
    assert update_response.status_code == 200
    updated = update_response.json()
    assert updated["injuryTypes"] == ["ptsd", "polytrauma"]
    assert updated["treatmentDirection"] == "Неврология и психологическая реабилитация"

    detail_response = client.get(f"/api/v1/sanatoriums/{created['id']}")
    assert detail_response.status_code == 200
    assert detail_response.json()["description"] == "Обновлённая программа реабилитации."

    delete_response = client.delete(f"/api/v1/admin/sanatoriums/{created['id']}")
    assert delete_response.status_code == 204

    missing_response = client.get(f"/api/v1/sanatoriums/{created['id']}")
    assert missing_response.status_code == 404


def test_admin_sanatoriums_ui_available(client):
    response = client.get("/api/v1/admin/sanatoriums/ui")
    assert response.status_code == 200
    assert "Санатории для мобильного приложения" in response.text
    assert "Травмы и профили для подбора в приложении" in response.text

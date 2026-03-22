import io


def test_import_csv(client):
    csv_content = """id,title,shortDescription,category,level,allowedRoles,allowedServiceStatuses,requiresDisability,requiresVeteranStatus,requiresInjury,requiresLoanOrCredit,requiresOwnHousing,minChildrenCount,requiredPropertiesAny,requiredRegion
1,Льгота 1,Коротко 1,financial,federal,participant,active,0,0,0,0,0,0,car|garage,
2,Льгота 2,Коротко 2,housing,regional,spouse|familyMember,demobilized,0,0,0,0,1,2,apartment,RM
"""
    files = {"file": ("benefits.csv", csv_content, "text/csv")}
    r = client.post("/api/v1/admin/benefits/import-csv", files=files)
    assert r.status_code == 200
    body = r.json()
    assert body["imported"] == 2
    assert body["updated"] == 0
    assert body["errors"] == []

    # re-import with change => updated
    csv_content2 = """id,title,shortDescription,category,level,allowedRoles,allowedServiceStatuses,requiresDisability,requiresVeteranStatus,requiresInjury,requiresLoanOrCredit,requiresOwnHousing,minChildrenCount,requiredPropertiesAny,requiredRegion
2,Льгота 2 (upd),Коротко 2 (upd),housing,regional,spouse,demobilized,0,0,0,0,1,3,apartment,RM
"""
    files = {"file": ("benefits.csv", csv_content2, "text/csv")}
    r = client.post("/api/v1/admin/benefits/import-csv", files=files)
    assert r.status_code == 200
    body = r.json()
    assert body["imported"] == 0
    assert body["updated"] == 1
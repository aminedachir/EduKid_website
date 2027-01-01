"""Study groups: hospital management, isolation, teacher read-only access."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (ChildProfile, Hospital, Role, StudyGroup, TeacherProfile, User)

API = "/api/v1"
GROUPS = f"{API}/hospital/groups"
CHILDREN = f"{API}/hospital/children"
MINE = f"{API}/teacher/groups"
PASSWORD = "a-long-test-password"


@pytest.fixture
def client(app):
    return app.test_client()


def account(role, name, **extra):
    user = User(full_name=name, role=role, **extra)
    user.set_password(PASSWORD)
    db.session.add(user)
    return user


def auth(client, **identity):
    response = client.post(f"{API}/auth/login", json={**identity, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json['access_token']}"}


@pytest.fixture
def world(client):
    account(Role.ADMIN, "Admin", email="admin@example.test")
    ids, hospitals = {}, {}
    for key in ("north", "south"):
        hospitals[key] = Hospital(user=account(Role.HOSPITAL, key, email=f"{key}@example.test"),
                                  institution_name=f"CHU {key}")
        db.session.add(hospitals[key])
    teachers = {}
    for key, hospital, active in [("ali", "north", True), ("bea", "north", True),
                                  ("off", "north", False), ("sam", "south", True)]:
        teachers[key] = TeacherProfile(
            user=account(Role.TEACHER, key, email=f"{key}@example.test", is_active=active),
            hospital=hospitals[hospital])
        db.session.add(teachers[key])
    children = {}
    for key, hospital, cycle, grade, active in [
            ("amine", "north", "PRIMAIRE", 3, True), ("lina", "north", "PRIMAIRE", 3, True),
            ("yanis", "north", "CEM", 3, True), ("nour", "north", "PRIMAIRE", 3, False),
            ("sara", "south", "PRIMAIRE", 3, True)]:
        children[key] = ChildProfile(
            user=account(Role.CHILD, key, username=key, is_active=active),
            hospital=hospitals[hospital], school_cycle=cycle, school_grade=grade)
        db.session.add(children[key])
    db.session.commit()
    for source in (hospitals, teachers, children):
        ids.update({key: value.id for key, value in source.items()})
    for key in ("admin", "north", "south", "ali", "bea", "sam"):
        ids[f"as_{key}"] = auth(client, email=f"{key}@example.test")
    return ids


def body(world, name="Étoiles", teacher="ali", cycle="PRIMAIRE", grade=3):
    return {"name": name, "teacher_id": world[teacher], "school_cycle": cycle,
            "school_grade": grade}


def make(client, world, hospital="north", **kwargs):
    response = client.post(GROUPS, headers=world[f"as_{hospital}"], json=body(world, **kwargs))
    assert response.status_code == 201, response.json
    return response.json["id"]


def assign(client, world, child, group_id, hospital="north"):
    return client.put(f"{CHILDREN}/{world[child]}/group", headers=world[f"as_{hospital}"],
                      json={"group_id": group_id})


def deactivate(client, world, teacher):
    user_id = db.session.get(TeacherProfile, world[teacher]).user_id
    response = client.patch(f"{API}/admin/users/{user_id}/status", headers=world["as_admin"],
                            json={"is_active": False})
    assert response.status_code == 200


def code(response):
    return response.status_code, response.json["error"]


def test_create_list_and_delete_an_empty_group(client, world):
    group = make(client, world, name="  Les   Étoiles ")
    listed = client.get(GROUPS, headers=world["as_north"]).json
    assert listed["total"] == 1
    assert listed["items"][0] == {
        "id": group, "name": "Les Étoiles", "school_cycle": "PRIMAIRE", "school_grade": 3,
        "children_count": 0,
        "teacher": {"id": world["ali"], "full_name": "ali", "is_active": True}}
    assert client.delete(f"{GROUPS}/{group}", headers=world["as_north"]).status_code == 204
    assert client.get(f"{GROUPS}/{group}", headers=world["as_north"]).status_code == 404


def test_one_teacher_can_have_several_groups_and_filters(client, world):
    make(client, world, name="Étoiles")
    make(client, world, name="Comètes", cycle="CEM")
    make(client, world, name="Lunes", teacher="bea")

    def names(query):
        response = client.get(GROUPS, headers=world["as_north"], query_string=query)
        return [g["name"] for g in response.json["items"]]

    assert names({"teacher_id": world["ali"]}) == ["Comètes", "Étoiles"]
    assert names({"q": "ETOI"}) == ["Étoiles"]
    assert names({"cycle": "CEM", "grade": 3}) == ["Comètes"]
    assert names({"q": "%"}) == []


@pytest.mark.parametrize("other", ["Étoiles", "etoiles", "  ÉTOILES  "])
def test_names_are_unique_within_a_hospital(client, world, other):
    make(client, world)
    response = client.post(GROUPS, headers=world["as_north"], json=body(world, name=other))
    assert code(response) == (409, "group_name_taken")
    make(client, world, hospital="south", name=other, teacher="sam")


def test_rename_to_a_taken_name_is_refused_but_own_name_is_kept(client, world):
    first, second = make(client, world), make(client, world, name="Les Lunes")
    put = lambda group, name: client.put(f"{GROUPS}/{group}", headers=world["as_north"],
                                         json=body(world, name=name))
    assert code(put(second, "ETOILES")) == (409, "group_name_taken")
    assert put(first, "ETOILES").json["name"] == "ETOILES"
    assert put(second, "les    lunes ").status_code == 200


@pytest.mark.parametrize("patch", [
    {"name": " "}, {"name": "x" * 101}, {"teacher_id": None}, {"teacher_id": "1"},
    {"school_cycle": "CEM", "school_grade": 5}, {"school_cycle": "LYCEE", "school_grade": 4},
    {"school_cycle": "X"}, {"hospital_id": 1}])
def test_invalid_group_input(client, world, patch):
    response = client.post(GROUPS, headers=world["as_north"], json={**body(world), **patch})
    assert response.status_code == 400


@pytest.mark.parametrize("teacher", ["off", "sam"])
def test_new_assignment_needs_an_own_active_teacher(client, world, teacher):
    response = client.post(GROUPS, headers=world["as_north"], json=body(world, teacher=teacher))
    assert code(response) == (400, "invalid_teacher")
    group = make(client, world)
    response = client.put(f"{GROUPS}/{group}", headers=world["as_north"],
                          json=body(world, teacher=teacher))
    assert code(response) == (400, "invalid_teacher")


def test_add_move_remove_and_non_affecte_filter(client, world):
    first, second = make(client, world), make(client, world, name="Lunes", teacher="bea")
    assert assign(client, world, "amine", first).json["group"] == {"id": first, "name": "Étoiles"}
    assert assign(client, world, "amine", second).json["group"]["id"] == second

    def listed(**query):
        response = client.get(CHILDREN, headers=world["as_north"], query_string=query)
        return {c["user"]["username"] for c in response.json["items"]}

    assert listed(group_id=first) == set()
    assert listed(group_id=second) == {"amine"}
    assert listed(group="none") == {"lina", "yanis", "nour"}
    assert assign(client, world, "amine", None).json["group"] is None
    assert listed(group_id=second) == set()
    assert client.get(CHILDREN, headers=world["as_north"],
                      query_string={"group": "all"}).status_code == 400


def test_missing_group_id_does_not_remove_the_child(client, world):
    group = make(client, world)
    assign(client, world, "amine", group)
    response = client.put(f"{CHILDREN}/{world['amine']}/group", headers=world["as_north"], json={})
    assert response.status_code == 400
    assert client.get(f"{CHILDREN}/{world['amine']}",
                      headers=world["as_north"]).json["group"]["id"] == group


def test_level_must_match(client, world):
    group = make(client, world)
    assert code(assign(client, world, "yanis", group)) == (409, "level_mismatch")


def test_inactive_teacher_group_accepts_no_child_but_allows_removal(client, world):
    group, other = make(client, world), make(client, world, name="Lunes", teacher="bea")
    assign(client, world, "amine", group)
    assign(client, world, "lina", other)
    deactivate(client, world, "ali")
    detail = client.get(f"{GROUPS}/{group}", headers=world["as_north"]).json
    assert detail["teacher"]["is_active"] is False and detail["children_count"] == 1
    assert code(assign(client, world, "nour", group)) == (409, "teacher_inactive")
    assert code(assign(client, world, "lina", group)) == (409, "teacher_inactive")
    assert assign(client, world, "amine", group).status_code == 200  # already a member
    rename = client.put(f"{GROUPS}/{group}", headers=world["as_north"],
                        json=body(world, name="Soleils"))
    assert rename.status_code == 200  # keeping the current teacher
    assert assign(client, world, "amine", other).status_code == 200  # moving out
    assert client.put(f"{GROUPS}/{group}", headers=world["as_north"],
                      json=body(world, teacher="bea")).status_code == 200
    assert assign(client, world, "amine", group).status_code == 200  # active teacher again


def test_inactive_child_can_be_managed_and_stays_marked(client, world):
    first, second = make(client, world), make(client, world, name="Lunes")
    for target in (first, second, None, first):
        response = assign(client, world, "nour", target)
        assert response.status_code == 200 and response.json["user"]["is_active"] is False


def test_non_empty_group_cannot_be_deleted_or_change_level(client, world):
    group = make(client, world)
    assign(client, world, "amine", group)
    assert code(client.delete(f"{GROUPS}/{group}", headers=world["as_north"])) \
        == (409, "group_not_empty")
    response = client.put(f"{GROUPS}/{group}", headers=world["as_north"],
                          json=body(world, grade=4))
    assert code(response) == (409, "group_not_empty")
    assign(client, world, "amine", None)
    assert client.put(f"{GROUPS}/{group}", headers=world["as_north"],
                      json=body(world, grade=4)).status_code == 200


@pytest.mark.parametrize("who", ["as_north", "as_admin"])
def test_grouped_child_keeps_the_level(client, world, who):
    group = make(client, world)
    assign(client, world, "amine", group)
    base = CHILDREN if who == "as_north" else f"{API}/admin/children"
    change = {"full_name": "Amine", "username": "amine", "date_of_birth": None,
              "school_cycle": "PRIMAIRE", "school_grade": 4}
    url = f"{base}/{world['amine']}"
    assert code(client.put(url, headers=world[who], json=change)) == (409, "child_in_group")
    same = client.put(url, headers=world[who], json={**change, "school_grade": 3})
    assert same.status_code == 200
    assert ("group" in same.json) is (who == "as_north")
    assign(client, world, "amine", None)
    assert client.put(url, headers=world[who], json=change).status_code == 200


def test_admin_cannot_move_a_teacher_with_groups(client, world):
    group = make(client, world)
    url = f"{API}/admin/teachers/{world['ali']}"
    change = {"full_name": "Ali", "email": "ali@example.test", "specialization": None,
              "hospital_id": world["south"],
              "teaching_cycle": "PRIMAIRE", "teacher_category": "GENERAL"}
    response = client.put(url, headers=world["as_admin"], json=change)
    assert code(response) == (409, "teacher_has_groups")
    assert client.put(url, headers=world["as_admin"],
                      json={**change, "hospital_id": world["north"]}).status_code == 200
    client.delete(f"{GROUPS}/{group}", headers=world["as_north"])
    assert client.put(url, headers=world["as_admin"], json=change).status_code == 200


def test_other_hospital_gets_404_everywhere(client, world):
    group = make(client, world)
    south = world["as_south"]
    assert client.get(GROUPS, headers=south).json["total"] == 0
    assert client.get(f"{GROUPS}/{group}", headers=south).status_code == 404
    assert client.put(f"{GROUPS}/{group}", headers=south,
                      json=body(world, teacher="sam")).status_code == 404
    assert client.delete(f"{GROUPS}/{group}", headers=south).status_code == 404
    assert assign(client, world, "sara", group, "south").status_code == 404
    assert assign(client, world, "amine", None, "south").status_code == 404
    assert assign(client, world, "sara", group).status_code == 404
    assert client.get(CHILDREN, headers=south,
                      query_string={"group_id": group}).json["total"] == 0


@pytest.mark.parametrize("who", ["as_admin", "as_ali", None])
def test_only_the_hospital_manages_groups(client, world, who):
    group = make(client, world)
    headers = world[who] if who else {}
    expected = 403 if who else 401
    for method, url, payload in [
            ("get", GROUPS, None), ("post", GROUPS, body(world, name="N")),
            ("get", f"{GROUPS}/{group}", None), ("put", f"{GROUPS}/{group}", body(world)),
            ("delete", f"{GROUPS}/{group}", None),
            ("put", f"{CHILDREN}/{world['amine']}/group", {"group_id": group})]:
        assert getattr(client, method)(url, headers=headers, json=payload).status_code == expected


def test_teacher_reads_only_own_groups_and_minimal_fields(client, world):
    group = make(client, world)
    other = make(client, world, name="Lunes", teacher="bea")
    assign(client, world, "nour", group)
    assign(client, world, "amine", group)
    ali = world["as_ali"]
    listed = client.get(MINE, headers=ali).json["items"]
    assert [g["id"] for g in listed] == [group] and listed[0]["children_count"] == 2
    detail = client.get(f"{MINE}/{group}", headers=ali).json
    assert set(detail) == {"id", "name", "school_cycle", "school_grade", "children_count",
                           "children"}
    assert all(set(c) == {"id", "full_name", "school_cycle", "school_grade", "is_active"}
               for c in detail["children"])
    assert [(c["full_name"], c["is_active"]) for c in detail["children"]] \
        == [("amine", True), ("nour", False)]
    for headers, target in [(ali, other), (world["as_sam"], group)]:
        assert client.get(f"{MINE}/{target}", headers=headers).status_code == 404
    for method in ("post", "put", "patch", "delete"):
        assert getattr(client, method)(f"{MINE}/{group}", headers=ali).status_code == 405
    assert client.get(MINE, headers=world["as_north"]).status_code == 403
    assert client.get(f"{CHILDREN}/{world['amine']}", headers=ali).status_code == 403


def test_reassigned_group_changes_hands(client, world):
    group = make(client, world)
    client.put(f"{GROUPS}/{group}", headers=world["as_north"], json=body(world, teacher="bea"))
    assert client.get(MINE, headers=world["as_ali"]).json["items"] == []
    assert client.get(f"{MINE}/{group}", headers=world["as_ali"]).status_code == 404
    assert client.get(f"{MINE}/{group}", headers=world["as_bea"]).status_code == 200


def test_inactive_hospital_blocks_the_teacher(client, world):
    group = make(client, world)
    db.session.get(Hospital, world["north"]).user.is_active = False
    db.session.commit()
    for url in (MINE, f"{MINE}/{group}"):
        assert code(client.get(url, headers=world["as_ali"])) == (403, "hospital_inactive")


@pytest.mark.parametrize("change", [
    lambda w, g: db.update(ChildProfile).where(ChildProfile.id == w["sara"]).values(group_id=g),
    lambda w, g: db.update(ChildProfile).where(ChildProfile.id == w["yanis"]).values(group_id=g),
    lambda w, g: db.update(ChildProfile).where(ChildProfile.id == w["amine"])
    .values(school_grade=4),
    lambda w, g: db.update(StudyGroup).values(school_grade=4),
    lambda w, g: db.update(StudyGroup).values(teacher_id=w["sam"]),
    lambda w, g: db.update(TeacherProfile).where(TeacherProfile.id == w["ali"])
    .values(hospital_id=w["south"]),
    lambda w, g: db.delete(StudyGroup)])
def test_database_itself_enforces_the_rules(client, world, change):
    group = make(client, world)
    assert assign(client, world, "amine", group).status_code == 200
    with pytest.raises(IntegrityError):
        db.session.execute(change(world, group))
        db.session.commit()
    db.session.rollback()

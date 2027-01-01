"""The French subject configured by the migrations."""
import pytest
from sqlalchemy import text
from flask_migrate import downgrade, stamp, upgrade

from app.extensions import db
from app.models import Subject, SubjectLevel
from conftest import MIGRATIONS
from scripts import safe_upgrade

from test_management import API, admin, assert_error, client  # noqa: F401

URL = f"{API}/admin/subjects"
REQUIRED = safe_upgrade.FRENCH_LEVELS


def snapshot():
    """Read with SQL: the tests below also look at schemas older than the models."""
    found = {}
    for row in db.session.execute(text(
            "SELECT id, name, name_key, description, is_active, created_at, updated_at "
            "FROM subjects")):
        levels = db.session.execute(text(
            "SELECT school_cycle, school_grade FROM subject_levels WHERE subject_id = :id"),
            {"id": row.id})
        found[row.name] = (row.id, row.name_key, row.description, bool(row.is_active),
                           row.created_at, row.updated_at,
                           sorted(tuple(level) for level in levels))
    db.session.commit()
    db.session.remove()
    return found


def run_again():
    """Execute the French migration a second time on the same data."""
    db.session.remove()
    stamp(directory=MIGRATIONS, revision=safe_upgrade.SUBJECTS)
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.FRENCH)
    stamp(directory=MIGRATIONS)  # later tables already exist


def clear():
    db.session.query(SubjectLevel).delete()
    db.session.query(Subject).delete()
    db.session.commit()


def make(name, key, levels, **fields):
    db.session.add(Subject(name=name, name_key=key, **fields, levels=[
        SubjectLevel(school_cycle=c, school_grade=g) for c, g in levels]))
    db.session.commit()


def test_fresh_database_has_french_with_the_required_levels(app):
    (name, data), = snapshot().items()
    _, key, description, active, created, updated, levels = data
    assert (name, key, description, active) == ("French", "french", None, True)
    assert created == updated
    assert set(levels) == REQUIRED and len(levels) == 10
    assert not {("PRIMAIRE", 1), ("PRIMAIRE", 2)} & set(levels)


def test_running_again_changes_nothing(app):
    before = snapshot()
    run_again()
    run_again()
    assert snapshot() == before


def test_missing_levels_are_restored_and_extra_ones_kept(app):
    french = db.session.query(Subject).one()
    french.levels = [x for x in french.levels if x.school_cycle != "CEM"]
    french.levels.append(SubjectLevel(school_cycle="PRIMAIRE", school_grade=1))
    db.session.commit()
    run_again()
    assert set(snapshot()["French"][-1]) == REQUIRED | {("PRIMAIRE", 1)}


@pytest.mark.parametrize("name, key", [("french", "french"), ("Français", "francais")])
def test_existing_french_is_completed_not_duplicated_or_overwritten(app, name, key):
    clear()
    make(name, key, [("PRIMAIRE", 3)], description="Ma description", is_active=False)
    make("Arabe", "arabe", [("PRIMAIRE", 1)], description="x")
    before = snapshot()
    run_again()
    after = snapshot()
    assert set(after) == {name, "Arabe"}
    assert after["Arabe"] == before["Arabe"]
    assert after[name][:5] == before[name][:5]  # all but updated_at and levels
    assert set(after[name][-1]) == REQUIRED


def test_a_normal_upgrade_never_undoes_the_admin_changes(app):
    french = db.session.query(Subject).one()
    french.name, french.name_key = "Langue", "langue"
    french.levels = []
    db.session.commit()
    before = snapshot()
    upgrade(directory=MIGRATIONS)
    assert snapshot() == before


def test_downgrade_removes_only_an_untouched_french(app):
    db.session.remove()
    downgrade(directory=MIGRATIONS, revision=safe_upgrade.SUBJECTS)
    assert snapshot() == {}
    upgrade(directory=MIGRATIONS)
    db.session.query(Subject).one().description = "Modifiée"
    db.session.commit()
    before = snapshot()
    downgrade(directory=MIGRATIONS, revision=safe_upgrade.SUBJECTS)
    assert snapshot() == before
    with pytest.raises(SystemExit):  # Part 1 refuses to drop a used table
        downgrade(directory=MIGRATIONS, revision=safe_upgrade.GROUPS)
    upgrade(directory=MIGRATIONS)
    assert snapshot() == before


def test_admin_manages_french_like_any_subject(client, admin):  # noqa: F811
    item, = client.get(URL, headers=admin).json["items"]
    assert item["name"] == "French"
    url = f"{URL}/{item['id']}"
    too_early = client.put(url, headers=admin, json={
        "name": "Français", "description": "Langue",
        "levels": item["levels"] + [{"school_cycle": "PRIMAIRE", "school_grade": 1}]})
    assert_error(too_early, 400, "language_level")
    changed = client.put(url, headers=admin, json={
        "name": "Français", "description": "Langue", "levels": item["levels"][1:]})
    assert changed.status_code == 200, changed.json
    assert (changed.json["name"], changed.json["description"]) == ("Français", "Langue")
    assert len(changed.json["levels"]) == 9
    for active in (False, True):
        response = client.patch(f"{url}/status", json={"is_active": active}, headers=admin)
        assert response.json["is_active"] is active
        assert response.json["levels"] == changed.json["levels"]
    other = client.post(URL, headers=admin,
                        json={"name": "Physique", "description": None, "levels": []})
    assert other.status_code == 201 and other.json["levels"] == []
    assert_error(client.post(URL, headers=admin, json={
        "name": " FRANCAIS ", "description": None, "levels": []}), 409, "subject_name_taken")

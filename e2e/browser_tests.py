"""Browser tests: hospital settings, teacher dashboard, regressions, groups, subjects, assignments,
the public website, child sign-in and a sweep of every dashboard page.

Starts its own API on a throwaway SQLite database and serves the built frontend.
No .env file is read for secrets or the database, and nothing existing is touched.

    cd frontend && npm ci && npm run build && cd ..
    pip install playwright && playwright install chromium
    python e2e/browser_tests.py --backend-python backend/.venv/bin/python

Ports 5000 and 4173 must be free.
"""
import argparse
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:4173"
PASSWORD = "a-long-test-password"
SETTINGS = "/compte/hopital/parametres"

SEED = f"""
from flask_migrate import upgrade
from app import create_app
from app.extensions import db
from app.models import ChildProfile, Hospital, Role, TeacherProfile, User
app = create_app()
with app.app_context():
    upgrade(directory="migrations")
    def user(role, name, **identity):
        u = User(full_name=name, role=role, **identity)
        u.set_password("{PASSWORD}")
        db.session.add(u)
        return u
    user(Role.ADMIN, "Admin Test", email="admin@example.test")
    north = Hospital(user=user(Role.HOSPITAL, "Dr Nord", email="nord@example.test"),
                     institution_name="CHU Nord", phone="poste 12")
    south = Hospital(user=user(Role.HOSPITAL, "Dr Sud", email="sud@example.test"),
                     institution_name="CHU Sud", address="Oran")
    db.session.add_all([north, south,
        TeacherProfile(user=user(Role.TEACHER, "Prof Test", email="prof@example.test")),
        ChildProfile(user=user(Role.CHILD, "Amine Test", username="amine"), hospital=north,
                     school_cycle="PRIMAIRE", school_grade=3),
        TeacherProfile(user=user(Role.TEACHER, "Karim Groupe", email="karim@example.test"),
                       hospital=north),
        TeacherProfile(user=user(Role.TEACHER, "Lea Relais", email="lea@example.test"),
                       hospital=north),
        ChildProfile(user=user(Role.CHILD, "Sami Groupe", username="sami"), hospital=north,
                     school_cycle="PRIMAIRE", school_grade=2),
        ChildProfile(user=user(Role.CHILD, "Yara Groupe", username="yara", is_active=False),
                     hospital=north, school_cycle="PRIMAIRE", school_grade=2)])
    db.session.commit()
"""

parser = argparse.ArgumentParser()
parser.add_argument("--backend-python", default=sys.executable)
parser.add_argument("--screenshots", help="folder for screenshots of the settings page")
parser.add_argument("--chromium", help="use this Chromium binary instead of Playwright's own")
options = parser.parse_args()
results, page_errors = [], []


def wait_for(url):
    for _ in range(100):
        try:
            urllib.request.urlopen(url, timeout=1)
            return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"{url} did not start")


def sign_in(browser, email, width=1280):
    context = browser.new_context(viewport={"width": width, "height": 900}, base_url=BASE)
    page = context.new_page()
    page.set_default_timeout(8000)
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.goto("/connexion")
    page.get_by_label("Identifiant").fill(email)
    page.locator("input[type=password]").fill(PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    page.wait_for_url("**/compte/**")
    return page


def check(name, run):
    try:
        run()
        results.append((name, True))
        print(f"PASS  {name}")
    except Exception:
        results.append((name, False))
        print(f"FAIL  {name}\n{traceback.format_exc()}")


def field(page, name):
    return page.locator(f"#{name}")


def save(page):
    page.get_by_role("button", name="Enregistrer", exact=True).click()


def open_settings(page):
    page.goto(SETTINGS)
    expect(field(page, "institution_name")).to_be_visible()


def settings_tests(browser):
    page = sign_in(browser, "nord@example.test")
    writes = []
    page.on("request", lambda r: writes.append(r) if r.method == "PUT" else None)

    def shows_information():
        page.get_by_role("link", name="Paramètres").first.click()
        page.wait_for_url(f"**{SETTINGS}")
        info = page.get_by_label("Informations du compte")
        for text in ("nord@example.test", "Hôpital", "Actif", time.strftime("%d/%m/%Y", time.gmtime())):
            expect(info.get_by_text(text, exact=True)).to_be_visible()
        expect(field(page, "institution_name")).to_have_value("CHU Nord")
        expect(field(page, "full_name")).to_have_value("Dr Nord")
        expect(field(page, "phone")).to_have_value("poste 12")
        expect(page.locator("main input, main select, main textarea")).to_have_count(4)

    def cancel_restores():
        expect(page.get_by_role("button", name="Enregistrer", exact=True)).to_be_disabled()
        field(page, "institution_name").fill("Brouillon")
        page.get_by_role("button", name="Annuler").click()
        expect(field(page, "institution_name")).to_have_value("CHU Nord")

    def validates_before_sending():
        field(page, "institution_name").fill("  ")
        field(page, "phone").fill("abc")
        save(page)
        expect(page.get_by_text("Ce champ est obligatoire.")).to_be_visible()
        expect(page.get_by_text("Saisissez un numéro de téléphone valide.")).to_be_visible()
        assert not writes, "an invalid form was sent"
        page.get_by_role("button", name="Annuler").click()

    def keeps_stored_phone():
        field(page, "address").fill("Alger")
        save(page)
        expect(page.get_by_text("Modifications enregistrées.")).to_be_visible()
        expect(field(page, "phone")).to_have_value("poste 12")

    def saves_and_refreshes():
        field(page, "institution_name").fill("  CHU Nord Alger ")
        field(page, "full_name").fill("Nadia Benali")
        field(page, "phone").fill("+213 21 00 00 00")
        save(page)
        expect(page.get_by_text("Modifications enregistrées.")).to_be_visible()
        expect(field(page, "institution_name")).to_have_value("CHU Nord Alger")
        expect(page.get_by_test_id("hospital-name")).to_have_text("CHU Nord Alger")
        expect(page.locator("header").get_by_text("Nadia Benali")).to_be_attached()
        assert sorted(writes[-1].post_data_json) == ["address", "full_name", "institution_name", "phone"]
        page.reload()
        expect(field(page, "institution_name")).to_have_value("CHU Nord Alger")
        expect(field(page, "full_name")).to_have_value("Nadia Benali")

    def clears_optional_fields():
        field(page, "address").fill("")
        field(page, "phone").fill("")
        save(page)
        expect(page.get_by_text("Modifications enregistrées.")).to_be_visible()
        page.reload()
        expect(field(page, "address")).to_have_value("")
        expect(field(page, "phone")).to_have_value("")

    def reports_save_errors():
        page.route("**/hospital/settings", lambda route: route.fulfill(status=500, body="{}")
                   if route.request.method == "PUT" else route.continue_())
        field(page, "address").fill("Blida")
        save(page)
        expect(page.get_by_role("alert")).to_contain_text("Action impossible")
        expect(field(page, "address")).to_have_value("Blida")
        page.unroute("**/hospital/settings")
        save(page)
        expect(page.get_by_text("Modifications enregistrées.")).to_be_visible()

    def loading_then_error_then_retry():
        page.route("**/hospital/settings", lambda route: route.fulfill(status=500, body="{}"))
        page.goto(SETTINGS)
        expect(page.get_by_role("alert")).to_contain_text("Impossible de charger cette section.")
        page.unroute("**/hospital/settings")
        held = []
        page.route("**/hospital/settings", lambda route: held.append(route))
        page.get_by_role("button", name="Réessayer").click()
        expect(page.locator("main").get_by_text("Chargement…")).to_be_visible()
        page.wait_for_timeout(200)
        for route in held:  # release the held requests before removing the handler
            route.continue_()
        expect(field(page, "institution_name")).to_be_visible()
        page.unroute("**/hospital/settings")

    def responsive():
        for width, height in ((360, 740), (768, 1024), (1280, 900)):
            page.set_viewport_size({"width": width, "height": height})
            open_settings(page)
            overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            assert overflow <= 0, f"{width}px overflows by {overflow}px"
            if options.screenshots:
                page.screenshot(path=f"{options.screenshots}/parametres-{width}.png", full_page=True)

    def hospitals_see_only_themselves():
        other = sign_in(browser, "sud@example.test")
        open_settings(other)
        expect(field(other, "institution_name")).to_have_value("CHU Sud")
        expect(field(other, "address")).to_have_value("Oran")
        expect(other.get_by_text("nord@example.test")).to_have_count(0)
        other.context.close()

    def other_roles_are_redirected():
        for email, home in (("admin@example.test", "/compte/admin"), ("prof@example.test", "/compte/enseignant")):
            other = sign_in(browser, email)
            other.goto(SETTINGS)
            other.wait_for_url(f"**{home}")
            other.context.close()
        anonymous = browser.new_page(base_url=BASE)
        anonymous.goto(SETTINGS)
        anonymous.wait_for_url("**/connexion")
        anonymous.close()

    for name, run in [
        ("settings: shows account and hospital information", shows_information),
        ("settings: cancel restores saved values", cancel_restores),
        ("settings: validation blocks sending", validates_before_sending),
        ("settings: an earlier phone number does not block saving", keeps_stored_phone),
        ("settings: save persists and refreshes the header", saves_and_refreshes),
        ("settings: optional fields can be cleared", clears_optional_fields),
        ("settings: save error is shown and input kept", reports_save_errors),
        ("settings: loading, load error and retry", loading_then_error_then_retry),
        ("settings: responsive at 360, 768 and 1280px", responsive),
        ("settings: each hospital sees only itself", hospitals_see_only_themselves),
        ("settings: other roles and visitors are redirected", other_roles_are_redirected)]:
        check(name, run)
    page.context.close()


def teacher_tests(browser):
    admin = sign_in(browser, "admin@example.test")
    teacher = sign_in(browser, "prof@example.test")

    def dialog():
        return admin.get_by_role("dialog")

    def choose(name):
        field(admin, "hospital_id").select_option(label=name)

    def unassigned_teacher_sees_empty_state():
        expect(teacher.get_by_role("heading", name="Aucun établissement affecté")).to_be_visible()
        expect(teacher.get_by_test_id("hospital-name")).to_have_text("Aucun établissement affecté")
        expect(teacher.get_by_role("heading", name="Bienvenue, Prof Test")).to_be_visible()

    def admin_assigns_existing_teacher():
        admin.goto("/compte/admin/enseignants")
        expect(admin.get_by_text("Non affecté").filter(visible=True)).to_have_count(1)
        admin.get_by_role("button", name="Modifier : Prof Test").filter(visible=True).click()
        expect(field(admin, "hospital_id")).to_have_value("")
        save(admin)
        expect(dialog().get_by_text("Choisissez un établissement.")).to_be_visible()
        choose("CHU Sud")
        save(admin)
        expect(admin.get_by_role("dialog")).to_have_count(0)
        expect(admin.get_by_text("Non affecté").filter(visible=True)).to_have_count(0)
        teacher.reload()
        expect(teacher.get_by_test_id("hospital-name")).to_have_text("CHU Sud")
        expect(teacher.get_by_role("heading", name="Aucun établissement affecté")).to_have_count(0)

    def admin_changes_hospital():
        admin.get_by_role("button", name="Modifier : Prof Test").filter(visible=True).click()
        expect(field(admin, "hospital_id").locator("option:checked")).to_have_text("CHU Sud")
        choose("CHU Nord Alger")
        save(admin)
        expect(admin.get_by_role("dialog")).to_have_count(0)
        admin.get_by_role("button", name="Voir : Prof Test").filter(visible=True).click()
        expect(dialog().get_by_text("CHU Nord Alger")).to_be_visible()
        dialog().get_by_role("button", name="Fermer").click()

    def admin_creates_teacher():
        admin.get_by_role("button", name="Ajouter un enseignant").click()
        field(admin, "full_name").fill("Nouvel Enseignant")
        field(admin, "email").fill("nouveau@example.test")
        field(admin, "temporary_password").fill(PASSWORD)
        choose("CHU Sud")
        admin.get_by_role("button", name="Créer le compte").click()
        expect(admin.get_by_text("a été créé")).to_be_visible()
        new = sign_in(browser, "nouveau@example.test")
        expect(new.get_by_test_id("hospital-name")).to_have_text("CHU Sud")
        new.context.close()

    def navigation_and_pages():
        teacher.goto("/compte/enseignant")
        menu = teacher.get_by_role("navigation", name="Espace enseignant").filter(visible=True)
        for label, path, text in [("Mes groupes", "groupes", "Aucun groupe pour le moment"),
                                  ("Mon profil", "profil", "Le reste est géré par l’administrateur"),
                                  ("Paramètres", "parametres", "Mes informations personnelles"),
                                  ("Tableau de bord", "", "Bienvenue, Prof Test")]:
            menu.get_by_role("link", name=label).click()
            teacher.wait_for_url(f"**/compte/enseignant{'/' + path if path else ''}")
            expect(teacher.locator("main").get_by_text(text)).to_be_visible()
        teacher.goto("/compte/enseignant/profil")
        expect(teacher.locator("main").get_by_text("CHU Nord Alger")).to_be_visible()
        expect(teacher.locator("main input, main select, main textarea")).to_have_count(0)

    def error_and_retry():
        teacher.route("**/teacher/profile", lambda route: route.fulfill(status=500, body="{}"))
        teacher.goto("/compte/enseignant")
        expect(teacher.get_by_role("alert")).to_contain_text("Impossible de charger vos informations.")
        teacher.unroute("**/teacher/profile")
        teacher.get_by_role("button", name="Réessayer").click()
        expect(teacher.get_by_role("heading", name="Bienvenue, Prof Test")).to_be_visible()

    def responsive():
        for width, height in ((360, 740), (768, 1024), (1280, 900)):
            teacher.set_viewport_size({"width": width, "height": height})
            for path in ("", "/profil"):
                teacher.goto(f"/compte/enseignant{path}")
                expect(teacher.locator("main h2").first).to_be_visible()
                overflow = teacher.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                assert overflow <= 0, f"{width}px overflows by {overflow}px"
                if options.screenshots:
                    teacher.screenshot(path=f"{options.screenshots}/teacher{path.replace('/', '-')}-{width}.png",
                                       full_page=True)
        teacher.set_viewport_size({"width": 360, "height": 740})
        teacher.get_by_role("button", name="Ouvrir le menu").click()
        teacher.get_by_role("dialog").get_by_role("link", name="Mon profil").click()
        teacher.wait_for_url("**/profil")

    def other_roles_are_redirected():
        for email, home in (("admin@example.test", "/compte/admin"), ("sud@example.test", "/compte/hopital")):
            other = sign_in(browser, email)
            other.goto("/compte/enseignant/profil")
            other.wait_for_url(f"**{home}")
            other.context.close()
        teacher.goto("/compte/hopital/enfants")
        teacher.wait_for_url("**/compte/enseignant")

    for name, run in [("teacher: unassigned account shows the empty state", unassigned_teacher_sees_empty_state),
                      ("teacher: admin assigns an existing teacher", admin_assigns_existing_teacher),
                      ("teacher: admin changes the hospital", admin_changes_hospital),
                      ("teacher: admin creates a teacher with a hospital", admin_creates_teacher),
                      ("teacher: navigation and read-only profile", navigation_and_pages),
                      ("teacher: load error and retry", error_and_retry),
                      ("teacher: responsive layout and phone menu", responsive),
                      ("teacher: route access by role", other_roles_are_redirected)]:
        check(name, run)
    admin.context.close()
    teacher.context.close()


def teacher_settings_tests(browser):
    admin = sign_in(browser, "admin@example.test")
    teacher = sign_in(browser, "prof@example.test")
    writes = []
    teacher.on("request", lambda r: writes.append(r) if r.method == "PUT" else None)
    main = teacher.locator("main")

    def heading(name):
        return teacher.get_by_role("heading", name=name)

    def set_hospital(action):
        admin.goto("/compte/admin/hopitaux")
        admin.get_by_role("button", name=f"{action} : CHU Nord Alger").filter(visible=True).click()
        admin.get_by_role("dialog").get_by_role("button", name=action).last.click()
        expect(admin.get_by_role("dialog")).to_have_count(0)

    def open_page(slug):
        teacher.goto(f"/compte/enseignant/{slug}")

    def profile_shows_everything():
        open_page("profil")
        for term in ("Nom complet", "Nom d’utilisateur", "Adresse e-mail", "Établissement",
                     "État de l’établissement", "État du compte", "Compte créé le"):
            expect(main.get_by_text(term, exact=True)).to_be_visible()
        expect(main.get_by_text("CHU Nord Alger")).to_be_visible()
        expect(main.locator("input, select, textarea")).to_have_count(0)

    def validates_and_cancels():
        open_page("parametres")
        expect(main.locator("input, select, textarea")).to_have_count(2)
        field(teacher, "full_name").fill("  ")
        save(teacher)
        expect(main.get_by_text("Ce champ est obligatoire.")).to_be_visible()
        assert not writes, "an invalid form was sent"
        teacher.get_by_role("button", name="Annuler").click()
        expect(field(teacher, "full_name")).to_have_value("Prof Test")

    def saves_and_refreshes():
        field(teacher, "full_name").fill(" Nadia Prof ")
        field(teacher, "specialization").fill("Mathématiques")
        save(teacher)
        expect(main.get_by_text("Modifications enregistrées.")).to_be_visible()
        expect(field(teacher, "full_name")).to_have_value("Nadia Prof")
        expect(teacher.locator("header").get_by_text("Nadia Prof")).to_be_attached()
        assert sorted(writes[-1].post_data_json) == ["full_name", "specialization"]
        open_page("profil")
        expect(main.get_by_text("Mathématiques")).to_be_visible()

    def save_error():
        open_page("parametres")
        teacher.route("**/teacher/settings", lambda route: route.fulfill(status=500, body="{}"))
        field(teacher, "specialization").fill("Physique")
        save(teacher)
        expect(teacher.get_by_role("alert")).to_contain_text("Action impossible")
        expect(field(teacher, "specialization")).to_have_value("Physique")
        teacher.unroute("**/teacher/settings")

    def deactivation_while_the_form_is_open():
        open_page("parametres")
        field(teacher, "specialization").fill("Chimie")
        set_hospital("Désactiver")
        save(teacher)  # the server refuses; the page shows why
        expect(heading("Établissement désactivé")).to_be_visible()
        expect(heading("Accès bloqué")).to_be_visible()

    def inactive_pages():
        for slug in ("", "profil", "groupes", "parametres"):
            open_page(slug)
            expect(heading("Établissement désactivé")).to_be_visible()
            expect(heading("Accès bloqué")).to_have_count(1 if slug in ("groupes", "parametres") else 0)
        expect(main.locator("input")).to_have_count(0)
        open_page("")
        expect(main.get_by_role("link", name="Mes groupes")).to_have_count(0)
        open_page("profil")
        expect(main.get_by_text("Mathématiques")).to_be_visible()
        teacher.set_viewport_size({"width": 360, "height": 740})
        open_page("groupes")
        expect(heading("Accès bloqué")).to_be_visible()
        assert teacher.evaluate("document.documentElement.scrollWidth - window.innerWidth") <= 0
        if options.screenshots:
            teacher.screenshot(path=f"{options.screenshots}/teacher-blocked-360.png", full_page=True)
        teacher.set_viewport_size({"width": 1280, "height": 900})

    def reactivation_restores_access():
        open_page("profil")
        set_hospital("Activer")
        teacher.get_by_role("navigation", name="Espace enseignant").filter(visible=True) \
            .get_by_role("link", name="Paramètres").click()  # no reload
        expect(field(teacher, "full_name")).to_be_visible()
        expect(heading("Établissement désactivé")).to_have_count(0)
        if options.screenshots:
            teacher.screenshot(path=f"{options.screenshots}/teacher-settings-1280.png", full_page=True)

    def unassigned_pages():
        teacher.route("**/teacher/profile", lambda route: route.fulfill(json={
            "full_name": "Nadia Prof", "email": "prof@example.test", "is_active": True,
            "created_at": "2026-01-01", "specialization": None, "hospital": None}))
        for slug in ("profil", "groupes", "parametres"):
            open_page(slug)
            expect(heading("Aucun établissement affecté")).to_be_visible()
            expect(heading("Accès bloqué")).to_have_count(0 if slug == "profil" else 1)
        teacher.unroute("**/teacher/profile")

    for name, run in [("teacher settings: profile is complete and read-only", profile_shows_everything),
                      ("teacher settings: validation and cancel", validates_and_cancels),
                      ("teacher settings: save refreshes header and profile", saves_and_refreshes),
                      ("teacher settings: save error is shown and input kept", save_error),
                      ("teacher settings: deactivation while editing", deactivation_while_the_form_is_open),
                      ("teacher settings: inactive hospital warning and blocking", inactive_pages),
                      ("teacher settings: reactivation restores access", reactivation_restores_access),
                      ("teacher settings: unassigned warning and blocking", unassigned_pages)]:
        check(name, run)
    admin.context.close()
    teacher.context.close()


def hospital_regressions(browser):
    page = sign_in(browser, "nord@example.test")

    def overview():
        page.goto("/compte/hopital")
        expect(page.get_by_role("heading", name="Statistiques")).to_be_visible()
        expect(page.get_by_text("Enfants par année scolaire")).to_be_visible()
        expect(page.get_by_role("alert")).to_have_count(0)

    def register():
        page.goto("/compte/hopital/enfants/nouveau")
        field(page, "full_name").fill("Lina Essai")
        field(page, "cycle").select_option("CEM")
        expect(field(page, "grade").locator("option")).to_have_count(5)  # four years + placeholder
        field(page, "grade").select_option("2")
        field(page, "username").fill("lina.essai")
        field(page, "temporary_password").fill(PASSWORD)
        field(page, "consent").check()
        page.get_by_role("button", name="Inscrire l’enfant").click()
        expect(page.get_by_role("status").filter(has_text="est créé")).to_be_visible()

    def list_search_details_edit_status():
        page.goto("/compte/hopital/enfants")
        page.get_by_placeholder("Nom ou identifiant").fill("lina")
        expect(page.get_by_text("1 enfant", exact=True)).to_be_visible()
        page.get_by_role("link", name="Voir : Lina Essai").filter(visible=True).click()
        expect(page.get_by_text("Confirmé le")).to_be_visible()
        page.get_by_role("button", name="Modifier les informations").click()
        field(page, "edit-full_name").fill("Lina Modifiée")
        save(page)
        expect(page.get_by_role("heading", name="Lina Modifiée")).to_be_visible()
        page.get_by_role("button", name="Désactiver le compte").click()
        page.get_by_role("dialog").get_by_role("button", name="Désactiver le compte").click()
        expect(page.get_by_role("button", name="Activer le compte")).to_be_visible()

    def placeholder_and_sign_out():
        page.goto("/compte/hopital/etablissement")
        expect(page.get_by_role("heading", name="Bientôt disponible")).to_be_visible()
        page.get_by_role("button", name="Se déconnecter").filter(visible=True).click()
        expect(page.get_by_role("button", name="Se déconnecter")).to_have_count(0)

    for name, run in [("hospital: overview and statistics", overview),
                      ("hospital: register a child", register),
                      ("hospital: search, profile, edit and deactivate", list_search_details_edit_status),
                      ("hospital: placeholder page and sign out", placeholder_and_sign_out)]:
        check(name, run)
    page.context.close()


def admin_regressions(browser):
    page = sign_in(browser, "admin@example.test")

    def visit(slug, text):
        def run():
            page.goto(f"/compte/admin/{slug}")
            expect(page.locator("main").get_by_text(text).filter(visible=True).first).to_be_visible()
            page.wait_for_load_state("networkidle")
            expect(page.get_by_role("alert")).to_have_count(0)
        return run

    for slug, text in [("", "CHU"), ("hopitaux", "CHU Nord Alger"), ("enseignants", "Nadia Prof"),
                       ("enfants", "Amine Test"), ("utilisateurs", "nord@example.test"),
                       ("parametres", "Informations de la plateforme")]:
        if slug == "":
            text = "Hôpitaux"
        check(f"admin: {slug or 'overview'} page loads with data", visit(slug, text))

    def edit_hospital():
        page.goto("/compte/admin/hopitaux")
        page.get_by_role("button", name="Modifier : CHU Sud").filter(visible=True).click()
        field(page, "address").fill("Constantine")
        save(page)
        expect(page.get_by_role("dialog")).to_have_count(0)

    def platform_settings():
        page.goto("/compte/admin/parametres")
        field(page, "platform_name").fill("EduKid DZ")
        page.get_by_role("region", name="Informations de la plateforme").get_by_role(
            "button", name="Enregistrer").click()
        expect(page.get_by_text("Modifications enregistrées.")).to_be_visible()

    check("admin: edit a hospital", edit_hospital)
    check("admin: save platform settings", platform_settings)
    page.context.close()


def group_tests(browser):
    hospital = sign_in(browser, "nord@example.test")
    main = hospital.locator("main")
    dialog = hospital.get_by_role("dialog")
    button = lambda name: hospital.get_by_role("button", name=name, exact=True)
    heading = lambda name: hospital.get_by_role("heading", name=name, exact=True)
    urls = {}

    def set_teacher(email, active):
        api = "http://127.0.0.1:5000/api/v1"
        request = hospital.context.request
        token = request.post(f"{api}/auth/login", data={
            "email": "admin@example.test", "password": PASSWORD}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        found = request.get(f"{api}/admin/users?q={email}", headers=headers).json()["items"]
        assert request.patch(f"{api}/admin/users/{found[0]['id']}/status", headers=headers,
                             data={"is_active": active}).ok

    def create(name, teacher, grade="2"):
        hospital.goto("/compte/hopital/groupes")
        button("Créer un groupe").click()
        field(hospital, "group-name").fill(name)
        choose(teacher)
        field(hospital, "group-grade").select_option(grade)
        button("Créer le groupe").click()

    def choose(teacher):
        select = field(hospital, "group-teacher")
        option = select.locator("option", has_text=teacher)
        expect(option).to_have_count(1)
        select.select_option(option.get_attribute("value"))

    def create_and_refuse_duplicate():
        hospital.goto("/compte/hopital/groupes")
        expect(heading("Aucun groupe pour le moment")).to_be_visible()
        create("Les Étoiles", "Karim Groupe")
        expect(heading("Les Étoiles")).to_be_visible()
        expect(main.get_by_text("Ce groupe est vide.")).to_be_visible()
        urls["stars"] = hospital.url
        create("  les   etoiles ", "Karim Groupe")
        expect(dialog.get_by_text("porte déjà ce nom")).to_be_visible()

    def add_children():
        hospital.goto(urls["stars"])
        button("Ajouter des enfants").click()
        expect(dialog.get_by_text("Amine Test")).to_have_count(0)  # another level
        button("Ajouter : Sami Groupe").click()
        button("Ajouter : Yara Groupe").click()
        expect(dialog.get_by_text("Aucun enfant non affecté à ce niveau.")).to_be_visible()
        button("Terminer").click()
        members = hospital.get_by_role("list", name="Membres du groupe")
        expect(members.get_by_role("listitem")).to_have_count(2)
        expect(members.get_by_role("listitem").filter(has_text="Yara")).to_contain_text("Inactif")
        expect(button("Supprimer le groupe")).to_be_disabled()

    def children_list_and_locked_level():
        hospital.goto("/compte/hopital/enfants")
        hospital.get_by_label("Filtrer par groupe").select_option("none")
        expect(main.get_by_text("Amine Test").filter(visible=True)).to_be_visible()
        expect(main.get_by_text("Sami Groupe")).to_have_count(0)
        expect(main.locator("table, ul").get_by_text("Non affecté").filter(visible=True).first).to_be_visible()
        hospital.get_by_label("Filtrer par groupe").select_option(label="Les Étoiles")
        hospital.get_by_role("link", name="Voir : Sami Groupe").filter(visible=True).click()
        button("Modifier les informations").click()
        expect(field(hospital, "edit-grade")).to_be_disabled()
        expect(field(hospital, "edit-cycle")).to_be_disabled()
        button("Annuler").click()

    def move_remove_and_assign():
        create("Les Lunes", "Lea Relais")
        expect(heading("Les Lunes")).to_be_visible()
        urls["moons"] = hospital.url
        hospital.goto(urls["stars"])
        button("Déplacer : Sami Groupe").click()
        select = dialog.locator("select")
        select.select_option(select.locator("option", has_text="Les Lunes").get_attribute("value"))
        button("Confirmer").click()
        expect(hospital.get_by_role("status").filter(has_text="Les Lunes")).to_be_visible()
        button("Retirer : Yara Groupe").click()
        dialog.get_by_role("button", name="Retirer", exact=True).click()
        expect(main.get_by_text("Ce groupe est vide.")).to_be_visible()
        hospital.goto("/compte/hopital/enfants?q=yara")
        hospital.get_by_role("link", name="Voir : Yara Groupe").filter(visible=True).click()
        expect(main.get_by_text("Non affecté")).to_be_visible()
        button("Affecter à un groupe").click()
        select = dialog.locator("select")
        select.select_option(select.locator("option", has_text="Les Étoiles").get_attribute("value"))
        button("Confirmer").click()
        expect(main.get_by_role("link", name="Les Étoiles")).to_be_visible()
        button("Retirer du groupe").click()
        dialog.get_by_role("button", name="Retirer", exact=True).click()
        expect(main.get_by_text("Non affecté")).to_be_visible()

    def teacher_reads_only():
        lea = sign_in(browser, "lea@example.test")
        lea.goto("/compte/enseignant/groupes")
        expect(lea.locator("main").get_by_text("Les Étoiles")).to_have_count(0)
        lea.locator("main").get_by_role("link").filter(has_text="Les Lunes").click()
        members = lea.get_by_role("list", name="Enfants du groupe")
        expect(members).to_contain_text("Sami Groupe")
        expect(members).to_contain_text("2AP")
        expect(members).to_contain_text("Actif")
        expect(lea.locator("main").get_by_text("sami", exact=True)).to_have_count(0)
        expect(lea.locator("main button, main input, main select")).to_have_count(0)
        lea.goto("/compte/enseignant/groupes/" + urls["stars"].rsplit("/", 1)[1])
        expect(lea.get_by_role("alert")).to_have_text("Ce groupe est introuvable.")
        lea.set_viewport_size({"width": 360, "height": 740})
        for path in ("/compte/enseignant/groupes",
                     "/compte/enseignant/groupes/" + urls["moons"].rsplit("/", 1)[1]):
            lea.goto(path)
            expect(lea.locator("main h2").first).to_be_visible()
            assert lea.evaluate("document.documentElement.scrollWidth - window.innerWidth") <= 0
        if options.screenshots:
            lea.screenshot(path=f"{options.screenshots}/group-teacher-360.png", full_page=True)
        lea.context.close()

    def admin_cannot_move_teacher_with_groups():
        admin = sign_in(browser, "admin@example.test")
        admin.goto("/compte/admin/enseignants")
        admin.get_by_role("button", name="Modifier : Lea Relais").filter(visible=True).click()
        option = field(admin, "hospital_id").locator("option", has_text="CHU Sud")
        expect(option).to_have_count(1)
        field(admin, "hospital_id").select_option(option.get_attribute("value"))
        save(admin)
        expect(admin.get_by_role("dialog")).to_contain_text("a encore des groupes")
        admin.context.close()

    def inactive_teacher():
        set_teacher("lea@example.test", False)
        hospital.goto(urls["moons"])
        expect(main.get_by_text("Enseignant inactif")).to_be_visible()
        expect(button("Ajouter des enfants")).to_be_disabled()
        expect(hospital.get_by_role("list", name="Membres du groupe")).to_contain_text("Sami Groupe")
        hospital.goto("/compte/hopital/enfants?q=yara")
        hospital.get_by_role("link", name="Voir : Yara Groupe").filter(visible=True).click()
        button("Affecter à un groupe").click()
        expect(dialog.locator("option", has_text="Les Lunes")).to_be_disabled()
        button("Annuler").click()
        hospital.goto(urls["moons"])
        button("Modifier le groupe").click()
        choose("Karim Groupe")
        save(hospital)
        expect(button("Ajouter des enfants")).to_be_enabled()
        set_teacher("lea@example.test", True)

    def responsive_and_delete():
        for width in (360, 768, 1280):
            hospital.set_viewport_size({"width": width, "height": 900})
            for name, url in (("list", "/compte/hopital/groupes"), ("detail", urls["moons"]),
                              ("children", "/compte/hopital/enfants")):
                hospital.goto(url)
                expect(main.locator("h2, table").filter(visible=True).first).to_be_visible()
                hospital.wait_for_load_state("networkidle")
                extra = hospital.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                assert extra <= 0, f"{name} at {width}px overflows by {extra}px"
                if options.screenshots:
                    hospital.screenshot(path=f"{options.screenshots}/group-{name}-{width}.png",
                                        full_page=True)
        hospital.goto(urls["stars"])
        button("Supprimer le groupe").click()
        dialog.get_by_role("button", name="Supprimer", exact=True).click()
        hospital.wait_for_url("**/compte/hopital/groupes")
        expect(main.get_by_text("1 groupe", exact=True)).to_be_visible()

    for name, run in [("groups: create and refuse a duplicate name", create_and_refuse_duplicate),
                      ("groups: add children, inactive one stays marked", add_children),
                      ("groups: children filter and locked level", children_list_and_locked_level),
                      ("groups: move, remove and assign", move_remove_and_assign),
                      ("groups: teacher has a read-only view of own groups", teacher_reads_only),
                      ("groups: admin cannot move a teacher with groups",
                       admin_cannot_move_teacher_with_groups),
                      ("groups: inactive teacher takes no new child", inactive_teacher),
                      ("groups: responsive layout and delete", responsive_and_delete)]:
        check(name, run)
    hospital.context.close()


def subject_tests(browser):
    page = sign_in(browser, "admin@example.test")
    dialog = page.get_by_role("dialog")
    table = page.get_by_role("table")

    def row(name):
        return table.get_by_role("row").filter(has=page.get_by_role("rowheader", name=name))

    def french_is_configured_and_editable():
        page.get_by_role("link", name="Matières").first.click()
        french = row("French")
        for code in ("3AP", "4AP", "5AP", "1AM", "2AM", "3AM", "4AM", "1AS", "2AS", "3AS"):
            expect(french.get_by_text(code, exact=True)).to_be_visible()
        for code in ("1AP", "2AP"):
            expect(french.get_by_text(code, exact=True)).to_have_count(0)
        page.get_by_role("button", name="Modifier : French").click()
        field(page, "name").fill("Français")
        field(page, "description").fill("Langue française")
        dialog.get_by_label("5AP").uncheck()
        dialog.get_by_label("2AP").check()
        save(page)
        expect(page.get_by_text("a été mise à jour")).to_be_visible()
        french = row("Français")
        expect(french.get_by_text("2AP", exact=True)).to_be_visible()
        expect(french.get_by_text("5AP", exact=True)).to_have_count(0)
        page.get_by_role("button", name="Voir : Français").click()
        expect(dialog.get_by_text("Langue française")).to_be_visible()
        dialog.get_by_role("button", name="Désactiver").click()
        dialog.get_by_role("button", name="Désactiver la matière").click()
        expect(row("Français").get_by_text("Inactive", exact=True)).to_be_visible()
        page.reload()
        expect(row("Français").get_by_text("2AP", exact=True)).to_be_visible()
        page.get_by_role("button", name="Activer : Français").click()
        dialog.get_by_role("button", name="Activer la matière").click()
        expect(row("Français").get_by_text("Active", exact=True)).to_be_visible()

    def create_and_refuse_duplicate():
        page.get_by_role("button", name="Ajouter une matière").click()
        dialog.get_by_role("button", name="Créer la matière").click()
        expect(dialog.get_by_text("Ce champ est obligatoire.")).to_be_visible()
        field(page, "name").fill("Éducation civique")
        dialog.get_by_role("group", name="CEM").get_by_role("button", name="Tout sélectionner").click()
        dialog.get_by_label("2AS").check()
        dialog.get_by_role("button", name="Créer la matière").click()
        expect(page.get_by_text("a été créée")).to_be_visible()
        for code in ("1AM", "4AM", "2AS"):
            expect(row("Éducation civique").get_by_text(code, exact=True)).to_be_visible()
        page.get_by_role("button", name="Ajouter une matière").click()
        field(page, "name").fill("  education   CIVIQUE ")
        dialog.get_by_role("button", name="Créer la matière").click()
        expect(dialog.get_by_text("Une matière porte déjà ce nom")).to_be_visible()
        dialog.get_by_role("button", name="Annuler").click()

    def view_edit_status_search():
        page.get_by_role("button", name="Voir : Éducation civique").click()
        expect(dialog.get_by_text("Non renseignée")).to_be_visible()
        dialog.get_by_role("button", name="Modifier").click()
        expect(dialog.get_by_label("2AS")).to_be_checked()
        dialog.get_by_label("2AS").uncheck()
        field(page, "description").fill("Citoyenneté")
        save(page)
        expect(page.get_by_text("a été mise à jour")).to_be_visible()
        expect(row("Éducation civique").get_by_text("2AS", exact=True)).to_have_count(0)
        page.get_by_role("button", name="Désactiver : Éducation civique").click()
        dialog.get_by_role("button", name="Désactiver la matière").click()
        expect(table.get_by_text("Inactive", exact=True)).to_be_visible()
        page.get_by_role("button", name="Actives", exact=True).click()
        expect(table.get_by_role("rowheader")).to_have_count(1)
        expect(row("Français")).to_be_visible()
        page.get_by_role("button", name="Inactives", exact=True).click()
        page.get_by_placeholder("Rechercher une matière").fill("EDUCATION")
        expect(table.get_by_role("rowheader")).to_have_count(1)
        page.get_by_role("button", name="Activer : Éducation civique").click()
        dialog.get_by_role("button", name="Activer la matière").click()
        expect(page.get_by_text("est activée")).to_be_visible()

    def load_error_and_small_screen():
        phone = sign_in(browser, "admin@example.test", width=360)
        phone.route("**/api/v1/admin/subjects?*", lambda route: route.abort())
        phone.get_by_role("button", name="Ouvrir le menu").click()
        phone.get_by_role("link", name="Matières").filter(visible=True).click()
        expect(phone.get_by_text("Impossible de charger les matières.")).to_be_visible()
        phone.unroute("**/api/v1/admin/subjects?*")
        phone.get_by_role("button", name="Réessayer").click()
        expect(phone.get_by_role("heading", name="Éducation civique")).to_be_visible()
        assert phone.evaluate("document.documentElement.scrollWidth") <= 360
        phone.get_by_role("button", name="Modifier : Éducation civique").click()
        expect(phone.get_by_role("dialog")).to_be_visible()
        assert phone.evaluate("document.querySelector('dialog').scrollWidth <= document.querySelector('dialog').clientWidth")
        if options.screenshots:
            phone.screenshot(path=f"{options.screenshots}/matieres-mobile.png")
            phone.get_by_role("button", name="Fermer").click()
            desktop = sign_in(browser, "admin@example.test")
            desktop.get_by_role("link", name="Matières").first.click()
            expect(desktop.get_by_role("table")).to_be_visible()
            desktop.screenshot(path=f"{options.screenshots}/matieres-desktop.png")
            desktop.context.close()
        phone.context.close()

    for name, run in [("subjects: French is configured, editable and can be deactivated",
                       french_is_configured_and_editable),
                      ("subjects: create, validation and duplicate name", create_and_refuse_duplicate),
                      ("subjects: view, edit, status, filter and search", view_edit_status_search),
                      ("subjects: load error, retry and phone layout", load_error_and_small_screen)]:
        check(name, run)
    page.context.close()


def api(method, path, data=None, token=None):
    """Sets up this section's own accounts, whatever earlier tests changed."""
    request = urllib.request.Request(
        f"http://127.0.0.1:5000/api/v1{path}", method=method,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Content-Type": "application/json",
                 **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read() or "null")


def assignment_tests(browser):
    token = api("POST", "/auth/login", {"email": "admin@example.test", "password": PASSWORD})["access_token"]

    def make(path, email, name, **extra):
        return api("POST", f"/admin/{path}", {
            "full_name": name, "email": email, "temporary_password": PASSWORD, **extra}, token)

    a = make("hospitals", "aff-a@example.test", "Dr A", institution_name="CHU Affectation A")
    b = make("hospitals", "aff-b@example.test", "Dr B",
             institution_name="Centre Hospitalo-Universitaire au nom particulièrement long B")
    teacher = make("teachers", "aff-t@example.test", "Nadia Affectation", hospital_id=a["id"],
                   specialization=None)
    make("teachers", "aff-u@example.test", "Omar Voisin", hospital_id=b["id"], specialization=None)
    subject = api("POST", "/admin/subjects", {
        "name": "Sciences naturelles et de la vie", "description": None,
        "levels": [{"school_cycle": "PRIMAIRE", "school_grade": g} for g in (3, 4, 5)]}, token)

    admin = sign_in(browser, "admin@example.test")
    rows = lambda page: page.get_by_role("list", name="Affectations").get_by_role("listitem")
    dialog = admin.get_by_role("dialog")

    def open_form():
        admin.get_by_role("button", name="Affecter une matière").click()
        dialog.locator("select").nth(0).select_option(label="Nadia Affectation — CHU Affectation A")
        dialog.locator("select").nth(1).select_option(str(subject["id"]))

    def create_and_no_duplicate():
        admin.goto("/compte/admin/affectations")
        open_form()
        dialog.get_by_role("checkbox", name="3AP").check()
        dialog.get_by_role("checkbox", name="4AP").check()
        dialog.get_by_role("button", name="Affecter", exact=True).click()
        expect(dialog).to_have_count(0)
        expect(rows(admin)).to_have_count(2)
        open_form()
        expect(dialog.get_by_role("checkbox", name="3AP")).to_be_disabled()
        expect(dialog.get_by_role("checkbox", name="5AP")).to_be_enabled()
        dialog.get_by_role("button", name="Annuler").click()

    def edit_and_filter():
        admin.get_by_role("button", name="Modifier : Nadia Affectation, Sciences naturelles et de la vie, 4AP").click()
        dialog.get_by_role("radio", name="5AP").check()
        dialog.get_by_role("button", name="Enregistrer").click()
        expect(admin.get_by_text("L’affectation a été modifiée.")).to_be_visible()
        level = admin.get_by_role("combobox", name="Niveau scolaire")
        level.select_option("5AP")
        expect(rows(admin)).to_have_count(1)
        level.select_option("CEM")
        expect(admin.get_by_text("Aucune affectation ne correspond à ces filtres.")).to_be_visible()
        admin.get_by_role("button", name="Effacer les filtres").click()
        admin.get_by_role("searchbox", name="Rechercher un enseignant").fill("voisin")
        expect(admin.get_by_text("Aucune affectation ne correspond à ces filtres.")).to_be_visible()
        admin.get_by_role("button", name="Effacer les filtres").click()
        admin.get_by_role("combobox", name="Matière").select_option(str(subject["id"]))
        expect(rows(admin)).to_have_count(2)

    def teacher_record():
        admin.goto("/compte/admin/enseignants")
        admin.get_by_role("searchbox").fill("Nadia Affectation")
        admin.get_by_role("button", name="Voir : Nadia Affectation").filter(visible=True).click()
        expect(dialog.get_by_text("Sciences naturelles et de la vie")).to_be_visible()
        expect(dialog.get_by_text("3AP — 3e année primaire")).to_be_visible()
        dialog.get_by_role("link", name="Gérer les affectations").click()
        expect(admin.get_by_text("Affichage limité à un enseignant : Nadia Affectation.")).to_be_visible()

    def hospital_view():
        own = sign_in(browser, "aff-a@example.test")
        own.goto("/compte/hopital/affectations")
        expect(rows(own)).to_have_count(2)
        expect(own.locator("main").get_by_role("button")).to_have_count(0)
        other = sign_in(browser, "aff-b@example.test")
        other.goto("/compte/hopital/affectations")
        expect(other.get_by_text("Aucune matière n’est encore affectée à vos enseignants.")).to_be_visible()
        own.context.close()
        other.context.close()

    def teacher_view_and_inactive_subject():
        page = sign_in(browser, "aff-t@example.test")
        page.get_by_role("link", name="Mes matières").first.click()
        main = page.locator("main")
        expect(main.get_by_text("3AP — 3e année primaire")).to_be_visible()
        expect(main.locator("button, input, select")).to_have_count(0)
        api("PATCH", f"/admin/subjects/{subject['id']}/status", {"is_active": False}, token)
        page.reload()
        expect(main.get_by_text("Matière inactive")).to_have_count(2)
        api("PATCH", f"/admin/subjects/{subject['id']}/status", {"is_active": True}, token)
        page.context.close()

    def transfer():
        api("PUT", f"/admin/teachers/{teacher['id']}", {
            "full_name": "Nadia Affectation", "email": "aff-t@example.test",
            "specialization": None, "hospital_id": b["id"]}, token)
        for email, count in (("aff-a@example.test", 0), ("aff-b@example.test", 2)):
            page = sign_in(browser, email)
            page.goto("/compte/hopital/affectations")
            expect(page.get_by_role("searchbox")).to_be_visible()
            expect(page.locator("main [role=status]")).to_have_count(0)
            expect(rows(page)).to_have_count(count)
            page.context.close()

    def layouts():
        for email, path, menu, ready in (
                ("admin@example.test", "/compte/admin/affectations", "Affectations", "Nadia Affectation"),
                ("aff-b@example.test", "/compte/hopital/affectations", "Matières", "Nadia Affectation"),
                ("aff-t@example.test", "/compte/enseignant/matieres", "Mes matières",
                 "Sciences naturelles et de la vie")):
            for width in (360, 768, 1280):
                page = sign_in(browser, email, width=width)
                if width == 360:  # through the phone menu
                    page.get_by_role("button", name="Ouvrir le menu").click()
                    page.get_by_role("link", name=menu, exact=True).filter(visible=True).click()
                else:
                    page.goto(path)
                expect(page.locator("main").get_by_text(ready).first).to_be_visible()
                overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                assert overflow <= 0, (path, width, overflow)
                if options.screenshots:
                    page.screenshot(path=f"{options.screenshots}/aff-{path.split('/')[2]}-{width}.png", full_page=True)
                if width == 360 and path.startswith("/compte/admin"):
                    page.get_by_role("button", name="Affecter une matière").click()
                    form = page.get_by_role("dialog")
                    form.locator("select").nth(1).select_option(str(subject["id"]))
                    expect(form.get_by_role("checkbox", name="3AP")).to_be_visible()
                    assert page.evaluate("[...document.querySelectorAll('dialog[open]')].every(d => d.scrollWidth <= d.clientWidth)")
                    if options.screenshots:
                        page.screenshot(path=f"{options.screenshots}/aff-form-360.png")
                page.context.close()

    def remove():
        admin.goto("/compte/admin/affectations")
        expect(rows(admin)).to_have_count(2)
        admin.get_by_role("button", name="Retirer : Nadia Affectation, Sciences naturelles et de la vie, 5AP").click()
        dialog.get_by_role("button", name="Retirer").click()
        expect(rows(admin)).to_have_count(1)

    for name, run in [("assignments: admin creates, duplicates are blocked", create_and_no_duplicate),
                      ("assignments: admin edits and filters", edit_and_filter),
                      ("assignments: teacher record and link", teacher_record),
                      ("assignments: hospital read-only and isolated", hospital_view),
                      ("assignments: teacher read-only, inactive subject flagged", teacher_view_and_inactive_subject),
                      ("assignments: transfer moves visibility", transfer),
                      ("assignments: layouts at 360, 768 and 1280px", layouts),
                      ("assignments: admin removes", remove)]:
        check(name, run)
    admin.context.close()


def integration_tests(browser):
    """Public website, child sign-in, the hospital's teacher list and a sweep of every page."""
    problems, pending = [], set()

    def watch(page):
        def console(message):
            url = (message.location or {}).get("url", "")
            # A reload keeps no access token: the first /auth/me answers 401, then the
            # app refreshes it. Any other error counts.
            if message.type == "error" and not url.endswith("/api/v1/auth/me"):
                problems.append(f"console: {page.url}: {message.text}")
        page.on("console", console)
        page.on("response", lambda r: r.status >= 400
                and not (r.status == 401 and r.url.endswith("/api/v1/auth/me"))
                and problems.append(f"{r.status} {r.url}"))
        page.on("requestfailed", lambda r: r.failure != "net::ERR_ABORTED"
                and problems.append(f"{r.failure} {r.url}"))
        page.on("request", lambda r: pending.add(r))
        for done in ("requestfinished", "requestfailed"):
            page.on(done, lambda r: pending.discard(r))
        # Fonts are external: keep the run independent of the network.
        page.route("https://fonts.googleapis.com/**",
                   lambda route: route.fulfill(body="", content_type="text/css"))

    def sweep(page, path, width, name):
        page.wait_for_timeout(600)  # let the page being left finish its requests
        pending.clear()
        page.goto(path)
        for _ in range(3):  # quiet three times in a row
            page.wait_for_timeout(150)
            for _ in range(60):
                if not pending:
                    break
                page.wait_for_timeout(100)
        assert not pending, (path, [r.url for r in pending])
        expect(page.locator("main")).to_be_visible()
        expect(page.locator("main [role=status]", has_text="Chargement")).to_have_count(0)
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 0, (path, width, overflow)
        if options.screenshots:
            page.screenshot(path=f"{options.screenshots}/{name}-{width}.png", full_page=True)

    def public_pages():
        for width in (360, 768, 1280):
            context = browser.new_context(viewport={"width": width, "height": 900}, base_url=BASE)
            page = context.new_page()
            watch(page)
            for path, name in (("/", "home"), ("/a-propos", "about"), ("/contact", "contact"),
                               ("/connexion", "login")):
                sweep(page, path, width, name)
            page.goto("/")
            for grades in ("1AP · 2AP · 3AP · 4AP · 5AP", "1AM · 2AM · 3AM · 4AM", "1AS · 2AS · 3AS"):
                expect(page.get_by_text(grades)).to_be_visible()
            expect(page.get_by_text("Bientôt", exact=True)).to_have_count(3)
            page.goto("/contact")
            if width == 360:
                page.get_by_role("button", name="Menu").click()
                page.get_by_role("link", name="À propos").first.click()
                expect(page.get_by_role("heading", name="À propos d’EduKid")).to_be_visible()
            context.close()

    def child_sign_in():
        for width in (360, 768, 1280):
            page = sign_in(browser, "amine", width=width)
            watch(page)
            expect(page.get_by_role("heading", name="Bonjour, Amine Test")).to_be_visible()
            sweep(page, "/compte/enfant", width, "child")
            page.goto("/compte/admin")
            page.wait_for_url("**/compte/enfant")
            page.context.close()

    def hospital_teachers():
        page = sign_in(browser, "nord@example.test")
        watch(page)
        page.goto("/compte/hopital/enseignants")
        teachers = page.get_by_role("list", name="Enseignants")
        expect(teachers.get_by_role("heading", name="Karim Groupe")).to_be_visible()
        page.get_by_label("Rechercher un enseignant").fill("karim")
        expect(teachers.get_by_role("heading", level=2)).to_have_count(1)
        page.get_by_label("Rechercher un enseignant").fill("zzz")
        expect(page.get_by_text("Aucun enseignant ne correspond à ces filtres.")).to_be_visible()
        page.get_by_label("Rechercher un enseignant").fill("")
        page.get_by_label("État du compte").select_option("active")
        expect(teachers.get_by_role("heading", name="Karim Groupe")).to_be_visible()
        expect(page.locator("main").get_by_role("button", name="Modifier")).to_have_count(0)
        page.context.close()
        other = sign_in(browser, "sud@example.test")
        watch(other)
        sweep(other, "/compte/hopital/enseignants", 1280, "other-hospital")
        expect(other.get_by_text("Karim Groupe")).to_have_count(0)
        other.context.close()

    def assign_subject_to_karim():
        def call(path, token=None, body=None):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            data = json.dumps(body).encode() if body else None
            request = urllib.request.Request("http://127.0.0.1:5000/api/v1" + path, data, headers)
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.load(response)

        token = call("/auth/login", body={"email": "admin@example.test",
                                           "password": PASSWORD})["access_token"]
        teacher = call("/admin/teachers?q=karim@example.test", token)["items"][0]
        level = [{"school_cycle": "PRIMAIRE", "school_grade": 3}]
        subject = call("/admin/subjects", token, {"name": "Lecture integration",
                       "description": None, "levels": level})
        call("/admin/assignments", token, {"teacher_id": teacher["id"], "subject_id": subject["id"],
             "levels": level})
        page = sign_in(browser, "nord@example.test", width=360)
        watch(page)
        sweep(page, "/compte/hopital/enseignants", 360, "teacher-with-subject")
        card = page.get_by_role("list", name="Enseignants").locator(":scope > li").filter(
            has_text="Karim Groupe")
        expect(card.get_by_role("heading", name="Lecture integration")).to_be_visible()
        expect(card.get_by_text("3AP")).to_be_visible()
        page.context.close()

    def hospital_teachers_load_error():
        page = sign_in(browser, "nord@example.test")
        pattern = "**/api/v1/hospital/teachers*"
        page.route(pattern, lambda route: route.abort())
        page.goto("/compte/hopital/enseignants")
        expect(page.get_by_text("Impossible de charger les enseignants.")).to_be_visible()
        page.unroute(pattern)
        page.get_by_role("button", name="Réessayer").click()
        expect(page.get_by_role("list", name="Enseignants")).to_be_visible()
        page.context.close()

    def every_dashboard_page():
        for email, home, slugs in (
                ("admin@example.test", "/compte/admin", ("", "hopitaux", "enseignants", "enfants",
                 "matieres", "affectations", "utilisateurs", "parametres")),
                ("nord@example.test", "/compte/hopital", ("", "enfants", "enfants/nouveau",
                 "enseignants", "groupes", "affectations", "etablissement", "parametres")),
                ("karim@example.test", "/compte/enseignant", ("", "groupes", "matieres",
                 "profil", "parametres"))):
            for width in (360, 768, 1280):
                page = sign_in(browser, email, width=width)
                watch(page)
                for slug in slugs:
                    sweep(page, f"{home}/{slug}".rstrip("/"), width,
                          f"all-{home.split('/')[2]}-{slug.replace('/', '-') or 'home'}")
                page.context.close()

    def first_primary_years():
        admin = sign_in(browser, "admin@example.test")
        hospital = sign_in(browser, "nord@example.test")
        teacher = sign_in(browser, "karim@example.test")
        for page in (admin, hospital, teacher):
            watch(page)
        codes = ["1AP", "2AP", "3AP", "4AP", "5AP"]
        labels = [f"{code} — {n}{'re' if n == 1 else 'e'} année primaire"
                  for n, code in enumerate(codes, 1)]
        dialog = admin.get_by_role("dialog")

        admin.goto("/compte/admin/matieres")
        admin.get_by_role("button", name="Ajouter une matière").click()
        field(admin, "name").fill("Premieres annees")
        for code in codes:
            expect(dialog.get_by_label(code)).to_be_visible()
        dialog.get_by_label("1AP").check()
        dialog.get_by_label("2AP").check()
        dialog.get_by_role("button", name="Créer la matière").click()
        expect(dialog).to_have_count(0)

        hospital.goto("/compte/hopital/enfants/nouveau")
        field(hospital, "cycle").select_option("PRIMAIRE")
        expect(field(hospital, "grade").locator("option")).to_have_text(["Choisir…", *labels])

        def api(path, token=None, body=None, method=None):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            data = json.dumps(body).encode() if body else None
            request = urllib.request.Request("http://127.0.0.1:5000/api/v1" + path, data, headers,
                                             method=method)
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.load(response)

        def login(email):
            return api("/auth/login", body={"email": email, "password": PASSWORD})["access_token"]

        admin_token, hospital_token = login("admin@example.test"), login("nord@example.test")
        karim = api("/admin/teachers?q=karim@example.test", admin_token)["items"][0]["id"]

        # The admin assigns the subject at both levels through the form.
        admin.goto("/compte/admin/affectations")
        admin.get_by_role("button", name="Affecter une matière").click()
        dialog.locator("select").nth(0).select_option(str(karim))
        dialog.locator("select").nth(1).select_option(label="Premieres annees")
        dialog.get_by_label("1AP").check()
        dialog.get_by_label("2AP").check()
        dialog.get_by_role("button", name="Affecter", exact=True).click()
        expect(dialog).to_have_count(0)

        # The hospital creates a child and a group for each year.
        for year in (1, 2):
            child = api("/hospital/children", hospital_token, {
                "full_name": f"Eleve AP{year}", "username": f"eleve.ap{year}",
                "school_cycle": "PRIMAIRE", "school_grade": year,
                "temporary_password": PASSWORD, "guardian_consent": True})
            hospital.goto("/compte/hopital/groupes")
            hospital.get_by_role("button", name="Créer un groupe").first.click()
            form = hospital.get_by_role("dialog")
            form.locator("#group-name").fill(f"Groupe AP{year}")
            form.locator("#group-teacher").select_option(str(karim))
            form.locator("#group-cycle").select_option("PRIMAIRE")
            form.locator("#group-grade").select_option(str(year))
            form.locator("button[type=submit]").click()
            expect(form).to_have_count(0)
            group = api(f"/hospital/groups?cycle=PRIMAIRE&grade={year}&q=Groupe+AP{year}",
                        hospital_token)["items"][0]["id"]
            api(f"/hospital/children/{child['id']}/group", hospital_token,
                {"group_id": group}, method="PUT")

            teacher.goto("/compte/enseignant/groupes")
            teacher.locator("main").get_by_role("link").filter(has_text=f"Groupe AP{year}").click()
            members = teacher.get_by_role("list", name="Enfants du groupe")
            expect(members).to_contain_text(f"Eleve AP{year}")
            expect(members).to_contain_text(f"{year}AP")

        teacher.goto("/compte/enseignant/matieres")
        expect(teacher.locator("main")).to_contain_text("Premieres annees")
        for code in ("1AP", "2AP"):
            expect(teacher.locator("main")).to_contain_text(code)
        for path in ("/compte/admin", "/compte/admin/enfants"):
            sweep(admin, path, 1280, "grades-admin")
        for path in ("/compte/hopital", "/compte/hopital/groupes", "/compte/hopital/enfants",
                     "/compte/hopital/enseignants"):
            sweep(hospital, path, 1280, "grades-hospital")
        for page in (admin, hospital, teacher):
            expect(page.get_by_text("(ancien)")).to_have_count(0)
            page.context.close()

    def nothing_failed():
        assert not problems, problems

    for name, run in [("public: pages at 360, 768 and 1280px", public_pages),
                      ("child: sign-in and isolation", child_sign_in),
                      ("hospital: teachers list, filters, isolation", hospital_teachers),
                      ("hospital: teachers show their subjects", assign_subject_to_karim),
                      ("hospital: teachers load error and retry", hospital_teachers_load_error),
                      ("all dashboards: every page at 3 widths", every_dashboard_page),
                      ("levels: 1AP and 2AP for admin, hospital and teacher", first_primary_years),
                      ("no console errors or failed requests", nothing_failed)]:
        check(name, run)


def main():
    with tempfile.TemporaryDirectory() as folder:
        env = {**os.environ, "APP_ENV": "development",
               "DATABASE_URL": f"sqlite:///{Path(folder, 'e2e.db').as_posix()}",
               "JWT_SECRET_KEY": secrets.token_hex(32), "PYTHONDONTWRITEBYTECODE": "1"}
        python = os.path.abspath(options.backend_python)  # keep a venv's symlink
        backend, frontend = ROOT / "backend", ROOT / "frontend"
        subprocess.run([python, "-c", SEED], cwd=backend, env=env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        servers = [
            subprocess.Popen([python, "-m", "flask", "--app", "wsgi", "run", "--port", "5000"],
                             cwd=backend, env=env, **quiet),
            subprocess.Popen(["node", "node_modules/vite/bin/vite.js", "preview", "--host",
                              "127.0.0.1", "--port", "4173", "--strictPort"], cwd=frontend, **quiet)]
        try:
            wait_for("http://127.0.0.1:5000/api/v1/health")
            wait_for(BASE)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    executable_path=options.chromium,
                    args=["--no-sandbox", "--no-zygote"] if options.chromium else [])
                settings_tests(browser)
                teacher_tests(browser)
                teacher_settings_tests(browser)
                hospital_regressions(browser)
                admin_regressions(browser)
                group_tests(browser)
                subject_tests(browser)
                assignment_tests(browser)
                integration_tests(browser)
                browser.close()
        finally:
            for server in servers:
                server.terminate()
                server.wait()
    check("no uncaught errors in any page", lambda: expect_no_errors())
    failed = sum(not ok for _, ok in results)
    print(f"\n{len(results) - failed} passed, {failed} failed")
    sys.exit(bool(failed))


def expect_no_errors():
    assert not page_errors, page_errors


main()

"""RNF08 coinquilini e categorie dal file di impostazioni."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select

from app.models import Category, Person
from app.settings_file import SettingsError, parse_settings

from .conftest import ANNA, add_expense, open_session

VALID = """
[[person]]
id = 1
name = "Anna"

[[person]]
id = 2
name = "Bruno"

[[category]]
code = "altro"
label_it = "Altro"
label_en = "Other"
"""


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def persons() -> list[Person]:
    with open_session() as session:
        return list(session.scalars(select(Person).order_by(Person.id)))


def categories() -> list[Category]:
    with open_session() as session:
        return list(session.scalars(select(Category).order_by(Category.code)))


class TestFileValidation:
    def test_valid_file_is_accepted(self):
        data = parse_settings(VALID.encode("utf-8"))
        assert [person.name for person in data.persons] == ["Anna", "Bruno"]
        assert data.categories[0].code == "altro"

    @pytest.mark.parametrize(
        "text",
        [
            "questo non è TOML [[[",
            '[[person]]\nname = "A"\n' + VALID.split("[[category]]")[1],
            '[[person]]\nname = "' + "x" * 31 + '"\n[[category]]\ncode="altro"\n'
            'label_it="Altro"\nlabel_en="Other"\n',
            '[[person]]\nname = "Anna"\n[[person]]\nname = "Anna"\n[[category]]\n'
            'code="altro"\nlabel_it="Altro"\nlabel_en="Other"\n',
            '[[person]]\nname = "Anna"\n[[category]]\ncode="spesa"\n'
            'label_it="Spesa"\nlabel_en="Groceries"\n',
            '[[person]]\nname = "Anna"\n[[category]]\ncode="ALTRO!"\n'
            'label_it="Altro"\nlabel_en="Other"\n',
            '[[person]]\nname = "Anna"\n[[category]]\ncode="altro"\nlabel_it="Altro"\n',
            '[[category]]\ncode="altro"\nlabel_it="Altro"\nlabel_en="Other"\n',
        ],
        ids=[
            "toml-non-valido",
            "nome-troppo-corto",
            "nome-troppo-lungo",
            "nome-duplicato",
            "manca-la-categoria-altro",
            "codice-categoria-non-valido",
            "manca-etichetta-inglese",
            "nessun-coinquilino",
        ],
    )
    def test_invalid_files_are_refused(self, text):
        with pytest.raises(SettingsError):
            parse_settings(text.encode("utf-8"))

    def test_duplicated_category_labels_are_refused(self):
        text = (
            '[[person]]\nname="Anna"\n'
            '[[category]]\ncode="altro"\nlabel_it="Altro"\nlabel_en="Other"\n'
            '[[category]]\ncode="misc"\nlabel_it="Altro"\nlabel_en="Misc"\n'
        )
        with pytest.raises(SettingsError):
            parse_settings(text.encode("utf-8"))


class TestChangesTakeEffectOnTheNextPage:
    def test_initial_categories_come_from_the_file(self, client):
        client.get("/")
        labels = {category.label_it for category in categories()}
        assert labels == {
            "Spesa alimentare",
            "Affitto",
            "Bollette",
            "Casa e pulizie",
            "Trasporti",
            "Svago",
            "Altro",
        }

    def test_a_new_housemate_appears_without_restarting(self, client, settings_path):
        client.get("/")
        assert "Dario" not in client.get("/expenses/new").text

        write(settings_path, settings_path.read_text(encoding="utf-8") + '\n[[person]]\nid = 4\nname = "Dario"\n')
        assert "Dario" in client.get("/expenses/new").text

    def test_a_renamed_housemate_keeps_the_recorded_expenses(self, client, settings_path):
        add_expense(client, payer=str(ANNA))
        write(
            settings_path,
            settings_path.read_text(encoding="utf-8").replace('name = "Anna"', 'name = "Annarita"'),
        )
        page = client.get("/")
        assert "Annarita" in page.text
        assert "Anna<" not in page.text
        assert [person.id for person in persons()] == [1, 2, 3]

    def test_a_removed_housemate_is_deactivated_but_stays_in_the_expenses(
        self, client, settings_path
    ):
        add_expense(client, payer=str(ANNA))
        text = settings_path.read_text(encoding="utf-8")
        write(text=text.replace('[[person]]\nid = 1\nname = "Anna"\n', ""), path=settings_path)

        page = client.get("/")
        assert page.status_code == 200
        # La spesa registrata continua a mostrare Anna...
        assert "Anna" in page.text
        # ...ma Anna non si può più scegliere in un nuovo inserimento.
        assert "Anna" not in client.get("/expenses/new").text
        anna = next(person for person in persons() if person.id == ANNA)
        assert anna.active == 0

    def test_with_a_single_housemate_the_refund_page_explains_why(self, client, settings_path):
        client.get("/")
        text = settings_path.read_text(encoding="utf-8")
        for name in ('[[person]]\nid = 2\nname = "Bruno"\n', '[[person]]\nid = 3\nname = "Chiara"\n'):
            text = text.replace(name, "")
        write(settings_path, text)

        page = client.get("/refunds/new")
        assert page.status_code == 200
        assert "servono almeno due coinquilini attivi" in page.text
        assert "Non ci sono coinquilini attivi" not in page.text
        # Con un solo coinquilino si può comunque registrare una spesa.
        assert "Anna" in client.get("/expenses/new").text

    def test_a_removed_category_is_deactivated(self, client, settings_path):
        client.get("/")
        text = settings_path.read_text(encoding="utf-8")
        write(
            path=settings_path,
            text=text.replace(
                '[[category]]\ncode = "svago"\nlabel_it = "Svago"\nlabel_en = "Leisure"\n', ""
            ),
        )
        client.get("/")
        svago = next(category for category in categories() if category.code == "svago")
        assert svago.active == 0
        assert "Svago" not in client.get("/expenses/new").text

    def test_a_renamed_category_keeps_its_code(self, client, settings_path):
        client.get("/")
        text = settings_path.read_text(encoding="utf-8")
        write(path=settings_path, text=text.replace('label_it = "Svago"', 'label_it = "Tempo libero"'))
        client.get("/")
        svago = next(category for category in categories() if category.code == "svago")
        assert svago.label_it == "Tempo libero"


    def test_two_housemates_can_swap_their_names(self, client, settings_path):
        add_expense(client, payer=str(ANNA))
        text = settings_path.read_text(encoding="utf-8")
        swapped = text.replace('name = "Anna"', "name = @1@").replace(
            'name = "Bruno"', 'name = "Anna"'
        ).replace("name = @1@", 'name = "Bruno"')
        write(settings_path, swapped)

        page = client.get("/")
        assert page.status_code == 200
        assert "File delle impostazioni non valido" not in page.text
        names = {person.id: person.name for person in persons()}
        assert names[1] == "Bruno" and names[2] == "Anna"

    def test_two_categories_can_swap_their_labels(self, client, settings_path):
        client.get("/")
        text = settings_path.read_text(encoding="utf-8")
        swapped = (
            text.replace('label_it = "Svago"', "label_it = @1@")
            .replace('label_it = "Trasporti"', 'label_it = "Svago"')
            .replace("label_it = @1@", 'label_it = "Trasporti"')
        )
        write(settings_path, swapped)

        page = client.get("/")
        assert "File delle impostazioni non valido" not in page.text
        labels = {category.code: category.label_it for category in categories()}
        assert labels["svago"] == "Trasporti" and labels["trasporti"] == "Svago"


class TestInvalidFileKeepsWorking:
    def test_a_warning_explains_the_error_and_the_last_settings_are_kept(
        self, client, settings_path
    ):
        client.get("/")
        write(settings_path, "questo non è TOML [[[")

        page = client.get("/")
        assert page.status_code == 200
        assert "File delle impostazioni non valido" in page.text
        assert "formato TOML" in page.text
        # Si continua a lavorare con l'ultima configurazione valida.
        assert "Anna" in client.get("/expenses/new").text

    def test_the_error_names_the_problem_without_technical_codes(self, client, settings_path):
        client.get("/")
        write(
            settings_path,
            '[[person]]\nname = "Anna"\n[[person]]\nname = "Anna"\n'
            '[[category]]\ncode="altro"\nlabel_it="Altro"\nlabel_en="Other"\n',
        )
        page = client.get("/")
        assert "compare più di una volta" in page.text
        assert "Traceback" not in page.text

    def test_a_name_still_held_by_a_removed_housemate_is_reported(self, client, settings_path):
        client.get("/")
        without_chiara = settings_path.read_text(encoding="utf-8").replace(
            '[[person]]\nid = 3\nname = "Chiara"\n', ""
        )
        write(settings_path, without_chiara)
        client.get("/")

        write(settings_path, without_chiara.replace('name = "Bruno"', 'name = "Chiara"'))
        page = client.get("/")
        assert page.status_code == 200
        assert "appartiene a un coinquilino tolto in precedenza" in page.text
        assert "Bruno" in client.get("/expenses/new").text

    def test_a_label_still_held_by_a_removed_category_is_reported(self, client, settings_path):
        client.get("/")
        without_svago = settings_path.read_text(encoding="utf-8").replace(
            '[[category]]\ncode = "svago"\nlabel_it = "Svago"\nlabel_en = "Leisure"\n', ""
        )
        write(settings_path, without_svago)
        client.get("/")

        write(settings_path, without_svago.replace('label_it = "Trasporti"', 'label_it = "Svago"'))
        page = client.get("/")
        assert page.status_code == 200
        assert "appartiene a una categoria tolta in precedenza" in page.text
        assert "Traceback" not in page.text

    def test_a_missing_file_is_reported(self, client, settings_path):
        client.get("/")
        settings_path.unlink()
        page = client.get("/")
        assert page.status_code == 200
        assert "non esiste" in page.text

    def test_the_application_starts_even_without_a_valid_file(self, client, settings_path):
        settings_path.unlink()
        for url in ("/", "/expenses/new", "/refunds/new", "/balances", "/faq"):
            response = client.get(url)
            assert response.status_code == 200, url
            assert "File delle impostazioni non valido" in response.text
        assert "Non ci sono coinquilini attivi" in client.get("/expenses/new").text

    def test_the_warning_disappears_once_the_file_is_valid_again(self, client, settings_path):
        original = settings_path.read_text(encoding="utf-8")
        client.get("/")
        write(settings_path, "non valido [[[")
        assert "File delle impostazioni non valido" in client.get("/").text

        write(settings_path, original)
        assert "File delle impostazioni non valido" not in client.get("/").text

from app.analysis.division import divide_polynomials
from app.storage.division_repository import DivisionRepository
from app.storage.users import UserRepository


def repositories(tmp_path):
    database = tmp_path / "division.db"
    users = UserRepository(database)
    return users, DivisionRepository(database)


def test_division_is_saved_with_complete_result(tmp_path):
    users, repository = repositories(tmp_path)
    owner = users.create("owner", "strong-pass")
    result = divide_polynomials("x^3-1", "x-1", "x")
    saved_id = repository.save(result, owner.id)

    rows = repository.list_recent(owner.id)
    assert saved_id == 1
    assert rows[0]["dividend_input"] == "x^3-1"
    assert rows[0]["quotient"] == "x**2 + x + 1"
    assert rows[0]["remainder"] == "0"
    assert rows[0]["is_exact"] == 1


def test_division_history_is_private_per_user(tmp_path):
    users, repository = repositories(tmp_path)
    ada = users.create("ada", "strong-pass")
    grace = users.create("grace", "strong-pass")
    repository.save(divide_polynomials("x^2-1", "x-1", "x"), ada.id)
    repository.save(divide_polynomials("y^2+1", "y+1", "y"), grace.id)

    assert [row["dividend_input"] for row in repository.list_recent(ada.id)] == ["x^2-1"]
    assert [row["dividend_input"] for row in repository.list_recent(grace.id)] == ["y^2+1"]

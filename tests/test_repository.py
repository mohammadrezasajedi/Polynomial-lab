import pytest

from app.services.analyzer import analyze_expression
from app.storage.repository import AnalysisRepository
from app.storage.users import UserRepository


def repositories(tmp_path):
    database = tmp_path / "history.db"
    users = UserRepository(database)
    return users, AnalysisRepository(database)


def test_repository_saves_and_lists_analysis_for_its_owner(tmp_path):
    users, repository = repositories(tmp_path)
    owner = users.create("owner", "strong-pass")
    saved_id = repository.save(analyze_expression("x^2+y^2"), owner.id)
    rows = repository.list_recent(owner.id)
    assert saved_id == 1
    assert len(rows) == 1
    assert rows[0]["user_id"] == owner.id
    assert rows[0]["input_expression"] == "x^2+y^2"
    assert rows[0]["is_homogeneous"] == 1
    assert rows[0]["positivity_status"] == "nonnegative"


def test_repository_returns_newest_first(tmp_path):
    users, repository = repositories(tmp_path)
    owner = users.create("owner", "strong-pass")
    repository.save(analyze_expression("x^2"), owner.id)
    repository.save(analyze_expression("x^4"), owner.id)
    assert [row["input_expression"] for row in repository.list_recent(owner.id)] == [
        "x^4",
        "x^2",
    ]


def test_repository_keeps_each_users_history_private(tmp_path):
    users, repository = repositories(tmp_path)
    ada = users.create("ada", "strong-pass")
    grace = users.create("grace", "strong-pass")
    repository.save(analyze_expression("x^2"), ada.id)
    repository.save(analyze_expression("y^4"), grace.id)
    assert [row["input_expression"] for row in repository.list_recent(ada.id)] == ["x^2"]
    assert [row["input_expression"] for row in repository.list_recent(grace.id)] == ["y^4"]


@pytest.mark.parametrize("limit", [0, 201, 1.5])
def test_repository_rejects_invalid_limit(tmp_path, limit):
    users, repository = repositories(tmp_path)
    owner = users.create("owner", "strong-pass")
    with pytest.raises(ValueError):
        repository.list_recent(owner.id, limit)

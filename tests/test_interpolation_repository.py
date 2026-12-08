from app.analysis.interpolation import interpolate_points
from app.storage.interpolation_repository import InterpolationRepository
from app.storage.users import UserRepository


def repositories(tmp_path):
    database = tmp_path / "interpolation.db"
    users = UserRepository(database)
    return users, InterpolationRepository(database)


def test_saves_and_retrieves_interpolation_for_owner(tmp_path):
    users, repository = repositories(tmp_path)
    owner = users.create("owner", "strong-pass")
    result = interpolate_points(
        [{"x": "0", "y": "1"}, {"x": "1", "y": "2"}], "x"
    )
    saved_id = repository.save(result, owner.id)
    row = repository.get_for_user(saved_id, owner.id)
    assert row["polynomial"] == "x + 1"
    assert repository.list_recent(owner.id)[0]["id"] == saved_id


def test_interpolation_is_hidden_from_other_users(tmp_path):
    users, repository = repositories(tmp_path)
    ada = users.create("ada", "strong-pass")
    grace = users.create("grace", "strong-pass")
    saved_id = repository.save(
        interpolate_points([{"x": "0", "y": "0"}, {"x": "1", "y": "1"}]), ada.id
    )
    assert repository.get_for_user(saved_id, grace.id) is None
    assert repository.list_recent(grace.id) == []

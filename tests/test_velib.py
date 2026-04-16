"""Tests for src/extract/velib.py"""

from unittest.mock import MagicMock

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_response(json_data: dict, status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.json.return_value = json_data
    resp.status_code = status_code
    resp.raise_for_status.return_value = None
    return resp


# ---------------------------------------------------------------------------
# is_configured()
# ---------------------------------------------------------------------------


def test_is_configured_returns_true_when_all_vars_set():
    # conftest.py already sets all four vars
    import src.extract.velib as velib_mod

    # Force the module-level vars to be non-empty (conftest sets them)
    assert velib_mod.VELIB_EMAIL != ""
    assert velib_mod.VELIB_PASSWORD != ""
    assert velib_mod.VELIB_BASIC_USER != ""
    assert velib_mod.VELIB_BASIC_PASSWORD != ""
    assert velib_mod.is_configured() is True


def test_is_configured_returns_false_when_email_missing(monkeypatch):
    import src.extract.velib as velib_mod

    monkeypatch.setattr(velib_mod, "VELIB_EMAIL", "")
    assert velib_mod.is_configured() is False


def test_is_configured_returns_false_when_password_missing(monkeypatch):
    import src.extract.velib as velib_mod

    monkeypatch.setattr(velib_mod, "VELIB_PASSWORD", "")
    assert velib_mod.is_configured() is False


def test_is_configured_returns_false_when_basic_user_missing(monkeypatch):
    import src.extract.velib as velib_mod

    monkeypatch.setattr(velib_mod, "VELIB_BASIC_USER", "")
    assert velib_mod.is_configured() is False


def test_is_configured_returns_false_when_basic_password_missing(monkeypatch):
    import src.extract.velib as velib_mod

    monkeypatch.setattr(velib_mod, "VELIB_BASIC_PASSWORD", "")
    assert velib_mod.is_configured() is False


# ---------------------------------------------------------------------------
# login()
# ---------------------------------------------------------------------------


def test_login_posts_to_correct_url(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response({"token": "jwt-abc"})
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.login()

    args, _ = mock_requests.post.call_args
    assert args[0].endswith("/secured/login_check_client")


def test_login_sends_credentials_as_basic_auth(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response({"token": "jwt-abc"})
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.login()

    _, kwargs = mock_requests.post.call_args
    expected_auth = (velib_mod.VELIB_BASIC_USER, velib_mod.VELIB_BASIC_PASSWORD)
    assert kwargs["auth"] == expected_auth


def test_login_sends_email_and_password_in_json_body(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response({"token": "jwt-abc"})
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.login()

    _, kwargs = mock_requests.post.call_args
    assert kwargs["json"]["_username"] == velib_mod.VELIB_EMAIL
    assert kwargs["json"]["_password"] == velib_mod.VELIB_PASSWORD


def test_login_uses_safari_ios_impersonation(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response({"token": "jwt-abc"})
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.login()

    _, kwargs = mock_requests.post.call_args
    assert kwargs["impersonate"] == "safari_ios"


def test_login_returns_token_from_response(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response({"token": "my-token-xyz"})
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    token = velib_mod.login()

    assert token == "my-token-xyz"


# ---------------------------------------------------------------------------
# fetch_all_station_details()
# ---------------------------------------------------------------------------


def test_fetch_all_station_details_posts_to_searchstation(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response([{"stationCode": "01"}])
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.fetch_all_station_details("my-token")

    args, _ = mock_requests.post.call_args
    assert args[0].endswith("/secured/searchStation")


def test_fetch_all_station_details_sends_empty_station_name(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response([{"stationCode": "01"}])
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.fetch_all_station_details("my-token")

    _, kwargs = mock_requests.post.call_args
    assert kwargs["json"]["stationName"] == ""
    assert kwargs["json"]["disponibility"] == "yes"


def test_fetch_all_station_details_sends_bearer_token(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response([{"stationCode": "01"}])
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.fetch_all_station_details("my-token")

    _, kwargs = mock_requests.post.call_args
    assert kwargs["headers"]["Authorization"] == "Bearer my-token"


def test_fetch_all_station_details_returns_json(monkeypatch):
    import src.extract.velib as velib_mod

    expected = [{"stationCode": "01"}, {"stationCode": "02"}]
    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response(expected)
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    result = velib_mod.fetch_all_station_details("my-token")

    assert result == expected


# ---------------------------------------------------------------------------
# fetch_station_details()
# ---------------------------------------------------------------------------


def test_fetch_station_details_sends_station_name_in_body(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response({"stationCode": "42"})
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.fetch_station_details("my-token", "Invalides")

    _, kwargs = mock_requests.post.call_args
    assert kwargs["json"]["stationName"] == "Invalides"


def test_fetch_station_details_posts_to_searchstation(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response({"stationCode": "42"})
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.fetch_station_details("my-token", "Invalides")

    args, _ = mock_requests.post.call_args
    assert args[0].endswith("/secured/searchStation")


def test_fetch_station_details_sends_bearer_token(monkeypatch):
    import src.extract.velib as velib_mod

    mock_requests = MagicMock()
    mock_requests.post.return_value = _mock_response({"stationCode": "42"})
    monkeypatch.setattr(velib_mod, "requests", mock_requests)

    velib_mod.fetch_station_details("my-token", "Invalides")

    _, kwargs = mock_requests.post.call_args
    assert kwargs["headers"]["Authorization"] == "Bearer my-token"

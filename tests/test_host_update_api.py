import pytest
import asyncio
from unittest.mock import patch

from tests.test_web import client_fixture


def test_image_update_requires_session_csrf_confirmation_and_rejects_arguments(
    runtime, monkeypatch
):
    client = client_fixture(runtime, monkeypatch)
    body = {"confirm": True, "request_id": "a" * 32}
    with patch.object(
        runtime.host_updates, "start", return_value={"available": True, "state": "running"}
    ) as start:
        assert (
            client.post(
                "/api/v1/image-update", json=body, headers={"X-CSRF-Token": "wrong"}
            ).status_code
            == 403
        )
        assert (
            client.post("/api/v1/image-update", json=body | {"confirm": False}).status_code == 422
        )
        assert client.post("/api/v1/image-update", json=body | {"image": "evil"}).status_code == 422
        assert client.post("/api/v1/image-update", json=body).status_code == 202
        start.assert_called_once_with("a" * 32)
        client.cookies.clear()
        assert client.post("/api/v1/image-update", json=body).status_code == 401
        assert client.get("/api/v1/image-update").status_code == 401


def test_busy_image_update_blocks_game_writes_and_scheduled_jobs(runtime, monkeypatch):
    client = client_fixture(runtime, monkeypatch)
    runtime.host_updates.current = {"available": True, "state": "running", "message": "updating"}
    with patch.object(runtime.host_updates, "status", return_value=runtime.host_updates.current):
        assert client.post("/api/v1/actions", json={"action": "stop"}).status_code == 409
        assert (
            client.patch("/api/v1/config", json={"changes": {"public": False}}).status_code == 409
        )
        assert client.get("/api/v1/state").status_code == 200
    asyncio.run(runtime.tick())
    assert [job["action"] for job in runtime.jobs] == ["start"]


def test_active_game_job_blocks_image_update(runtime, monkeypatch):
    client = client_fixture(runtime, monkeypatch)
    runtime.submit("backup")
    with patch.object(runtime.host_updates, "start") as start:
        assert (
            client.post(
                "/api/v1/image-update", json={"confirm": True, "request_id": "a" * 32}
            ).status_code
            == 409
        )
        start.assert_not_called()


def test_missing_host_service_is_reported_without_private_path(runtime, monkeypatch):
    client = client_fixture(runtime, monkeypatch)
    with patch.object(
        runtime.host_updates, "start", side_effect=OSError("private path /host/private")
    ):
        response = client.post(
            "/api/v1/image-update", json={"confirm": True, "request_id": "a" * 32}
        )
    assert response.status_code == 503
    assert "/host/private" not in response.text


def test_client_preserves_unknown_inflight_update_until_status_is_confirmed():
    from app.host_updates import HostUpdates

    client = HostUpdates()
    with patch.object(client, "request", side_effect=OSError("disconnected")):
        try:
            client.start("a" * 32)
        except OSError:
            pass
        assert client.busy
        assert not client.status()["available"]
        assert client.busy
    with patch.object(
        client, "request", return_value={"available": True, "state": "succeeded", "message": "done"}
    ):
        assert client.status()["state"] == "succeeded"
    assert not client.busy


@pytest.mark.parametrize(
    "error,message",
    [
        (FileNotFoundError(), "is not installed"),
        (PermissionError(), "cannot access"),
        (ConnectionRefusedError(), "is not responding"),
    ],
)
def test_host_agent_diagnostics_distinguish_missing_mount_and_stopped_service(error, message):
    from app.host_updates import HostUpdates

    updates = HostUpdates()
    with patch.object(updates, "request", side_effect=error):
        status = updates.status()
    assert not status["available"]
    assert message in status["message"]


def test_manual_image_version_check_is_authenticated_without_starting_update(runtime, monkeypatch):
    client = client_fixture(runtime, monkeypatch)
    with (
        patch.object(
            runtime.image_version,
            "check",
            return_value={"installed": "0.22.0", "available": "0.23.0"},
        ) as check,
        patch.object(runtime.host_updates, "start") as update,
    ):
        assert client.get("/api/v1/image-version").json()["available"] == "0.23.0"
        check.assert_called_once()
        update.assert_not_called()
        client.cookies.clear()
        assert client.get("/api/v1/image-version").status_code == 401


@pytest.mark.parametrize(
    "state,phase,legacy,english",
    [
        ("running", "queued", "Atualização solicitada.", "Update requested."),
        ("running", "downloading", "Baixando a imagem Docker.", "Downloading the Docker image."),
        ("running", "preflight", "Validando a nova imagem.", "Validating the new image."),
        (
            "running",
            "switching",
            "Aplicando a nova imagem; o painel pode desconectar.",
            "Applying the new image; the panel may disconnect.",
        ),
        (
            "succeeded",
            "verifying",
            "Atualização concluída; estado desejado do jogo preservado.",
            "Update complete; desired game state preserved.",
        ),
        (
            "failed",
            "verifying",
            "O jogo não confirmou prontidão no prazo. Confira o diagnóstico do jogo e os logs do serviço.",
            "The game did not become ready before the deadline. Check game diagnostics and service logs.",
        ),
        (
            "rolled_back",
            "rollback",
            "Atualização falhou; imagem anterior restaurada.",
            "Update failed; previous image restored.",
        ),
        (
            "interrupted",
            "switching",
            "O serviço foi interrompido durante a atualização. Confira o servidor antes de tentar novamente.",
            "The service was interrupted during the update. Check the server before trying again.",
        ),
    ],
)
def test_panel_translates_legacy_host_status_without_changing_update_state(
    runtime, monkeypatch, state, phase, legacy, english
):
    import json

    client = client_fixture(runtime, monkeypatch)
    payload = {
        "available": True,
        "state": state,
        "phase": phase,
        "message": legacy,
        "request_id": "b" * 32,
        "started": 123,
        "finished": 456,
    }
    with patch("app.host_updates.UnixConnection") as connection:
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(payload).encode()
        result = client.get("/api/v1/image-update")
    assert result.status_code == 200
    assert result.json() == payload | {"message": english}
    assert runtime.host_updates.busy is (state == "running")
    connection.return_value.close.assert_called_once()
    assert payload["message"] == legacy


def test_legacy_host_request_rejection_is_english_and_retains_failure_semantics():
    import json
    from app.host_updates import HostUpdates

    updates = HostUpdates()
    with patch("app.host_updates.UnixConnection") as connection:
        response = connection.return_value.getresponse.return_value
        response.status = 409
        response.read.return_value = json.dumps(
            {"detail": "Uma atualização já está em andamento."}
        ).encode()
        with pytest.raises(ValueError, match="An update is already in progress"):
            updates.request("POST", "/update", {"request_id": "a" * 32})
    connection.return_value.close.assert_called_once()


def test_unknown_host_diagnostic_is_preserved_instead_of_replaced_with_generic_status():
    import json
    from app.host_updates import HostUpdates

    payload = {"state": "failed", "message": "New diagnostic from a newer host service"}
    with patch("app.host_updates.UnixConnection") as connection:
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(payload).encode()
        assert HostUpdates().request("GET", "/status") == payload

import pytest

from app.config import RATES, ConfigStore, Settings


def test_precedence_persistence_reset(tmp_path, config):
    assert config.describe()["sources"]["server_name"] == "default"
    config.change({"server_name": "Painel"}, [])
    restored = ConfigStore(tmp_path, {"SERVER_PASSWORD": "game-password", "SERVER_NAME": "Compose"})
    assert restored.effective().server_name == "Painel"
    assert restored.describe()["sources"]["server_name"] == "panel"
    restored.change({}, ["server_name"])
    assert restored.effective().server_name == "Compose"
    assert restored.describe()["values"]["server_password"] == ""


def test_world_confirmation_and_validation(config):
    with pytest.raises(ValueError, match="Confirm"):
        config.change({"world_name": "Novo"}, [])
    config.change({"world_name": "Novo"}, [], True)
    with pytest.raises(ValueError):
        config.change({"world_name": "../escape"}, [], True)
    with pytest.raises(ValueError):
        config.change({"modifier_combat": "normal"}, [])
    with pytest.raises(ValueError):
        config.change({"unknown": True}, [])
    with pytest.raises(ValueError):
        config.change({"server_port": 3000}, [])
    assert config.effective().world_name == "Novo"


def test_arguments_no_shell_injection_and_order(tmp_path):
    settings = Settings(
        server_password="secret-password",
        server_name="Name; $(whoami)",
        preset="Hard",
        modifier_combat="easy",
        modifier_resources="most",
        key_nomap=True,
        crossplay=True,
    )
    args = settings.arguments(tmp_path)
    assert args[args.index("-name") + 1] == "Name; $(whoami)"
    assert args.index("-preset") < args.index("-modifier")
    assert ["-modifier", "resources", "most"] == args[
        args.index("resources") - 1 : args.index("resources") + 2
    ]
    assert "-crossplay" in args and "nomap" in args


@pytest.mark.parametrize(
    "field,value",
    [
        ("restart_at", "25:00"),
        ("backup_at", "5:00"),
        ("timezone", "Mars/Base"),
        ("save_interval", 0),
        ("server_password", "1234"),
    ],
)
def test_invalid_settings(config, field, value):
    with pytest.raises(ValueError):
        config.change({field: value}, [])


def test_keep_inventory_is_opt_in_and_applied_after_death_penalty(tmp_path, config):
    assert config.describe()["values"]["key_deathkeepinventory"] is False
    assert "deathkeepinventory" not in config.effective().arguments(tmp_path)
    config.change({"key_deathkeepinventory": True, "modifier_deathpenalty": "casual"}, [])
    restored = ConfigStore(tmp_path, {"SERVER_PASSWORD": "game-password"})
    args = restored.effective().arguments(tmp_path)
    key = args.index("deathkeepinventory")
    assert args[key - 1 : key + 1] == ["-setkey", "deathkeepinventory"]
    assert key > args.index("deathpenalty")
    restored.change({"key_deathkeepinventory": False}, [])
    assert "deathkeepinventory" not in restored.effective().arguments(tmp_path)


def test_legacy_update_interval_does_not_break_existing_installation(tmp_path):
    import json
    from app.config import ConfigStore

    path = tmp_path / "config/overrides.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"update_interval": 1800, "server_name": "Existing"}))
    store = ConfigStore(tmp_path, {"SERVER_PASSWORD": "game-password", "UPDATE_INTERVAL": "1800"})
    assert store.effective().server_name == "Existing"
    assert "update_interval" not in store.describe()["values"]


def test_bepinex_uses_bundle_without_url_or_hash(config):
    config.change({"bepinex": True}, [])
    assert config.effective().bepinex
    assert config.effective().bepinex_url == ""


@pytest.mark.parametrize(
    "changes", [{"bepinex_url": "https://example.com/pack.zip"}, {"bepinex_sha256": "a" * 64}]
)
def test_custom_bepinex_requires_both_url_and_hash(config, changes):
    with pytest.raises(ValueError):
        config.change({"bepinex": True} | changes, [])


@pytest.mark.parametrize("rate", RATES)
def test_custom_world_rate_is_passed_as_one_argument(tmp_path, rate):
    field = "rate_" + rate
    settings = Settings(server_password="secret", **{field: 175})
    args = settings.arguments(tmp_path)
    value_index = args.index(f"{rate} 175")
    assert args[value_index - 1] == "-setkey"
    assert f"{rate} 175" not in Settings(server_password="secret").arguments(tmp_path)
    for invalid in (True, -1, 1001, 1.5):
        with pytest.raises(ValueError):
            Settings(server_password="secret", **{field: invalid})


def test_world_rebuild_is_opt_in_and_rate_overrides_follow_preset(tmp_path):
    flags = {
        "KEY_FIRE": "true",
        "KEY_NOCRAFTCOST": "true",
        "KEY_DUNGEONBUILD": "true",
        "KEY_ALLRECIPESUNLOCKED": "true",
        "KEY_ALLPIECESUNLOCKED": "true",
    }
    config = ConfigStore(
        tmp_path,
        {
            "SERVER_PASSWORD": "secret",
            "PRESET": "casual",
            "MODIFIER_DEATHPENALTY": "veryeasy",
            "RATE_CARRYWEIGHTRATE": "",
            "RATE_SKILLREDUCTIONRATE": "0",
            **flags,
        },
    )
    assert "-resetmodifiers" not in config.effective().arguments(tmp_path)
    config.change({"rebuild_world_modifiers": True}, [])
    args = config.effective().arguments(tmp_path)
    assert args[args.index("-resetmodifiers") :] == [
        "-resetmodifiers",
        "-preset",
        "casual",
        "-modifier",
        "deathpenalty",
        "veryeasy",
        "-setkey",
        "fire",
        "-setkey",
        "nocraftcost",
        "-setkey",
        "dungeonbuild",
        "-setkey",
        "allrecipesunlocked",
        "-setkey",
        "allpiecesunlocked",
        "-setkey",
        "skillreductionrate 0",
    ]
    config.change({"rate_skillreductionrate": None}, [])
    assert "skillreductionrate 0" not in config.effective().arguments(tmp_path)

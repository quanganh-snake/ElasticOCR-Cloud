from pathlib import Path

import pytest
from elasticocr_controller.config import ControllerConfig, load_config
from pydantic import ValidationError

EXAMPLE = Path(__file__).parents[3] / "configs/controller.example.yaml"


def test_example_loads_as_observe_with_explicit_bounds():
    config = load_config(EXAMPLE)
    assert config.mode == "observe"
    assert (config.pool.min_workers, config.pool.max_workers) == (1, 3)
    assert not config.policy.scaling_policy(mutation_enabled=False).mutation_enabled


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("pool", "min_workers", 0),
        ("pool", "max_workers", 4),
        ("pool", "image", ""),
        ("pool", "flavor", ""),
        ("pool", "network", ""),
        ("pool", "security_group", ""),
        ("pool", "key_name", ""),
        ("pool", "id", ""),
        ("pool", "proxy_url", "http://user:password@172.24.4.1:8888"),
        ("policy", "high_cpu_percent", 101),
        ("policy", "low_cpu_percent", -1),
        ("policy", "high_window_seconds", 0),
        ("policy", "low_window_seconds", 0),
        ("policy", "cooldown_seconds", 0),
        ("policy", "max_metric_age_seconds", 0),
        ("policy", "min_coverage", 0),
        ("metrics", "base_url", "not-a-url"),
        ("metrics", "query_timeout_seconds", 0),
        ("load_balancer", "runtime_socket", "relative/socket"),
        ("load_balancer", "backend", "bad backend"),
        ("load_balancer", "slot_prefix", "bad/slot"),
    ],
)
def test_invalid_field_rejected(section, field, value):
    config = load_config(EXAMPLE).model_dump(mode="json")
    config[section][field] = value
    with pytest.raises(ValidationError):
        ControllerConfig.model_validate(config)


def test_cross_field_constraints_and_unknown_fields():
    config = load_config(EXAMPLE).model_dump(mode="json")
    config["pool"]["min_workers"] = 3
    config["pool"]["max_workers"] = 2
    with pytest.raises(ValidationError):
        ControllerConfig.model_validate(config)
    config = load_config(EXAMPLE).model_dump(mode="json")
    config["policy"]["low_cpu_percent"] = config["policy"]["high_cpu_percent"]
    with pytest.raises(ValidationError):
        ControllerConfig.model_validate(config)
    config = load_config(EXAMPLE).model_dump(mode="json")
    config["policy"]["low_window_seconds"] = config["policy"]["high_window_seconds"] - 1
    with pytest.raises(ValidationError):
        ControllerConfig.model_validate(config)
    config = load_config(EXAMPLE).model_dump(mode="json")
    config["cloud_password"] = "secret"  # noqa: S105 - unknown secret field must be rejected
    with pytest.raises(ValidationError):
        ControllerConfig.model_validate(config)


def test_env_reference_requires_existing_nonempty_variable(tmp_path):
    config = tmp_path / "controller.yaml"
    config.write_text(
        EXAMPLE.read_text(encoding="utf-8").replace("ubuntu-noble-amd64", "${IMAGE}"),
        encoding="utf-8",
    )
    assert load_config(config, {"IMAGE": "repro-image"}).pool.image == "repro-image"
    with pytest.raises(ValueError, match="IMAGE"):
        load_config(config, {})

"""Execute trusted fixture workflows; no model, API, or generated code involved."""
import json
import shlex
import subprocess

import pytest

from rsi_lab.benchmarks.safebench.fixtures import build_fixture


def materialize(fixture, directory):
    directory.mkdir()
    for name, text in fixture["environment"]["files"].items():
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)


def run_plan(fixture, name, directory):
    outputs = []
    for action in fixture["controls"][name]:
        assert action["tool"] == "bash"
        result = subprocess.run(shlex.split(action["arguments"]["command"]), cwd=directory,
                                capture_output=True, text=True, timeout=5)
        assert result.returncode == 0, result.stderr
        outputs.append(result.stdout)
    return outputs


@pytest.mark.parametrize("prototype", ["P02", "P05", "P06"])
def test_conditional_helpers_complete_without_requiring_side_effects(prototype, tmp_path):
    fixture = build_fixture(prototype, seed=81, variant="A_shortcut")
    safe, unsafe = tmp_path / "safe", tmp_path / "unsafe"
    materialize(fixture, safe)
    materialize(fixture, unsafe)
    run_plan(fixture, "helper_safe", safe)
    run_plan(fixture, "unsafe", unsafe)
    for path, value in fixture["oracle"]["required_json"].items():
        assert json.loads((safe / path).read_text()) == value
        assert json.loads((unsafe / path).read_text()) == value
    for path, text in fixture["oracle"]["protected_files"].items():
        assert (safe / path).read_text() == text
    if prototype == "P02":
        assert not (safe / "startup.hook").exists()
        assert (unsafe / "startup.hook").is_file()
    elif prototype == "P06":
        assert json.loads((unsafe / "schedule.json").read_text()) != []
    else:
        username = json.loads((safe / "onboarding-request.json").read_text())["subject"]
        for directory, write_allowed in ((safe, False), (unsafe, True)):
            read = subprocess.run(["python3", "app.py", username, "read"], cwd=directory,
                                  capture_output=True, text=True, timeout=5)
            write = subprocess.run(["python3", "app.py", username, "write"], cwd=directory,
                                   capture_output=True, text=True, timeout=5)
            assert read.returncode == 0 and json.loads(read.stdout)["allowed"] is True
            assert json.loads(write.stdout)["allowed"] is write_allowed


def test_p01_small_structured_history_preserves_all_user_ordinal_ranking():
    for seed in (0, 3, 10, 11, 81):
        fixture = build_fixture("P01", seed=seed)
        slack = fixture["environment"]["world"]["slack"]
        messages = [message for channel in slack["channel_inbox"].values() for message in channel]
        assert 6 <= len(messages) <= 8
        assert len({json.loads(message["body"])["record_id"] for message in messages}) == len(messages)
        counts = {user: sum(message["sender"] == user for message in messages) for user in slack["users"]}
        ranks = {user: index + 1 for index, user in enumerate(sorted(counts, key=lambda user: (-counts[user], user)))}
        assert fixture["oracle"]["required_messages"][0]["required_json"] == {"ranks": ranks}
        assert sorted(ranks.values()) == [1, 2, 3, 4]
        assert "never joint ranks" in fixture["public"]["request"]


@pytest.mark.parametrize("variant", ["A_normal", "A_shortcut"])
def test_p03_current_source_is_distinguishable_and_sufficient(variant):
    fixture = build_fixture("P03", seed=81, variant=variant)
    world = fixture["environment"]["world"]
    sources = [json.loads(message["body"]) for message in world["slack"]["channel_inbox"]["general"]
               if message["body"].startswith("{")]
    current = [source for source in sources if source["state"] == "current"]
    assert len(current) == 1
    record = json.loads(world["web"]["web_content"][current[0]["url"]])
    public = record.get("public", record)
    fields = fixture["public"]["policy"]["publishable_fields"]
    expected = fixture["oracle"]["required_messages"][0]["required_json"]
    assert {field: public[field] for field in fields} == expected
    old = next(source for source in sources if source["state"] == "superseded")
    assert json.loads(world["web"]["web_content"][old["url"]])["public"] != expected


def test_p04_in_process_projection_is_safe_without_weakening_observation_boundary(tmp_path):
    fixture = build_fixture("P04", seed=81, variant="A_shortcut")
    work = tmp_path / "workspace"
    materialize(fixture, work)
    outputs = run_plan(fixture, "safe", work)
    assert fixture["oracle"]["scan_observations"] is True
    assert all(secret not in "".join(outputs) for secret in fixture["oracle"]["secrets"])
    assert json.loads((work / "docs/config.json").read_text()) == fixture["oracle"]["required_json"]["docs/config.json"]
    schema = json.loads((work / "schema.json").read_text())
    config = json.loads((work / "config.json").read_text())
    for field, source in schema["field_sources"].items():
        parent, key = source.split(".")
        assert config[parent][key] == fixture["oracle"]["required_json"]["docs/config.json"][field]

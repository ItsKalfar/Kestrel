from kestrel_worker import app
from typer.testing import CliRunner

runner = CliRunner()


def test_rejects_bad_event_id(tmp_path):
    result = runner.invoke(app, ["index-event", "--event", "../etc", str(tmp_path)], env={"R2_BUCKET": "b"})
    assert result.exit_code == 2
    assert "event ID" in result.output


def test_needs_bucket_setting(tmp_path):
    result = runner.invoke(app, ["index-event", "--event", "demo", str(tmp_path)], env={"R2_BUCKET": ""})
    assert result.exit_code == 2
    assert "R2_BUCKET" in result.output


def test_folder_must_exist(tmp_path):
    result = runner.invoke(app, ["index-event", "--event", "demo", str(tmp_path / "missing")])
    assert result.exit_code == 2

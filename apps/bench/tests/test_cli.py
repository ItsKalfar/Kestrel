import typer
from kestrel_bench import LEVERS, bench
from typer.testing import CliRunner

app = typer.Typer()
app.command()(bench)
runner = CliRunner()


def test_prints_plan():
    result = runner.invoke(app, ["--models", "sface, adaface,sface", "--levers", "tiling,flip"])
    assert result.exit_code == 0, result.output
    assert "models: sface, adaface" in result.output
    assert "levers: tiling, flip" in result.output


def test_no_levers_means_baseline():
    result = runner.invoke(app, ["--models", "sface"])
    assert result.exit_code == 0, result.output
    assert "none (baseline only)" in result.output


def test_all_known_levers_accepted():
    result = runner.invoke(app, ["--models", "sface", "--levers", ",".join(LEVERS)])
    assert result.exit_code == 0, result.output


def test_rejects_unknown_lever():
    result = runner.invoke(app, ["--models", "sface", "--levers", "tiling,bogus"])
    assert result.exit_code == 2
    assert "bogus" in result.output


def test_rejects_empty_models():
    result = runner.invoke(app, ["--models", " , "])
    assert result.exit_code == 2


def test_models_required():
    result = runner.invoke(app, [])
    assert result.exit_code == 2

"""kestrel-bench: run face models with pipeline levers switched on (SAG-8)."""

from typing import Annotated

import typer

# The pipeline levers the benchmark can switch on, one at a time (SAG-8).
LEVERS = ("crop-original", "tiling", "quality", "flip", "multi-selfie", "cluster", "event-threshold")


def split_list(value: str) -> list[str]:
    """'a, b,,a' -> ['a', 'b']: trimmed, no blanks, no repeats, order kept."""
    return list(dict.fromkeys(part.strip() for part in value.split(",") if part.strip()))


def bench(
    models: Annotated[str, typer.Option(help="Comma-separated model names, for example sface,adaface.")],
    levers: Annotated[str, typer.Option(help=f"Comma-separated levers: {', '.join(LEVERS)}.")] = "",
) -> None:
    """Print the benchmark plan. Models do not run yet."""
    model_list = split_list(models)
    if not model_list:
        raise typer.BadParameter("give at least one model, for example --models sface", param_hint="--models")
    lever_list = split_list(levers)
    unknown = [lever for lever in lever_list if lever not in LEVERS]
    if unknown:
        raise typer.BadParameter(
            f"unknown lever(s): {', '.join(unknown)}. Known levers: {', '.join(LEVERS)}", param_hint="--levers"
        )
    typer.echo(f"models: {', '.join(model_list)}")
    typer.echo(f"levers: {', '.join(lever_list) if lever_list else 'none (baseline only)'}")


def main() -> None:
    typer.run(bench)

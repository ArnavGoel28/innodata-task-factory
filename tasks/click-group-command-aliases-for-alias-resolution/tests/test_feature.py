import pytest

import click
from click.testing import CliRunner


def make_cli(**group_kwargs):
    @click.group(**group_kwargs)
    def cli():
        pass

    @cli.command()
    @click.pass_context
    def remove(ctx):
        click.echo(f"{ctx.info_name}|{ctx.command_path}")

    @cli.command()
    def add():
        click.echo("add")

    return cli


def test_alias_invokes_command_with_canonical_names():
    cli = make_cli()
    cli.alias("remove", "rm", "delete")
    runner = CliRunner()

    for name in ("remove", "rm", "delete"):
        result = runner.invoke(cli, [name])
        assert result.exit_code == 0, result.output
        assert result.output == "remove|cli remove\n"


def test_get_command_and_list_commands():
    cli = make_cli()
    cli.alias("remove", "rm")
    ctx = click.Context(cli)

    assert cli.get_command(ctx, "rm") is cli.commands["remove"]
    assert cli.get_command(ctx, "remove") is cli.commands["remove"]
    assert cli.get_command(ctx, "nope") is None
    assert cli.list_commands(ctx) == ["add", "remove"]


def test_resolve_command_returns_canonical_name():
    cli = make_cli()
    cli.alias("remove", "rm")
    ctx = click.Context(cli)

    name, cmd, rest = cli.resolve_command(ctx, ["rm", "x"])
    assert name == "remove"
    assert cmd is cli.commands["remove"]
    assert rest == ["x"]


def test_help_lists_aliases():
    cli = make_cli()
    cli.alias("remove", "rm", "delete")
    result = CliRunner().invoke(cli, ["--help"])

    assert "remove (rm, delete)" in result.output
    assert "\n  add\n" in result.output
    assert "add (" not in result.output


def test_alias_unknown_command_raises_key_error():
    cli = make_cli()

    with pytest.raises(KeyError):
        cli.alias("missing", "m")


def test_alias_collisions_raise_value_error():
    cli = make_cli()
    cli.alias("remove", "rm")

    with pytest.raises(ValueError):
        cli.alias("remove", "add")

    with pytest.raises(ValueError):
        cli.alias("add", "rm")

    with pytest.raises(ValueError):
        cli.alias("add", "a", "a")

    # A failed call registers nothing.
    assert cli.get_command(click.Context(cli), "a") is None


def test_alias_in_chain_mode():
    cli = make_cli(chain=True)
    cli.alias("remove", "rm")
    cli.alias("add", "a")
    result = CliRunner().invoke(cli, ["rm", "a"])

    assert result.exit_code == 0, result.output
    assert result.output == "remove|cli remove\nadd\n"

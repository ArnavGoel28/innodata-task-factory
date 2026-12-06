import enum

import pytest

import click
from click.testing import CliRunner

CHOICES = ["read", "remove", "rename", "list"]


def test_unique_prefix_converts():
    ty = click.Choice(CHOICES, allow_prefix=True)
    assert ty.convert("li", None, None) == "list"
    assert ty.convert("rea", None, None) == "read"


def test_exact_match_wins_over_longer_choices():
    ty = click.Choice(["re", "read", "remove"], allow_prefix=True)
    assert ty.convert("re", None, None) == "re"


def test_ambiguous_prefix_message():
    ty = click.Choice(CHOICES, allow_prefix=True)
    with pytest.raises(click.BadParameter) as exc_info:
        ty.convert("re", None, None)
    assert "'re' is ambiguous; could be: read, remove, rename" in exc_info.value.message


def test_no_match_gives_invalid_choice():
    ty = click.Choice(CHOICES, allow_prefix=True)
    with pytest.raises(click.BadParameter) as exc_info:
        ty.convert("zzz", None, None)
    assert "is not one of" in exc_info.value.message
    assert "ambiguous" not in exc_info.value.message


def test_disabled_by_default():
    ty = click.Choice(CHOICES)
    assert ty.allow_prefix is False
    with pytest.raises(click.BadParameter):
        ty.convert("li", None, None)


def test_case_insensitive_prefix():
    ty = click.Choice(CHOICES, case_sensitive=False, allow_prefix=True)
    assert ty.convert("LI", None, None) == "list"


def test_enum_choices_return_original():
    class Color(enum.Enum):
        RED = 1
        BLUE = 2

    ty = click.Choice(Color, allow_prefix=True)
    assert ty.convert("BL", None, None) is Color.BLUE


def test_empty_string_not_a_prefix():
    ty = click.Choice(CHOICES, allow_prefix=True)
    with pytest.raises(click.BadParameter) as exc_info:
        ty.convert("", None, None)
    assert "ambiguous" not in exc_info.value.message


def test_to_info_dict():
    assert (
        click.Choice(CHOICES, allow_prefix=True).to_info_dict()["allow_prefix"] is True
    )
    assert "allow_prefix" not in click.Choice(CHOICES).to_info_dict()


def test_cli_integration():
    @click.command()
    @click.argument("action", type=click.Choice(CHOICES, allow_prefix=True))
    def cli(action):
        click.echo(action)

    runner = CliRunner()
    result = runner.invoke(cli, ["li"])
    assert result.exit_code == 0
    assert result.output == "list\n"

    result = runner.invoke(cli, ["re"])
    assert result.exit_code == 2
    assert "'re' is ambiguous; could be: read, remove, rename" in result.output

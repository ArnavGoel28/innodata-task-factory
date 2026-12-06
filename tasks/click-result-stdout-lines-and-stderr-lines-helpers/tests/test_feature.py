import click
import pytest
from click.testing import CliRunner


@click.command()
def cli():
    click.echo("out1")
    click.echo("err1", err=True)
    click.echo("")
    click.echo("out2")


def test_stdout_lines():
    result = CliRunner().invoke(cli)
    assert result.stdout_lines == ["out1", "", "out2"]


def test_stderr_lines():
    result = CliRunner().invoke(cli)
    assert result.stderr_lines == ["err1"]


def test_output_lines_mixed_order():
    result = CliRunner().invoke(cli)
    assert result.output_lines == ["out1", "err1", "", "out2"]


def test_empty_output_gives_empty_lists():
    @click.command()
    def quiet():
        pass

    result = CliRunner().invoke(quiet)
    assert result.output_lines == []
    assert result.stdout_lines == []
    assert result.stderr_lines == []


def test_crlf_normalized_and_no_trailing_empty():
    @click.command()
    def crlf():
        click.echo("a\r\nb\r\n", nl=False)

    result = CliRunner().invoke(crlf)
    assert result.stdout_lines == ["a", "b"]
    assert all("\r" not in line for line in result.output_lines)


def test_assert_output_contains_passes():
    result = CliRunner().invoke(cli)
    assert result.assert_output_contains("out2") is None
    result.assert_output_contains("err1")


def test_assert_output_contains_fails_with_full_output():
    result = CliRunner().invoke(cli)
    with pytest.raises(AssertionError) as exc_info:
        result.assert_output_contains("missing")
    message = str(exc_info.value)
    assert "'missing'" in message
    assert result.output in message

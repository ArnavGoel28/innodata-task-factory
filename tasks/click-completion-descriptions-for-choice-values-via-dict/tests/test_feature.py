import enum

import click


def _complete(choice, incomplete=""):
    cmd = click.Command("cli")
    ctx = click.Context(cmd)
    param = click.Option(["--x"], type=choice)
    return choice.shell_complete(ctx, param, incomplete)


def test_mapping_descriptions_in_completion():
    choice = click.Choice({"red": "The red one", "green": "The green one"})
    items = _complete(choice)
    assert [(i.value, i.help) for i in items] == [
        ("red", "The red one"),
        ("green", "The green one"),
    ]
    # A plain sequence keeps help unset.
    plain = _complete(click.Choice(["a", "b"]))
    assert [(i.value, i.help) for i in plain] == [("a", None), ("b", None)]


def test_mapping_prefix_filter():
    choice = click.Choice({"red": "R", "green": "G", "grey": "Y"})
    items = _complete(choice, "gr")
    assert [(i.value, i.help) for i in items] == [("green", "G"), ("grey", "Y")]


def test_empty_and_none_description_leave_help_unset():
    choice = click.Choice({"a": "", "b": None, "c": "see"})
    items = _complete(choice)
    assert [i.help for i in items] == [None, None, "see"]
    assert [i.value for i in items] == ["a", "b", "c"]


def test_case_insensitive_mapping_keeps_description():
    choice = click.Choice({"Alpha": "first", "Beta": "second"}, case_sensitive=False)
    items = _complete(choice, "AL")
    assert [(i.value, i.help) for i in items] == [("alpha", "first")]


def test_enum_keys_with_descriptions():
    class Color(enum.Enum):
        RED = 1
        BLUE = 2

    choice = click.Choice({Color.RED: "warm", Color.BLUE: "cool"})
    items = _complete(choice)
    assert [(i.value, i.help) for i in items] == [("RED", "warm"), ("BLUE", "cool")]
    assert choice.convert("BLUE", None, None) is Color.BLUE


def test_to_info_dict_lists_only_keys():
    choice = click.Choice({"a": "A desc", "b": "B desc"})
    info = choice.to_info_dict()
    assert info["choices"] == ("a", "b")
    assert "A desc" not in str(info)
    assert _complete(choice)[0].help == "A desc"


def test_mapping_conversion_and_zsh_output():
    from click.shell_completion import ZshComplete

    @click.command()
    @click.option("--mode", type=click.Choice({"fast": "Quick run", "slow": ""}))
    def cli(mode):
        pass

    comp = ZshComplete(cli, {}, "cli", "_CLI_COMPLETE")
    items = comp.get_completions(["--mode"], "")
    assert [(i.value, i.help) for i in items] == [("fast", "Quick run"), ("slow", None)]
    assert "Quick run" in comp.format_completion(items[0])
    assert click.Choice({"fast": "x"}).convert("fast", None, None) == "fast"

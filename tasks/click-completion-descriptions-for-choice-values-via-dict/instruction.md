## Completion descriptions for `Choice` via a mapping

`click.Choice` should accept a mapping of `{value: description}` as well as a sequence or other iterable.

### Behaviour
- `Choice(choices, case_sensitive=True)` keeps its signature. `choices` may now be a `collections.abc.Mapping`. The mapping keys become the choices, in order.
- Conversion, metavar, error messages, `repr` and `to_info_dict()` behave exactly as for a sequence of the keys. `to_info_dict()["choices"]` is a tuple of the keys only. Descriptions are not included.
- `Choice.shell_complete(ctx, param, incomplete)` returns `CompletionItem(value, help=description)` for each matching choice. Matching and normalisation are unchanged, including case-insensitive matching.
  - `value` is the normalised string, as before.
  - If a description is empty (`""`) or `None`, `help` stays `None`.
  - Choices from a plain sequence still have `help=None`.
- A mapping with non-string keys, such as enum members, follows the existing enum handling. For example, enum keys complete by member name, and `convert` returns the enum member.
- Zsh, fish and PowerShell show the descriptions through `CompletionItem.help`. Bash ignores `help`, as it already does.
- Add a `.. versionchanged:: 8.6` note to the `Choice` docstring.

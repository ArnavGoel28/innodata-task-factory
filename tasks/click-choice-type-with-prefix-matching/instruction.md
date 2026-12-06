Add prefix matching to `click.Choice`.

## API
`click.Choice(choices, case_sensitive=True, allow_prefix=False)`. The new keyword `allow_prefix` is stored as the attribute `Choice.allow_prefix`.

## Behaviour of `convert` when `allow_prefix=True`
The value is normalized with `normalize_choice` as before, which includes `case_sensitive` handling and `token_normalize_func`.

1. An exact match on a normalized choice always wins, even if it is also a prefix of other choices. For example, with choices `re`, `read` and `remove`, the value `re` converts to `re`.
2. If there is no exact match and the normalized value is a prefix of exactly one normalized choice, `convert` returns that original choice object. For enum choices it returns the enum member.
3. If there is no exact match and the value is a prefix of several choices, `convert` fails with a `click.BadParameter`. The message is `'re' is ambiguous; could be: read, remove, rename`. It uses the `{value!r}` of the raw value, then the normalized names of the matching choices joined by `, ` in their original order.
4. If nothing matches, the usual invalid-choice error is raised. The empty string never counts as a prefix. It gives the usual invalid-choice error, not an ambiguity error.

With `allow_prefix=False`, which is the default, behaviour is unchanged.

## `to_info_dict`
`to_info_dict()` includes `"allow_prefix": True` when prefix matching is enabled. When it is disabled, the key is omitted. This keeps the existing default info dict unchanged, so existing consumers and tests are not affected.

Document the parameter in the class docstring with a `versionchanged:: 8.6` note.

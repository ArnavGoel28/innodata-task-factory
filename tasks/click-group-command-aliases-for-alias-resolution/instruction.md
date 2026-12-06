## Add `Group.alias` for subcommand aliases

Add a method `Group.alias(name: str, *aliases: str) -> None` to `click.Group` (in `src/click/core.py`). It registers extra names for an already-registered subcommand.

### Behaviour
- `Group.get_command(ctx, alias)` returns the real command object. `get_command` with the canonical name still works, and an unknown name still returns `None`.
- `Group.resolve_command(ctx, args)` returns the **canonical** command name as the first element of the tuple, even when `args[0]` is an alias. The command and the remaining args are returned as before.
- Invoking the group with an alias runs the real command. Inside it, `ctx.info_name` and `ctx.command_path` use the canonical name. For example, `cli rm` gives `info_name == 'remove'` and `command_path == 'cli remove'`. This also holds in `chain=True` groups.
- `Group.list_commands` returns only canonical names, unchanged.
- In the help "Commands" section, a command with aliases is shown as `remove (rm, delete)`. Aliases appear in registration order, separated by `, `. Commands without aliases are shown unchanged.

### Errors
- `alias(name, ...)` raises `KeyError` if `name` is not a registered command in `group.commands`.
- It raises `ValueError` if any alias equals an existing command name, an existing alias, or another alias in the same call. This check runs before anything is registered, so a failed call registers none of the aliases.

Add a docstring with a `.. versionadded:: 8.6` note.

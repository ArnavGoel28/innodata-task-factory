# Add line helpers to `click.testing.Result`

Add the following to `Result` in `src/click/testing.py`.

## Properties

- `Result.output_lines -> list[str]`
- `Result.stdout_lines -> list[str]`
- `Result.stderr_lines -> list[str]`

Each property returns `self.output.splitlines()`, `self.stdout.splitlines()` or `self.stderr.splitlines()`. Those three properties already normalize `\r\n` to `\n`, so the lines never contain `\r`.

Behaviour:
- `"a\nb\n"` gives `["a", "b"]`. No trailing empty string is produced.
- `"a\n\nb"` gives `["a", "", "b"]`. Blank lines in the middle are kept.
- Empty text gives `[]`.
- `stderr_lines` reads `self.stderr`, so it raises whatever `Result.stderr` raises. Since 8.2, `Result.stderr` always returns the captured stderr and never raises. Do not add any new `ValueError` or capture check.
- `output_lines` follows the interleaved `output` stream, which mixes stdout and stderr in write order.

## Method

`Result.assert_output_contains(text: str) -> None`

- It returns `None` if `text in self.output`.
- Otherwise it raises `AssertionError`. The message must include `repr(text)` and the full `self.output`. Use the form `f"{text!r} not found in output:\n{self.output}"`.

Add docstrings to all four members, each with `.. versionadded:: 8.6`.

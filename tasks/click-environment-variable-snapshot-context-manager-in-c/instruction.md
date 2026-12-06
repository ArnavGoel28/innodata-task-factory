Implement an environment variable snapshot context manager and argument option in `CliRunner` for Click 8.5.1.

### Feature Requirements
1. **`isolated_environ` context manager**: Add a method `isolated_environ(self, env: cabc.Mapping[str, str | None] | None = None)` to `CliRunner` (and also expose it as a context manager method or similar, or as requested, the context manager/argument option). Specifically, `CliRunner` should support an `isolated_environ` context manager that temporarily modifies or resets environment variables during execution and automatically restores them afterwards. Wait, let's look closer at standard implementations: `CliRunner` can have an `isolated_environ` context manager method or an option. The prompt says: 'Add a `isolated_environ` context manager or argument option to `CliRunner` that temporarily modifies or resets environment variables during test execution and automatically restores them afterwards.' Let's implement `isolated_environ` as a method on `CliRunner` decorated with `@contextlib.contextmanager` that takes an optional `env` dictionary to update or override `os.environ`, restoring the previous state upon exit. Additionally, support passing or resetting environment cleanly, or a context manager that snapshots `os.environ` completely or modifies it.

Let's design `isolated_environ`: 
```python
    @contextlib.contextmanager
    def isolated_environ(
        self, env: cabc.Mapping[str, str | None] | None = None
    ) -> cabc.Generator[None]:
        """A context manager that temporarily modifies or resets environment
        variables during test execution and automatically restores them afterwards.

        :param env: environment variables to set or remove (if value is None).

        .. versionadded:: 8.6
        """
        saved_environ = dict(os.environ)
        try:
            if env:
                for key, value in env.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
            yield
        finally:
            os.environ.clear()
            os.environ.update(saved_environ)
```
Wait, does `CliRunner` also need an option or just the context manager? The instruction states: 'Add a `isolated_environ` context manager or argument option to `CliRunner` that temporarily modifies or resets environment variables during test execution and automatically restores them afterwards.' Implementing `isolated_environ` as a method on `CliRunner` that acts as a context manager fulfills this perfectly.

# Feature Specification: Exception Exit Code Mapping Support

## Introduction

Implement support for custom exit code mapping in Click (version 8.5.1). This feature allows developers to map arbitrary Python exception types (including custom exceptions) to specific non-zero exit codes when unhandled exceptions escape command execution during standalone mode. The configuration can be supplied at both the command level and the context level, supporting inheritance through parent-child context hierarchies.

## Requirements And Public API

### 1. Public API Changes

- Add an `exit_code_map` parameter to `click.Context.__init__`, `click.Command.__init__`, `click.command` decorator, and `click.group` decorator (which delegates to `Command` or its subclass).
- Signature type for the parameter: `exit_code_map: dict[type[BaseException], int] | None = None`.

### 2. Context and Command Integration

- **Context**: The `Context` class must store `exit_code_map`. If `exit_code_map` is not explicitly provided to a child context, it should inherit `exit_code_map` from its parent context if available.
- **Command**: When creating a context from a `Command`, pass the command's `exit_code_map` to the context creation arguments if not already specified.

### 3. Exception Handling and Exit Code Resolution

- During command invocation in standalone mode (`standalone_mode=True`), if an unhandled exception of type `BaseException` (or any subclass) escapes the command callback:
  1. Traverse up the context hierarchy starting from the current context (`ctx` and its `.parent` chain).
  2. Check if any context in the chain defines an `exit_code_map`.
  3. Look up the exception in the `exit_code_map` by checking if the raised exception is an instance of any mapped exception type (`isinstance(e, exc_type)`).
  4. If multiple matching exception types exist (e.g., a base class and a subclass), more specific subclass mappings should be resolved correctly before falling back to parent exception classes.
- If a matching mapped exception is found, the command's exit code should be set to the corresponding mapped integer value.
- If no matching exception type is found in the exit code maps, fall back to Click's standard error handling and default exit codes (e.g., raising the exception or returning standard exit codes for Click exceptions).

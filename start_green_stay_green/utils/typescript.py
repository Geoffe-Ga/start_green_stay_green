"""TypeScript source helpers shared by the scaffold generators."""

from __future__ import annotations

# Prettier's default, repeated in the generated .prettierrc.
PRETTIER_PRINT_WIDTH = 80


def prettier_call(indent: str, function: str, argument: str) -> str:
    """Render a one-argument call statement the way Prettier formats it.

    The argument carries the project's name, so whether the call fits on
    one line depends on how long that name is. Laying it out here keeps a
    new project's format check green for any name.

    Args:
        indent: Whitespace before the statement.
        function: Callee expression.
        argument: The call's only argument.

    Returns:
        The statement, split over three lines when it would not fit on one.
    """
    line = f"{indent}{function}({argument});"
    if len(line) <= PRETTIER_PRINT_WIDTH:
        return line
    return f"{indent}{function}(\n{indent}  {argument},\n{indent});"

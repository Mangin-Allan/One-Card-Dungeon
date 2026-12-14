from collections.abc import Callable

from pygame.font import Font


def fit_text_font(
    text: str,
    font_factory: Callable[[int], Font],
    max_width: int,
    preferred_size: int,
    minimum_size: int,
) -> Font:
    """Choose the largest font size that keeps a single line within its available width."""
    return font_factory(fit_text_size(text, font_factory, max_width, preferred_size, minimum_size))


def fit_text_size(
    text: str,
    font_factory: Callable[[int], Font],
    max_width: int,
    preferred_size: int,
    minimum_size: int,
) -> int:
    """The largest font size, from preferred_size down to minimum_size, that keeps a single line within max_width."""
    for size in range(preferred_size, minimum_size - 1, -1):
        if font_factory(size).size(text)[0] <= max_width:
            return size
    return minimum_size


def wrap_text(text: str, font: Font, max_width: int) -> tuple[str, ...]:
    """
    Wrap text to a pixel width without dropping or changing any characters.

    A line is cut after its last space (which stays at the end of that line, and may hang beyond the width).
    A word longer than the width, with no space to cut at, is cut between two characters.
    """
    lines: list[str] = []
    line = ""
    for character in text:
        line += character
        if character == " ":
            continue
        while len(line) > 1 and font.size(line)[0] > max_width:
            cut = line.rfind(" ", 0, len(line) - 1) + 1 or len(line) - 1
            lines.append(line[:cut])
            line = line[cut:]

    if line:
        lines.append(line)
    return tuple(lines)


def truncate_text(text: str, font: Font, max_width: int) -> str:
    """Shorten a text with "..." so that it fits in a pixel width (unchanged if it already fits)."""
    if font.size(text)[0] <= max_width:
        return text
    while text and font.size(f"{text}...")[0] > max_width:
        text = text[:-1]
    return f"{text}..."

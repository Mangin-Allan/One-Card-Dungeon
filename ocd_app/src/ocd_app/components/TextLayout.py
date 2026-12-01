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
    for size in range(preferred_size, minimum_size - 1, -1):
        font = font_factory(size)
        if font.size(text)[0] <= max_width:
            return font
    return font_factory(minimum_size)


def wrap_text(text: str, font: Font, max_width: int) -> tuple[str, ...]:
    """Wrap text to a pixel width without dropping or changing any characters."""
    lines: list[str] = []
    line = ""
    for character in text:
        candidate = line + character
        if line and font.size(candidate)[0] > max_width:
            lines.append(line)
            line = character
        else:
            line = candidate

    if line:
        lines.append(line)
    return tuple(lines)

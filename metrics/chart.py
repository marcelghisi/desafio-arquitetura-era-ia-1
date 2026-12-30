"""Desenha o gráfico A × I com a Main Sequence, em SVG, só com a biblioteca padrão."""
from collections.abc import Iterable, Iterator
from typing import NamedTuple
from xml.sax.saxutils import escape

WIDTH, HEIGHT = 780, 760
LEFT, TOP, PLOT = 80, 100, 600  # a área do gráfico é um quadrado de 0 a 1 nos dois eixos

FONT_SIZE = 13
LINE_HEIGHT = 16
CHARACTER_WIDTH = 7.6  # estimativa folgada para a fonte do sistema em 13px
MARK = 6

SURFACE, INK, MUTED, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
OUTSIDE, INSIDE = "#257de0", "#dc3c3d"


class Box(NamedTuple):
    left: float
    top: float
    right: float
    bottom: float

    def overlaps(self, other: "Box") -> bool:
        return (self.left < other.right and other.left < self.right
                and self.top < other.bottom and other.top < self.bottom)


class Point(NamedTuple):
    x: float
    y: float
    names: list[str]
    details: str
    in_pain_zone: bool


def x_of(instability: float) -> float:
    return LEFT + PLOT * instability


def y_of(abstractness: float) -> float:
    return TOP + PLOT * (1 - abstractness)


def group_points(components: Iterable) -> list[Point]:
    """Um ponto por posição, com os valores arredondados como no CSV."""
    groups: dict[tuple[float, float], list] = {}
    for component in components:
        position = (round(component.instability, 2), round(component.abstractness, 2))
        groups.setdefault(position, []).append(component)
    return [
        Point(x_of(i), y_of(a), [c.name for c in members],
              f"I = {i:.2f}, A = {a:.2f}, D = {members[0].distance:.2f}", members[0].in_pain_zone)
        for (i, a), members in sorted(groups.items())
    ]


def crosses_main_sequence(box: Box) -> bool:
    # A Main Sequence vai do canto superior esquerdo ao inferior direito da área do gráfico.
    def side(x: float, y: float) -> float:
        return (y - TOP) - (x - LEFT)
    return side(box.left, box.bottom) > -4 and side(box.right, box.top) < 4


def candidate_boxes(point: Point) -> Iterator[Box]:
    """Posições possíveis para o rótulo, da mais próxima do ponto para a mais distante."""
    width = max(map(len, point.names)) * CHARACTER_WIDTH
    height = len(point.names) * LINE_HEIGHT
    for gap in range(12, 400, 12):
        above, below = point.y - gap - height, point.y + gap
        for left, top in (
            (point.x + gap, above), (point.x - width / 2, above), (point.x - gap - width, above),
            (point.x + gap, point.y - height / 2), (point.x - gap - width, point.y - height / 2),
            (point.x + gap, below), (point.x - width / 2, below), (point.x - gap - width, below),
        ):
            yield Box(left, top, left + width, top + height)


def place_labels(points: list[Point]) -> list[Box]:
    """Escolhe, para cada ponto, o primeiro lugar livre. O resultado depende só da entrada."""
    marks = [Box(p.x - MARK - 3, p.y - MARK - 3, p.x + MARK + 3, p.y + MARK + 3) for p in points]
    placed: list[Box] = []
    for point in points:
        def is_free(box: Box) -> bool:
            # Acima da área há uma faixa livre: é onde cabe o rótulo de um ponto com A = 1.
            inside = (box.left >= LEFT + 4 and box.right <= WIDTH - 4
                      and box.top >= TOP - 28 and box.bottom <= TOP + PLOT - 4)
            return inside and not any(map(box.overlaps, marks + placed))

        free = [box for box in candidate_boxes(point) if is_free(box)]
        clear = [box for box in free if not crosses_main_sequence(box)]
        placed.append(next(iter(clear or free), next(candidate_boxes(point))))
    return placed


def text(x: float, y: float, content: str, *, color: str = INK, size: int = FONT_SIZE, extra: str = "") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" font-size="{size}"{extra}>{escape(content)}</text>'


def line(x1: float, y1: float, x2: float, y2: float, color: str, width: float, extra: str = "") -> str:
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{color}" stroke-width="{width}"{extra}/>')


def mark(x: float, y: float, in_pain_zone: bool) -> str:
    """Losango vermelho na zona de dor e círculo azul fora dela, para não depender só da cor."""
    ring = f'stroke="{SURFACE}" stroke-width="2"'
    if in_pain_zone:
        r = MARK + 2
        return (f'<path d="M{x:.1f} {y - r:.1f}L{x + r:.1f} {y:.1f}L{x:.1f} {y + r:.1f}L{x - r:.1f} {y:.1f}Z" '
                f'fill="{INSIDE}" {ring}/>')
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{MARK}" fill="{OUTSIDE}" {ring}/>'


def draw_frame(name: str) -> list[str]:
    right, bottom = LEFT + PLOT, TOP + PLOT
    parts = [
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{SURFACE}"/>',
        text(LEFT, 32, f"Acoplamento dos componentes: {name}", size=18, extra=' font-weight="600"'),
        mark(LEFT + 6, 58, False), text(LEFT + 18, 62, "fora da zona de dor", color=MUTED),
        mark(LEFT + 176, 58, True), text(LEFT + 190, 62, "na zona de dor", color=MUTED),
        f'<path id="pain-zone" d="M{x_of(0):.1f} {y_of(0):.1f}L{x_of(0.5):.1f} {y_of(0):.1f}'
        f'L{x_of(0):.1f} {y_of(0.5):.1f}Z" fill="{INSIDE}" fill-opacity="0.08"/>',
    ]
    middle = ' text-anchor="middle"'
    for step in range(5):
        value = step / 4
        label = f"{value:.2f}".replace(".", ",")
        parts += [
            line(x_of(value), TOP, x_of(value), bottom, AXIS if step == 0 else GRID, 1),
            line(LEFT, y_of(value), right, y_of(value), AXIS if step == 0 else GRID, 1),
            text(x_of(value), bottom + 24, label, color=MUTED, extra=middle),
            text(LEFT - 14, y_of(value) + 4, label, color=MUTED, extra=' text-anchor="end"'),
        ]
    axis_y = TOP + PLOT / 2
    line_x, line_y = x_of(0.5) + 10, y_of(0.5) - 8
    parts += [
        text(LEFT + PLOT / 2, bottom + 48, "I (instabilidade)", extra=middle),
        text(24, axis_y, "A (abstração)", extra=f'{middle} transform="rotate(-90 24 {axis_y:.1f})"'),
        line(x_of(0), y_of(1), x_of(1), y_of(0), INK, 2, ' id="main-sequence"'),
        text(line_x, line_y, "Main Sequence: A + I = 1",
             extra=f'{middle} transform="rotate(45 {line_x:.1f} {line_y:.1f})"'),
        text(x_of(0) + 12, y_of(0.5) + 40, "zona de dor", color=MUTED),
    ]
    return parts


def draw_point(point: Point, box: Box) -> list[str]:
    # A linha sai do ponto e termina na borda mais próxima do rótulo.
    end_x = min(max(point.x, box.left), box.right)
    end_y = min(max(point.y, box.top), box.bottom)
    centered = box.left < point.x < box.right
    anchor, x = ("middle", (box.left + box.right) / 2) if centered else (
        ("end", box.right) if box.right <= point.x else ("start", box.left))
    parts = [
        '<g class="point">',
        f"<title>{escape(', '.join(point.names))}: {escape(point.details)}</title>",
        line(point.x, point.y, end_x, end_y, AXIS, 1),
        mark(point.x, point.y, point.in_pain_zone),
    ]
    for index, name in enumerate(point.names):
        parts.append(text(x, box.top + 12 + index * LINE_HEIGHT, name, extra=f' text-anchor="{anchor}"'))
    return [*parts, "</g>"]


def render(components: Iterable, name: str) -> str:
    points = group_points(components)
    body = draw_frame(name)
    for point, box in zip(points, place_labels(points)):
        body += draw_point(point, box)
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" '
        'font-family="system-ui, -apple-system, Segoe UI, Roboto, sans-serif">',
        *body,
        "</svg>",
        "",
    ])

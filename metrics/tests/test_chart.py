import unittest
from xml.etree import ElementTree

import support  # noqa: F401  (põe metrics/ no caminho de import)

import chart
from coupling import Component

SVG = "{http://www.w3.org/2000/svg}"


class ChartTest(unittest.TestCase):
    def render(self, *components):
        return ElementTree.fromstring(chart.render(components, "sample"))

    def points(self, svg):
        """{nomes: (x, y)} das marcas desenhadas; o losango é lido pelo vértice de cima."""
        found = {}
        for group in svg.iter(f"{SVG}g"):
            names = tuple(text.text for text in group.iter(f"{SVG}text"))
            circle = group.find(f"{SVG}circle")
            if circle is not None:
                found[names] = (float(circle.get("cx")), float(circle.get("cy")))
            else:
                x, y = group.find(f"{SVG}path").get("d")[1:].split("L")[0].split()
                found[names] = (float(x), float(y) + chart.MARK + 2)
        return found

    def test_points_are_drawn_at_their_values(self):
        svg = self.render(
            Component("main", ca=0, ce=5, abstractness=0.0),
            Component("ports", ca=3, ce=0, abstractness=1.0),
            Component("half", ca=1, ce=1, abstractness=0.5),
            Component("config", ca=6, ce=0, abstractness=0.0),
        )
        self.assertEqual(self.points(svg), {
            ("config",): (80, 700), ("ports",): (80, 100), ("half",): (380, 400), ("main",): (680, 700)})

    def test_main_sequence_goes_from_abstract_to_unstable(self):
        line = self.render(Component("a", 1, 1, 0.0)).find(f"{SVG}line[@id='main-sequence']")
        self.assertEqual([float(line.get(k)) for k in ("x1", "y1", "x2", "y2")], [80, 100, 680, 700])

    def test_axes_main_sequence_and_pain_zone_are_named(self):
        texts = [text.text for text in self.render(Component("a", 1, 1, 0.0)).iter(f"{SVG}text")]
        for expected in ("I (instabilidade)", "A (abstração)", "Main Sequence: A + I = 1", "zona de dor", "0,00", "1,00"):
            self.assertIn(expected, texts)

    def test_same_values_share_one_point_with_all_names(self):
        svg = self.render(Component("classification", 1, 3, 0.0), Component("extraction", 1, 3, 0.0),
                          Component("report", 1, 4, 0.0))
        self.assertEqual(set(self.points(svg)), {("classification", "extraction"), ("report",)})

    def test_pain_zone_uses_a_different_shape(self):
        svg = self.render(Component("config", 6, 0, 0.0), Component("main", 0, 5, 0.0))
        shapes = {group.find(f"{SVG}text").text: group.find(f"{SVG}path") is not None for group in svg.iter(f"{SVG}g")}
        self.assertEqual(shapes, {"config": True, "main": False})

    def test_names_are_escaped(self):
        self.assertIn(("a<b>&c",), self.points(self.render(Component("a<b>&c", 1, 1, 0.0))))

    def test_labels_do_not_overlap(self):
        components = [Component(f"component.number{n}", ca=n % 4 + 1, ce=n % 7, abstractness=n % 3 / 10)
                      for n in range(16)]
        boxes = chart.place_labels(chart.group_points(components))
        for index, box in enumerate(boxes):
            self.assertFalse(any(map(box.overlaps, boxes[index + 1:])))

    def test_label_of_a_fully_abstract_component_stays_off_the_line(self):
        box, = chart.place_labels(chart.group_points([Component("ports", 5, 0, 1.0)]))
        self.assertFalse(chart.crosses_main_sequence(box))

    def test_same_input_gives_the_same_file(self):
        components = [Component("a", 1, 3, 0.0), Component("b", 4, 1, 0.5)]
        self.assertEqual(chart.render(components, "x"), chart.render(components, "x"))


class PainZoneTest(unittest.TestCase):
    def test_limits(self):
        for ca, ce, abstractness, expected in (
            (4, 1, 0.0, True), (1, 1, 0.0, False), (3, 1, 0.25, True), (3, 1, 0.3, False), (1, 0, 0.5, False)):
            with self.subTest(ca=ca, ce=ce, a=abstractness):
                self.assertEqual(Component("x", ca, ce, abstractness).in_pain_zone, expected)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from backend.exo_parser import ExoSection, ExoTemplateError, parse_exo_template
from backend.exo_writer import assign_frames, build_srt


FIXTURES = json.loads((Path(__file__).parent / "fixtures" / "exo-rounding.json").read_text(encoding="utf-8"))


class ExoRoundingParityTests(unittest.TestCase):
    def test_frame_cases(self):
        for fixture in FIXTURES["frameCases"]:
            with self.subTest(name=fixture["name"]):
                result = assign_frames(copy.deepcopy(fixture["segments"]), fixture["fps"], {"a": 1, "b": 2})
                self.assertEqual([[s["start_frame"], s["end_frame"]] for s in result], fixture["expected"])

    def test_srt_cases(self):
        for fixture in FIXTURES["srtCases"]:
            with self.subTest(expected=fixture["expected"]):
                self.assertEqual(build_srt(fixture["segments"]), fixture["expected"])


class ExoTemplateSelectionTests(unittest.TestCase):
    def test_shared_selection_cases(self):
        fixtures = json.loads((Path(__file__).parent / "fixtures" / "exo-template-selection.json").read_text(encoding="utf-8"))
        for fixture in fixtures:
            with self.subTest(name=fixture["name"]):
                expected = fixture["expected"]
                if "error" in expected:
                    with self.assertRaises(ExoTemplateError) as caught:
                        parse_exo_template(fixture["content"], "a", "fixture.exo", "utf-8")
                    self.assertEqual(caught.exception.code, expected["error"])
                    continue
                result = parse_exo_template(fixture["content"], "a", "fixture.exo", "utf-8")
                self.assertEqual(json.loads(json.dumps(result)), {
                    "speaker_id": "a", "template_source": "fixture.exo",
                    "file_encoding": "utf-8", **expected,
                })

    def test_only_selected_candidate_scans_siblings(self):
        class CountedSections(list):
            iterations = 0
            visits = 0

            def __iter__(self):
                self.iterations += 1
                for item in super().__iter__():
                    self.visits += 1
                    yield item

        sections = CountedSections([ExoSection("[exedit]", [])])
        for index in range(100):
            sections.extend([
                ExoSection(f"[{index}]", [("layer", str(index))]),
                ExoSection(f"[{index}.0]", [("text", "字幕テスト" if index == 99 else "ordinary text")]),
                ExoSection(f"[{index}.1]", [("unknown", "keep")]),
            ])
        with patch("backend.exo_parser._parse_sections", return_value=sections):
            result = parse_exo_template("", "a", "fixture.exo", "utf-8")
        self.assertEqual(result["text_section_key"], "[99.0]")
        self.assertEqual([s["name"] for s in result["object_sections"]], ["[99]", "[99.0]", "[99.1]"])
        self.assertEqual(sections.iterations, 3)
        # One partial [exedit] lookup + two complete passes (candidate scan and selected siblings).
        self.assertEqual(sections.visits, 1 + 2 * len(sections))


if __name__ == "__main__":
    unittest.main()

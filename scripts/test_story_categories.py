#!/usr/bin/env python3
"""Exercise optional story tags without changing the real catalog or any media."""
import copy
import unittest
from unittest.mock import patch

import build_works as build


class StoryCategoriesTest(unittest.TestCase):
    def test_optional_and_fixed_multilabel_values(self):
        self.assertEqual(build.checked_story_categories({"slug": "fixture"}), ())
        self.assertEqual(
            build.checked_story_categories({"slug": "fixture", "story_categories": ["story", "character"]}),
            ("character", "story"),
        )
        for tags in (None, "story", ["plot"], ["story", "story"], [42], [{}]):
            with self.subTest(tags=tags), self.assertRaises(SystemExit):
                build.checked_story_categories({"slug": "fixture", "story_categories": tags})

    def test_only_granted_works_can_contribute_filters_and_badges(self):
        fixture_rows = copy.deepcopy(build.CATALOG["works"][:3])
        fixture_students = copy.deepcopy(build.STUDENTS_BY_CODE)
        self.assertEqual(len(fixture_rows), 3)
        for row, consent, tags in zip(
            fixture_rows,
            ("granted", "denied", "unknown"),
            (["character", "story"], ["environment"], ["environment"]),
        ):
            row["story_categories"] = tags
            fixture_students[row["student_code"]]["consent_status"] = consent
        fixture_slugs = {row["slug"] for row in fixture_rows}
        fixture_works = [work for work in build.DATA["works"] if work["slug"] in fixture_slugs]
        with patch.object(build, "CATALOG", {"works": fixture_rows}), patch.object(
            build, "DATA", {"works": fixture_works}
        ), patch.object(build, "STUDENTS_BY_CODE", fixture_students):
            works = build.load_granted_works()
        self.assertEqual(len(works), 1)
        self.assertEqual(works[0]["slug"], fixture_rows[0]["slug"])
        self.assertEqual(works[0]["story_categories"], ("character", "story"))
        controls = build.story_filter_row(works)
        self.assertIn("data-story-filters hidden", controls)
        self.assertIn("故事分类", controls)
        self.assertIn("角色", controls)
        self.assertIn("剧情", controls)
        self.assertNotIn('data-value="environment"', controls)
        with patch.object(build, "picture", return_value="<picture></picture>"), patch.object(
            build, "share_buttons", return_value=""
        ):
            self.assertIn('data-story-categories="character story"', build.tile(works[0]))
        self.assertIn("剧情", build.story_badges(works[0]))

    def test_untagged_works_leave_the_view_unchanged(self):
        self.assertEqual(build.story_filter_row([{"story_categories": ()}]), "")
        self.assertEqual(build.story_badges({}), "")


if __name__ == "__main__":
    unittest.main()

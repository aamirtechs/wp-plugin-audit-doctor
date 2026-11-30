"""Tests for wp_plugin_audit_doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import wp_plugin_audit_doctor as wpd

AS_OF = datetime(2026, 11, 18, tzinfo=timezone.utc)

HEADER = ("plugin_id,name,slug,version,latest_version,active,"
          "last_updated,active_installs,tested_up_to,requires_php,"
          "author\n")

SAMPLE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "examples", "plugins.csv")
CLEAN_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "examples", "clean.csv")
WARNINGS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "examples", "warnings-only.csv")


def make_plugin(**overrides):
    """Build one plugin dict with sane defaults."""
    plugin = {"id": "G-1",
              "name": "Contact Form 7",
              "slug": "contact-form-7",
              "version": (6, 0, 9),
              "latest_version": (6, 0, 9),
              "active": True,
              "last_updated": datetime(2026, 11, 5,
                                       tzinfo=timezone.utc),
              "active_installs": 5000000,
              "tested_up_to": (6, 9),
              "requires_php": (7, 4),
              "author": "Takayuki Miyoshi",
              "version_invalid": False,
              "latest_invalid": False,
              "installs_invalid": False,
              "tested_invalid": False,
              "php_invalid": False,
              "updated_invalid": False,
              "active_unknown": False,
              "line": 2}
    plugin.update(overrides)
    return plugin


def run_audit(plugins, **kwargs):
    """Run audit with the pinned as-of date."""
    return wpd.audit(plugins, AS_OF, **kwargs)


def rules(findings):
    """Return the rule names of a findings list."""
    return [item.rule for item in findings]


def write_csv(text):
    """Write CSV text to a temp file and return its path."""
    handle = tempfile.NamedTemporaryFile(
        mode="w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write(text)
    handle.close()
    return handle.name


class TestParseDate(unittest.TestCase):
    def test_iso_date(self):
        self.assertEqual(wpd.parse_date("2026-11-18"),
                         datetime(2026, 11, 18, tzinfo=timezone.utc))

    def test_iso_datetime_with_z(self):
        self.assertEqual(wpd.parse_date("2026-11-18T08:00:00Z"),
                         datetime(2026, 11, 18, 8, 0,
                                  tzinfo=timezone.utc))

    def test_iso_datetime_with_offset(self):
        parsed = wpd.parse_date("2026-11-18T10:00:00+02:00")
        self.assertEqual(parsed.hour, 10)
        self.assertIsNotNone(parsed.tzinfo)

    def test_day_month_year_slashes(self):
        self.assertEqual(wpd.parse_date("18/11/2026"),
                         datetime(2026, 11, 18, tzinfo=timezone.utc))

    def test_empty_returns_none(self):
        self.assertIsNone(wpd.parse_date(""))
        self.assertIsNone(wpd.parse_date("   "))
        self.assertIsNone(wpd.parse_date(None))

    def test_invalid_returns_none(self):
        self.assertIsNone(wpd.parse_date("not-a-date"))
        self.assertIsNone(wpd.parse_date("2026-13-40"))


class TestParseInt(unittest.TestCase):
    def test_plain_number(self):
        self.assertEqual(wpd.parse_int("5000"), (5000, True))

    def test_thousands_commas(self):
        self.assertEqual(wpd.parse_int("5,000,000"), (5000000, True))

    def test_empty_is_valid_none(self):
        self.assertEqual(wpd.parse_int(""), (None, True))
        self.assertEqual(wpd.parse_int(None), (None, True))

    def test_non_number_is_invalid(self):
        self.assertEqual(wpd.parse_int("abc"), (None, False))

    def test_negative_is_invalid(self):
        self.assertEqual(wpd.parse_int("-5"), (None, False))


class TestParseVersion(unittest.TestCase):
    def test_three_parts(self):
        self.assertEqual(wpd.parse_version("6.0.9"), (6, 0, 9))

    def test_two_parts(self):
        self.assertEqual(wpd.parse_version("6.9"), (6, 9))

    def test_single_part(self):
        self.assertEqual(wpd.parse_version("8"), (8,))

    def test_four_parts(self):
        self.assertEqual(wpd.parse_version("1.2.3.4"), (1, 2, 3, 4))

    def test_prerelease_suffix_ignored(self):
        self.assertEqual(wpd.parse_version("6.0.9-beta"), (6, 0, 9))

    def test_build_suffix_ignored(self):
        self.assertEqual(wpd.parse_version("1.2.0+build5"), (1, 2, 0))

    def test_non_numeric_part_is_invalid(self):
        self.assertIsNone(wpd.parse_version("v2.x"))
        self.assertIsNone(wpd.parse_version("six-point-nine"))

    def test_empty_returns_none(self):
        self.assertIsNone(wpd.parse_version(""))
        self.assertIsNone(wpd.parse_version(None))


class TestCompareVersions(unittest.TestCase):
    def test_equal(self):
        self.assertEqual(wpd.compare_versions((6, 9), (6, 9)), 0)

    def test_equal_with_padding(self):
        self.assertEqual(wpd.compare_versions((6, 9), (6, 9, 0)), 0)

    def test_less(self):
        self.assertEqual(wpd.compare_versions((2, 4, 1), (3, 0, 0)), -1)

    def test_greater(self):
        self.assertEqual(wpd.compare_versions((3, 0, 0), (2, 4, 1)), 1)

    def test_minor_ten_beats_minor_nine(self):
        self.assertEqual(wpd.compare_versions((1, 10), (1, 9)), 1)


class TestWpVersionLag(unittest.TestCase):
    def test_same_version_no_lag(self):
        self.assertEqual(wpd.wp_version_lag((6, 9), (6, 9)), 0)

    def test_one_minor_behind(self):
        self.assertEqual(wpd.wp_version_lag((6, 8), (6, 9)), 1)

    def test_eight_minor_behind(self):
        self.assertEqual(wpd.wp_version_lag((6, 1), (6, 9)), 8)

    def test_tested_newer_is_negative(self):
        self.assertEqual(wpd.wp_version_lag((6, 9), (6, 8)), -1)

    def test_major_bump_counts_as_one(self):
        self.assertEqual(wpd.wp_version_lag((6, 9), (7, 0)), 1)


class TestParseFlag(unittest.TestCase):
    def test_yes_values(self):
        for value in ("yes", "y", "true", "1", "on", "active", "YES"):
            self.assertTrue(wpd.parse_flag(value), value)

    def test_no_values(self):
        for value in ("no", "n", "false", "0", "off", "inactive",
                      "NO"):
            self.assertFalse(wpd.parse_flag(value), value)

    def test_empty_is_false(self):
        self.assertFalse(wpd.parse_flag(""))
        self.assertFalse(wpd.parse_flag(None))

    def test_unknown_returns_none(self):
        self.assertIsNone(wpd.parse_flag("maybe"))
        self.assertIsNone(wpd.parse_flag("sometimes"))


class TestParseCsv(unittest.TestCase):
    def test_header_aliases(self):
        text = ("plugin,plugin_name,plugin_slug,version,latest,"
                "is_active,updated,installs,tested,php,author\n"
                "G-1,Test Plugin,test-plugin,1.0.0,1.0.0,yes,"
                "2026-11-01,1000,6.9,7.4,Dev\n")
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(plugins), 1)
        self.assertEqual(plugins[0]["id"], "G-1")
        self.assertEqual(plugins[0]["name"], "Test Plugin")
        self.assertEqual(plugins[0]["version"], (1, 0, 0))
        self.assertEqual(plugins[0]["latest_version"], (1, 0, 0))
        self.assertTrue(plugins[0]["active"])
        self.assertEqual(plugins[0]["active_installs"], 1000)
        self.assertEqual(plugins[0]["tested_up_to"], (6, 9))
        self.assertEqual(plugins[0]["requires_php"], (7, 4))
        self.assertEqual(findings, [])

    def test_bom_header_handled(self):
        path = write_csv("\ufeff" + HEADER +
                         "G-1,Test,test,1.0.0,1.0.0,yes,2026-11-01,"
                         "1000,6.9,7.4,Dev\n")
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(plugins), 1)
        self.assertEqual(findings, [])

    def test_missing_plugin_id_column_errors(self):
        path = write_csv("name,slug\nTest,test\n")
        try:
            with self.assertRaises(ValueError):
                wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)

    def test_empty_file_errors(self):
        path = write_csv("")
        try:
            with self.assertRaises(ValueError):
                wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)

    def test_missing_file_errors(self):
        with self.assertRaises(ValueError):
            wpd.parse_csv("/nonexistent/plugins.csv", AS_OF)

    def test_malformed_row_skipped_and_reported(self):
        text = HEADER + "G-1,Test,test,1.0.0\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(plugins, [])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "malformed-row")
        self.assertEqual(findings[0].severity, "error")

    def test_blank_lines_skipped_silently(self):
        text = HEADER + "\nG-1,Test,test,1.0.0,1.0.0,yes,2026-11-01," \
            "1000,6.9,7.4,Dev\n\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(plugins), 1)
        self.assertEqual(findings, [])

    def test_extra_columns_ignored(self):
        text = HEADER.rstrip("\n") + ",extra\n" \
            "G-1,Test,test,1.0.0,1.0.0,yes,2026-11-01,1000,6.9," \
            "7.4,Dev,ignored\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(plugins), 1)
        self.assertEqual(findings, [])

    def test_invalid_date_reported(self):
        text = HEADER + "G-1,Test,test,1.0.0,1.0.0,yes,not-a-date," \
            "1000,6.9,7.4,Dev\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "invalid-date")
        self.assertTrue(plugins[0]["updated_invalid"])

    def test_invalid_installs_reported(self):
        text = HEADER + "G-1,Test,test,1.0.0,1.0.0,yes,2026-11-01," \
            "abc,6.9,7.4,Dev\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "invalid-installs")
        self.assertTrue(plugins[0]["installs_invalid"])

    def test_invalid_version_reported(self):
        text = HEADER + "G-1,Test,test,v2.x,2.0.0,yes,2026-11-01," \
            "1000,6.9,7.4,Dev\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "invalid-version")
        self.assertTrue(plugins[0]["version_invalid"])

    def test_invalid_tested_up_to_reported(self):
        text = HEADER + "G-1,Test,test,1.0.0,1.0.0,yes,2026-11-01," \
            "1000,six,7.4,Dev\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "invalid-tested-up-to")

    def test_invalid_php_reported(self):
        text = HEADER + "G-1,Test,test,1.0.0,1.0.0,yes,2026-11-01," \
            "1000,6.9,php-eight,Dev\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "invalid-php-required")

    def test_unknown_active_flag_reported(self):
        text = HEADER + "G-1,Test,test,1.0.0,1.0.0,maybe,2026-11-01," \
            "1000,6.9,7.4,Dev\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "unknown-active-flag")
        self.assertTrue(plugins[0]["active_unknown"])
        self.assertIsNone(plugins[0]["active"])

    def test_empty_active_means_inactive(self):
        text = HEADER + "G-1,Test,test,1.0.0,1.0.0,,2026-11-01," \
            "1000,6.9,7.4,Dev\n"
        path = write_csv(text)
        try:
            plugins, findings = wpd.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertFalse(plugins[0]["active"])
        self.assertEqual(findings, [])


class TestStaleAndAbandoned(unittest.TestCase):
    def test_fresh_plugin_clean(self):
        findings = run_audit([make_plugin()])
        self.assertEqual(findings, [])

    def test_exactly_365_days_passes(self):
        plugin = make_plugin(last_updated=datetime(
            2025, 11, 18, tzinfo=timezone.utc))
        self.assertEqual(run_audit([plugin]), [])

    def test_366_days_is_stale(self):
        plugin = make_plugin(last_updated=datetime(
            2025, 11, 17, tzinfo=timezone.utc))
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["stale-plugin"])
        self.assertEqual(found[0].severity, "error")

    def test_exactly_730_days_is_stale_not_abandoned(self):
        plugin = make_plugin(last_updated=datetime(
            2024, 11, 18, tzinfo=timezone.utc))
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["stale-plugin"])

    def test_731_days_is_abandoned(self):
        plugin = make_plugin(last_updated=datetime(
            2024, 11, 17, tzinfo=timezone.utc))
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["abandoned-plugin"])
        self.assertEqual(found[0].severity, "error")

    def test_custom_stale_days(self):
        plugin = make_plugin(last_updated=datetime(
            2026, 10, 19, tzinfo=timezone.utc))
        self.assertEqual(run_audit([plugin], stale_days=30), [])
        found = run_audit([plugin], stale_days=29)
        self.assertEqual(rules(found), ["stale-plugin"])

    def test_custom_abandoned_days(self):
        plugin = make_plugin(last_updated=datetime(
            2025, 11, 17, tzinfo=timezone.utc))
        found = run_audit([plugin], abandoned_days=300)
        self.assertEqual(rules(found), ["abandoned-plugin"])

    def test_missing_last_updated_warns(self):
        plugin = make_plugin(last_updated=None)
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["missing-last-updated"])
        self.assertEqual(found[0].severity, "warning")

    def test_invalid_date_does_not_also_warn_missing(self):
        plugin = make_plugin(last_updated=None, updated_invalid=True)
        self.assertEqual(run_audit([plugin]), [])


class TestUpdateAvailable(unittest.TestCase):
    def test_newer_latest_is_warning(self):
        plugin = make_plugin(version=(2, 4, 1),
                             latest_version=(3, 0, 0))
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["update-available"])
        self.assertEqual(found[0].severity, "warning")

    def test_equal_versions_no_finding(self):
        self.assertEqual(run_audit([make_plugin()]), [])

    def test_older_latest_no_finding(self):
        plugin = make_plugin(version=(3, 0, 0),
                             latest_version=(2, 4, 1))
        self.assertEqual(run_audit([plugin]), [])

    def test_missing_version_warns(self):
        plugin = make_plugin(version=None)
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["missing-version"])

    def test_invalid_version_does_not_also_warn_missing(self):
        plugin = make_plugin(version=None, version_invalid=True)
        self.assertEqual(run_audit([plugin]), [])

    def test_missing_latest_skips_update_check(self):
        plugin = make_plugin(latest_version=None)
        self.assertEqual(run_audit([plugin]), [])


class TestInactiveAndInstalls(unittest.TestCase):
    def test_active_plugin_no_finding(self):
        self.assertEqual(run_audit([make_plugin()]), [])

    def test_inactive_plugin_warns(self):
        plugin = make_plugin(active=False)
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["inactive-installed"])
        self.assertEqual(found[0].severity, "warning")

    def test_unknown_active_no_inactive_finding(self):
        plugin = make_plugin(active=None, active_unknown=True)
        self.assertEqual(run_audit([plugin]), [])

    def test_low_installs_warns(self):
        plugin = make_plugin(active_installs=999)
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["low-installs"])

    def test_exactly_min_installs_passes(self):
        plugin = make_plugin(active_installs=1000)
        self.assertEqual(run_audit([plugin]), [])

    def test_custom_min_installs(self):
        plugin = make_plugin(active_installs=500)
        found = run_audit([plugin], min_installs=100)
        self.assertEqual(found, [])
        found = run_audit([plugin], min_installs=501)
        self.assertEqual(rules(found), ["low-installs"])

    def test_missing_installs_no_finding(self):
        plugin = make_plugin(active_installs=None)
        self.assertEqual(run_audit([plugin]), [])


class TestTestedUpTo(unittest.TestCase):
    def test_current_version_no_finding(self):
        self.assertEqual(run_audit([make_plugin()]), [])

    def test_one_release_behind_is_warning(self):
        plugin = make_plugin(tested_up_to=(6, 8))
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["outdated-tested-up-to"])
        self.assertEqual(found[0].severity, "warning")

    def test_two_releases_behind_is_warning(self):
        plugin = make_plugin(tested_up_to=(6, 7))
        found = run_audit([plugin])
        self.assertEqual(found[0].severity, "warning")

    def test_three_releases_behind_is_error(self):
        plugin = make_plugin(tested_up_to=(6, 6))
        found = run_audit([plugin])
        self.assertEqual(found[0].severity, "error")

    def test_max_wp_lag_zero_makes_one_behind_an_error(self):
        plugin = make_plugin(tested_up_to=(6, 8))
        found = run_audit([plugin], max_wp_lag=0)
        self.assertEqual(found[0].severity, "error")

    def test_older_current_wp_clears_lag(self):
        plugin = make_plugin(tested_up_to=(6, 5))
        found = run_audit([plugin], current_wp="6.5")
        self.assertEqual(found, [])

    def test_tested_newer_than_current_no_finding(self):
        plugin = make_plugin(tested_up_to=(7, 0))
        self.assertEqual(run_audit([plugin]), [])

    def test_missing_tested_up_to_no_finding(self):
        plugin = make_plugin(tested_up_to=None)
        self.assertEqual(run_audit([plugin]), [])


class TestPhpVersion(unittest.TestCase):
    def test_requires_newer_php_is_error(self):
        plugin = make_plugin(requires_php=(8, 3))
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["php-version-mismatch"])
        self.assertEqual(found[0].severity, "error")

    def test_requires_same_php_no_finding(self):
        plugin = make_plugin(requires_php=(8, 2))
        self.assertEqual(run_audit([plugin]), [])

    def test_requires_older_php_no_finding(self):
        plugin = make_plugin(requires_php=(7, 4))
        self.assertEqual(run_audit([plugin]), [])

    def test_newer_current_php_clears_mismatch(self):
        plugin = make_plugin(requires_php=(8, 3))
        found = run_audit([plugin], current_php="8.3")
        self.assertEqual(found, [])

    def test_missing_php_no_finding(self):
        plugin = make_plugin(requires_php=None)
        self.assertEqual(run_audit([plugin]), [])


class TestDuplicatesAndMissing(unittest.TestCase):
    def test_duplicate_slug_case_insensitive(self):
        first = make_plugin(id="G-1", slug="My-Plugin")
        second = make_plugin(id="G-2", slug="my-plugin")
        found = run_audit([first, second])
        self.assertEqual(rules(found), ["duplicate-slug"])
        self.assertEqual(found[0].plugin, "G-2")
        self.assertEqual(found[0].severity, "error")

    def test_three_same_slugs_reported_twice(self):
        plugins = [make_plugin(id="G-%d" % n, slug="same-slug")
                   for n in (1, 2, 3)]
        found = run_audit(plugins)
        self.assertEqual(rules(found),
                         ["duplicate-slug", "duplicate-slug"])
        self.assertEqual([item.plugin for item in found],
                         ["G-2", "G-3"])

    def test_empty_slugs_not_duplicates(self):
        first = make_plugin(id="G-1", slug="")
        second = make_plugin(id="G-2", slug="")
        found = run_audit([first, second])
        self.assertEqual([item.rule for item in found],
                         ["missing-slug", "missing-slug"])

    def test_missing_name_is_error(self):
        plugin = make_plugin(name="")
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["missing-name"])
        self.assertEqual(found[0].severity, "error")

    def test_missing_slug_is_warning(self):
        plugin = make_plugin(slug="")
        found = run_audit([plugin])
        self.assertEqual(rules(found), ["missing-slug"])
        self.assertEqual(found[0].severity, "warning")


class TestRiskScoreAndLevel(unittest.TestCase):
    def test_score_weights(self):
        self.assertEqual(wpd.risk_score(0, 0), 0)
        self.assertEqual(wpd.risk_score(1, 0), 10)
        self.assertEqual(wpd.risk_score(0, 1), 3)
        self.assertEqual(wpd.risk_score(2, 2), 26)

    def test_level_thresholds(self):
        self.assertEqual(wpd.risk_level(0), "LOW")
        self.assertEqual(wpd.risk_level(3), "LOW")
        self.assertEqual(wpd.risk_level(6), "MEDIUM")
        self.assertEqual(wpd.risk_level(19), "MEDIUM")
        self.assertEqual(wpd.risk_level(20), "HIGH")

    def test_risk_table_ranks_by_score_then_installs(self):
        low = make_plugin(id="G-1", slug="aaa",
                          active_installs=100000,
                          active=False)
        high = make_plugin(id="G-2", slug="zzz",
                           active_installs=100,
                           tested_up_to=(6, 1),
                           last_updated=datetime(
                               2023, 1, 1, tzinfo=timezone.utc))
        clean = make_plugin(id="G-3", slug="mmm")
        findings = run_audit([low, high, clean])
        table = wpd.risk_table([low, high, clean], findings, AS_OF)
        self.assertEqual([row["plugin"] for row in table],
                         ["G-2", "G-1"])
        self.assertEqual(table[0]["risk"], "HIGH")
        self.assertEqual(table[1]["risk"], "LOW")

    def test_risk_table_installs_break_score_ties(self):
        first = make_plugin(id="G-1", slug="aaa",
                            active_installs=5000, active=False)
        second = make_plugin(id="G-2", slug="bbb",
                             active_installs=9000, active=False)
        findings = run_audit([first, second])
        table = wpd.risk_table([first, second], findings, AS_OF)
        self.assertEqual([row["plugin"] for row in table],
                         ["G-2", "G-1"])

    def test_risk_table_slug_breaks_full_ties(self):
        first = make_plugin(id="G-1", slug="zzz",
                            active_installs=5000, active=False)
        second = make_plugin(id="G-2", slug="aaa",
                             active_installs=5000, active=False)
        findings = run_audit([first, second])
        table = wpd.risk_table([first, second], findings, AS_OF)
        self.assertEqual([row["plugin"] for row in table],
                         ["G-2", "G-1"])

    def test_risk_table_includes_plugin_without_last_updated(self):
        plugin = make_plugin(last_updated=None)
        findings = run_audit([plugin])
        table = wpd.risk_table([plugin], findings, AS_OF)
        self.assertEqual(len(table), 1)
        self.assertIsNone(table[0]["last_updated"])


class TestSummarize(unittest.TestCase):
    def test_sample_file_counts(self):
        plugins, findings = wpd.parse_csv(SAMPLE_PATH, AS_OF)
        findings.extend(run_audit(plugins))
        summary = wpd.summarize(plugins, findings, AS_OF)
        self.assertEqual(summary["plugins"], 27)
        self.assertEqual(summary["findings"], 34)
        self.assertEqual(summary["errors"], 18)
        self.assertEqual(summary["warnings"], 16)
        self.assertEqual(summary["active"], 24)
        self.assertEqual(summary["inactive"], 3)
        self.assertEqual(summary["stale_plugins"], 2)
        self.assertEqual(summary["abandoned_plugins"], 3)
        self.assertEqual(summary["updates_available"], 2)
        self.assertEqual(summary["duplicate_slugs"], 1)
        self.assertEqual(summary["total_installs"], 10235070)

    def test_sample_risk_table_head(self):
        plugins, findings = wpd.parse_csv(SAMPLE_PATH, AS_OF)
        findings.extend(run_audit(plugins))
        summary = wpd.summarize(plugins, findings, AS_OF)
        table = summary["risk_table"]
        self.assertEqual(len(table), 21)
        self.assertEqual(table[0]["plugin"], "G-117")
        self.assertEqual(table[0]["risk"], "HIGH")
        self.assertEqual(table[0]["score"], 26)
        self.assertEqual(table[1]["plugin"], "G-107")
        self.assertEqual(table[2]["plugin"], "G-103")

    def test_clean_file_summary(self):
        plugins, findings = wpd.parse_csv(CLEAN_PATH, AS_OF)
        findings.extend(run_audit(plugins))
        summary = wpd.summarize(plugins, findings, AS_OF)
        self.assertEqual(summary["plugins"], 4)
        self.assertEqual(summary["findings"], 0)
        self.assertEqual(summary["total_installs"], 10003500)
        self.assertEqual(summary["risk_table"], [])

    def test_warnings_only_summary(self):
        plugins, findings = wpd.parse_csv(WARNINGS_PATH, AS_OF)
        findings.extend(run_audit(plugins))
        summary = wpd.summarize(plugins, findings, AS_OF)
        self.assertEqual(summary["plugins"], 2)
        self.assertEqual(summary["findings"], 3)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 3)


class TestRender(unittest.TestCase):
    def test_text_report_contains_summary_lines(self):
        plugins, findings = wpd.parse_csv(SAMPLE_PATH, AS_OF)
        findings.extend(run_audit(plugins))
        summary = wpd.summarize(plugins, findings, AS_OF)
        text = wpd.render_text(plugins, findings, summary)
        self.assertIn("Plugins: 27, findings: 34, errors: 18, "
                      "warnings: 16", text)
        self.assertIn("Total active installs: 10,235,070", text)
        self.assertIn("Risk table:", text)
        self.assertIn("G-117", text)

    def test_text_report_clean_file(self):
        plugins, findings = wpd.parse_csv(CLEAN_PATH, AS_OF)
        findings.extend(run_audit(plugins))
        summary = wpd.summarize(plugins, findings, AS_OF)
        text = wpd.render_text(plugins, findings, summary)
        self.assertIn("All plugins clean.", text)
        self.assertIn("Plugins: 4, findings: 0", text)

    def test_json_report_structure(self):
        plugins, findings = wpd.parse_csv(SAMPLE_PATH, AS_OF)
        findings.extend(run_audit(plugins))
        summary = wpd.summarize(plugins, findings, AS_OF)
        report = json.loads(wpd.render_json(plugins, findings,
                                            summary))
        self.assertEqual(report["plugins"], 27)
        self.assertEqual(report["findings"][0]["rule"], "invalid-date")
        self.assertEqual(report["risk_table"][0]["plugin"], "G-117")
        self.assertEqual(report["risk_table"][0]["score"], 26)
        self.assertEqual(len(report["findings"]), 34)

    def test_finding_str_format(self):
        finding = wpd.Finding("G-1", "stale-plugin", "error",
                              "too old")
        self.assertEqual(str(finding),
                         "ERROR [stale-plugin] G-1: too old")
        self.assertEqual(finding.as_dict(),
                         {"plugin": "G-1", "rule": "stale-plugin",
                          "severity": "error", "message": "too old"})


class TestMain(unittest.TestCase):
    def run_main(self, argv):
        """Run main capturing stdout and stderr."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = wpd.main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_sample_check_exits_1(self):
        code, out, _ = self.run_main(
            [SAMPLE_PATH, "--as-of", "2026-11-18", "--check"])
        self.assertEqual(code, 1)
        self.assertIn("findings: 34", out)

    def test_clean_check_exits_0(self):
        code, out, _ = self.run_main([CLEAN_PATH, "--check"])
        self.assertEqual(code, 0)
        self.assertIn("All plugins clean.", out)

    def test_warnings_only_check_exits_0(self):
        code, _, _ = self.run_main([WARNINGS_PATH, "--check"])
        self.assertEqual(code, 0)

    def test_warnings_only_strict_exits_1(self):
        code, _, _ = self.run_main(
            [WARNINGS_PATH, "--check", "--strict"])
        self.assertEqual(code, 1)

    def test_json_output_parses(self):
        code, out, _ = self.run_main(
            [SAMPLE_PATH, "--as-of", "2026-11-18", "--json"])
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["plugins"], 27)
        self.assertEqual(len(report["findings"]), 34)

    def test_out_writes_file(self):
        path = os.path.join(tempfile.gettempdir(),
                            "wp-plugin-audit-out.txt")
        try:
            code, out, _ = self.run_main(
                [CLEAN_PATH, "--check", "--out", path])
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            with open(path, encoding="utf-8") as handle:
                self.assertIn("All plugins clean.", handle.read())
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_invalid_as_of_exits_2(self):
        code, _, err = self.run_main(
            [SAMPLE_PATH, "--as-of", "not-a-date"])
        self.assertEqual(code, 2)
        self.assertIn("not a readable date", err)

    def test_missing_file_exits_2(self):
        code, _, err = self.run_main(["/nonexistent/plugins.csv"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_invalid_current_wp_exits_2(self):
        code, _, err = self.run_main(
            [SAMPLE_PATH, "--current-wp", "six"])
        self.assertEqual(code, 2)
        self.assertIn("not a readable version", err)

    def test_invalid_current_php_exits_2(self):
        code, _, err = self.run_main(
            [SAMPLE_PATH, "--current-php", "php-eight"])
        self.assertEqual(code, 2)
        self.assertIn("not a readable version", err)

    def test_negative_stale_days_rejected(self):
        with self.assertRaises(SystemExit) as caught:
            self.run_main([SAMPLE_PATH, "--stale-days", "-1"])
        self.assertEqual(caught.exception.code, 2)

    def test_stale_days_2000_drops_stale_and_abandoned(self):
        code, out, _ = self.run_main(
            [SAMPLE_PATH, "--as-of", "2026-11-18",
             "--stale-days", "2000", "--abandoned-days", "3000"])
        self.assertEqual(code, 0)
        self.assertIn("findings: 29, errors: 13, warnings: 16", out)
        self.assertIn("stale plugins: 0, abandoned plugins: 0", out)

    def test_min_installs_100_drops_low_installs(self):
        code, out, _ = self.run_main(
            [SAMPLE_PATH, "--as-of", "2026-11-18",
             "--min-installs", "100"])
        self.assertEqual(code, 0)
        self.assertIn("findings: 30, errors: 18, warnings: 12", out)

    def test_current_wp_65_changes_lag_findings(self):
        code, out, _ = self.run_main(
            [SAMPLE_PATH, "--as-of", "2026-11-18",
             "--current-wp", "6.5"])
        self.assertEqual(code, 0)
        self.assertIn("findings: 30, errors: 17, warnings: 13", out)


if __name__ == "__main__":
    unittest.main()

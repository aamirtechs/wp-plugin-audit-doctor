# wp-plugin-audit-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/wp-plugin-audit-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/wp-plugin-audit-doctor/issues)

A zero-dependency Python CLI that audits a WordPress plugin
inventory CSV export for the plugin rot that quietly puts a
site at risk: plugins not updated in a long time, plugins
with no release in two or more years, inactive plugins
still installed, plugins whose tested-up-to version lags
the current WordPress release, plugins that need a newer
PHP than the site runs, plugins with an update available,
plugins with very low install counts, duplicate plugin
slugs, and bad data such as malformed rows, invalid dates,
and invalid versions or install counts. It also prints a
risk-ranked plugin table, so a site owner can see which
plugin to replace or remove first.

Plugins are where WordPress sites get hurt. Patchstack
counted 11,334 new WordPress ecosystem vulnerabilities in
2025, up 42 percent on 2024, and 91 percent of new
vulnerabilities were in plugins. 46 percent had no fix at
disclosure, and 155 plugins with 10,000 or more installs
had no release in two or more years, covering more than
4,010,000 installs. Wordfence, Patchstack, and WPScan scan
live inside WordPress or paid dashboards, so this tool
audits the plugin inventory export offline, before a site
review, and ranks what to deal with first.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install wp-plugin-audit-doctor
```

Or run it straight from the source checkout:

```bash
python3 wp_plugin_audit_doctor.py examples/plugins.csv
```

## Input format

A CSV export with a header row, one row per plugin.
Columns used: `plugin_id` (or `plugin`, `id`), `name`,
`slug`, `version`, `latest_version`, `active`,
`last_updated`, `active_installs`, `tested_up_to`,
`requires_php`, and `author`. Extra columns are ignored,
so a full plugin inventory export works as-is. A UTF-8
BOM header is handled. Only `plugin_id` is required; the
other columns are optional, and the checks that need a
missing column are skipped.

`name` also accepts `plugin_name`; `slug` also accepts
`plugin_slug`; `latest_version` also accepts `latest` or
`newest_version`; `active` also accepts `active_flag` or
`is_active`; `last_updated` also accepts `updated`,
`last_update`, `last_updated_date`, or `update_date`;
`active_installs` also accepts `installs` or
`active_installations`; `tested_up_to` also accepts
`tested`, `tested_up_to_version`, or `tested_upto`;
`requires_php` also accepts `php`, `php_version`, or
`requires_php_version`.

`active` accepts yes/no flags (`yes`, `y`, `true`, `1`,
`on`, `active` for active; `no`, `n`, `false`, `0`, `off`,
`inactive` for inactive). An empty `active` value means
inactive. Any other value is warned about as an unknown
active flag and treated as active. Dates accept ISO 8601
with or without a timezone (`2026-11-18`,
`2026-11-18 08:00`, `2026-11-18T08:00:00Z`), plus
day/month/year and month/day/year forms. A date with no
timezone is read as UTC. Active installs accept whole
numbers, with optional thousands commas (`5,000,000`).
Versions accept dotted numbers (`6.0.9`, `6.9`, `8.2`),
plus a trailing pre-release or build suffix such as
`-beta`, which is ignored.

```csv
plugin_id,name,slug,version,latest_version,active,last_updated,active_installs,tested_up_to,requires_php,author
G-101,Contact Form 7,contact-form-7,6.0.9,6.0.9,yes,2026-11-05,5000000,6.9,7.4,Takayuki Miyoshi
G-103,Old Security Scanner,old-security-scanner,1.2.0,1.2.0,yes,2023-03-15,8000,6.1,7.0,Old Dev
G-104,SEO Booster Pro,seo-booster-pro,2.4.1,3.0.0,yes,2026-09-01,45000,6.8,7.4,SEO Team
G-106,Gallery Lightbox,gallery-lightbox,3.1.0,3.1.0,no,2025-06-01,3000,6.7,7.4,Gallery Dev
G-108,Backup Buddy Clone,backup-buddy-clone,1.0.0,1.0.0,yes,2026-11-10,950,6.9,8.3,Backup Dev
```

An empty `version` means no version was recorded, and the
update check is skipped for that plugin with a warning. An
empty `last_updated` means no update date was recorded,
and the stale and abandoned checks are skipped for that
plugin with a warning. An empty `active_installs` means no
install count was recorded, and the plugin is left out of
the installs total.

## What it checks

Errors, the ones that mean abandonment, duplication, or
badly recorded data:

* `abandoned-plugin`: a plugin whose last updated date is
  more than `--abandoned-days` (default 730) before the
  `--as-of` date. A plugin updated exactly 730 days ago is
  stale, not abandoned.
* `stale-plugin`: a plugin whose last updated date is more
  than `--stale-days` (default 365) and at most
  `--abandoned-days` before the `--as-of` date. A plugin
  updated exactly 365 days ago passes.
* `outdated-tested-up-to`: a plugin tested only up to a
  WordPress version more than `--max-wp-lag` (default 2)
  minor releases behind the current version
  (`--current-wp`, default 6.9). A smaller lag is a
  warning under the same rule.
* `php-version-mismatch`: a plugin that requires a PHP
  version newer than the one the site runs
  (`--current-php`, default 8.2), so the plugin will not
  run.
* `duplicate-slug`: the same slug, compared
  case-insensitively, on two plugins. Each duplicate is
  reported once, on the later row.
* `malformed-row`: a row with the wrong number of fields.
  The row is skipped and reported, never a crash.
* `invalid-date`: a last updated date that matches no
  known format. The row is still audited on the fields
  that did parse.
* `invalid-installs`: an active installs count that is not
  a valid non-negative whole number. It is left out of the
  installs total.
* `invalid-version`: a version or latest version that is
  not a readable dotted version. The update check is
  skipped for that plugin.
* `invalid-tested-up-to`: a tested up to version that is
  not a readable dotted version. The WordPress lag check
  is skipped for that plugin.
* `invalid-php-required`: a required PHP version that is
  not a readable dotted version. The PHP check is skipped
  for that plugin.
* `missing-name`: a plugin with no name, so it cannot be
  found by its name or checked by name.

Warnings, patterns worth investigating:

* `update-available`: a plugin whose latest version is
  newer than the installed version, so the plugin is
  behind on updates.
* `inactive-installed`: a plugin that is inactive but
  still installed, so it should be removed if it is no
  longer needed.
* `low-installs`: a plugin with fewer than
  `--min-installs` (default 1000) active installs, so very
  few sites use it and it is more likely to be abandoned.
  A plugin with exactly 1000 installs passes.
* `missing-slug`: a plugin with no slug, so it cannot be
  checked for duplicate slugs or matched to the plugin
  directory.
* `missing-version`: a plugin with no version recorded, so
  the update check was skipped for that plugin.
* `missing-last-updated`: a plugin with no last updated
  date recorded, so the stale and abandoned checks were
  skipped for that plugin. A plugin whose date is present
  but unreadable gets an `invalid-date` error instead, not
  this warning.
* `unknown-active-flag`: an active flag that is not a
  recognised yes or no value. The plugin is treated as
  active.

The summary reports the plugin, active, and inactive
counts, the counts of stale and abandoned plugins,
available updates, and duplicate slugs, and the total
active installs. The risk table lists the plugins that
have findings, ranked by risk score and then by active
installs, both highest first: the riskiest widely
installed plugin is the one to deal with first. The risk
score is 10 points per error plus 3 points per warning.
The risk level is HIGH at a score of 20 or more, MEDIUM
at 6 or more, and LOW below that. Plugins with no
parseable last updated date still appear in the table,
with a dash for the date.

## Usage

```bash
python3 wp_plugin_audit_doctor.py examples/plugins.csv --as-of 2026-11-18
```

The sample dates are pinned with `--as-of 2026-11-18`.
Captured output:

```
ERROR [invalid-date] G-109: last_updated 'not-a-date' is not a readable date
ERROR [invalid-installs] G-110: active_installs 'abc' is not a valid non-negative whole number, so it was left out of the installs total
ERROR [malformed-row] row 12: row has 4 fields but the header has 11, so the row was skipped
ERROR [invalid-version] G-115: version 'v2.x' is not a readable version, so the update check was skipped for this plugin
WARNING [unknown-active-flag] G-125: active flag 'maybe' is not a recognised yes or no value, so the plugin was treated as active
ERROR [invalid-tested-up-to] G-126: tested_up_to 'six-point-nine' is not a readable version, so the WordPress lag check was skipped for this plugin
ERROR [invalid-php-required] G-127: requires_php 'php-eight' is not a readable version, so the PHP check was skipped for this plugin
ERROR [abandoned-plugin] G-103: last updated 2023-03-15, 1344.0 days ago, more than the 730 day abandoned threshold, so the plugin has had no release in over two years
ERROR [outdated-tested-up-to] G-103: plugin is tested only up to WordPress 6.1, 8 minor releases behind the current version 6.9, more than the 2 release lag limit
WARNING [update-available] G-104: version 2.4.1 is installed but version 3.0.0 is available, so the plugin is behind on updates
WARNING [outdated-tested-up-to] G-104: plugin is tested only up to WordPress 6.8, 1 minor release behind the current version 6.9, within the 2 release lag limit
ERROR [stale-plugin] G-106: last updated 2025-06-01, 535.0 days ago, more than the 365 day stale threshold, so the plugin is due a review
WARNING [inactive-installed] G-106: plugin is inactive but still installed, so it should be removed if it is no longer needed
WARNING [outdated-tested-up-to] G-106: plugin is tested only up to WordPress 6.7, 2 minor releases behind the current version 6.9, within the 2 release lag limit
ERROR [abandoned-plugin] G-107: last updated 2024-06-01, 900.0 days ago, more than the 730 day abandoned threshold, so the plugin has had no release in over two years
WARNING [low-installs] G-107: plugin has only 120 active installs, below the minimum of 1,000, so very few sites use it and it is more likely to be abandoned
ERROR [outdated-tested-up-to] G-107: plugin is tested only up to WordPress 6.5, 4 minor releases behind the current version 6.9, more than the 2 release lag limit
WARNING [low-installs] G-108: plugin has only 950 active installs, below the minimum of 1,000, so very few sites use it and it is more likely to be abandoned
ERROR [php-version-mismatch] G-108: plugin requires PHP 8.3 but the site runs PHP 8.2, so the plugin will not run
WARNING [low-installs] G-112: plugin has only 500 active installs, below the minimum of 1,000, so very few sites use it and it is more likely to be abandoned
ERROR [missing-name] G-113: plugin has no name, so it cannot be found by its name or checked by name
WARNING [missing-slug] G-113: plugin has no slug, so it cannot be checked for duplicate slugs or matched to the plugin directory
WARNING [missing-version] G-114: plugin has no version recorded, so the update check was skipped for this plugin
ERROR [outdated-tested-up-to] G-116: plugin is tested only up to WordPress 6.2, 7 minor releases behind the current version 6.9, more than the 2 release lag limit
ERROR [abandoned-plugin] G-117: last updated 2024-01-10, 1043.0 days ago, more than the 730 day abandoned threshold, so the plugin has had no release in over two years
WARNING [inactive-installed] G-117: plugin is inactive but still installed, so it should be removed if it is no longer needed
WARNING [low-installs] G-117: plugin has only 800 active installs, below the minimum of 1,000, so very few sites use it and it is more likely to be abandoned
ERROR [outdated-tested-up-to] G-117: plugin is tested only up to WordPress 6.0, 9 minor releases behind the current version 6.9, more than the 2 release lag limit
WARNING [missing-last-updated] G-119: plugin has no last updated date recorded, so the stale and abandoned checks were skipped for this plugin
WARNING [update-available] G-120: version 1.0.0 is installed but version 1.2.0 is available, so the plugin is behind on updates
ERROR [stale-plugin] G-122: last updated 2024-11-18, 730.0 days ago, more than the 365 day stale threshold, so the plugin is due a review
WARNING [outdated-tested-up-to] G-124: plugin is tested only up to WordPress 6.7, 2 minor releases behind the current version 6.9, within the 2 release lag limit
WARNING [inactive-installed] G-128: plugin is inactive but still installed, so it should be removed if it is no longer needed
ERROR [duplicate-slug] G-112: slug 'duplicate-slug-plugin' is already used by plugin G-105, so the two rows describe the same plugin or one of them is a copy

Plugins: 27, findings: 34, errors: 18, warnings: 16
Active: 24, inactive: 3, stale plugins: 2, abandoned plugins: 3, updates available: 2, duplicate slugs: 1
Total active installs: 10,235,070

Risk table:
plugin   name                         risk   score findings     installs last updated
G-117    Inactive Old Plugin          HIGH      26        4          800   2024-01-10
G-107    Tiny Niche Widget            HIGH      23        3          120   2024-06-01
G-103    Old Security Scanner         HIGH      20        2        8,000   2023-03-15
G-106    Gallery Lightbox             MEDIUM    16        3        3,000   2025-06-01
G-113                                 MEDIUM    13        2        2,000   2026-11-15
G-108    Backup Buddy Clone           MEDIUM    13        2          950   2026-11-10
G-112    Duplicate Slug Plugin 2      MEDIUM    13        2          500   2026-11-03
G-116    Old Tested Plugin            MEDIUM    10        1       60,000   2026-10-01
G-109    Forms Plus                   MEDIUM    10        1       20,000            -
G-127    Bad PHP Version              MEDIUM    10        1        5,000   2026-11-11
G-126    Bad Tested Version           MEDIUM    10        1        5,000   2026-11-12
G-122    Boundary Abandoned           MEDIUM    10        1        5,000   2024-11-18
G-115    Weird Version                MEDIUM    10        1        4,000   2026-11-13
G-110    Cache Master                 MEDIUM    10        1            0   2026-11-12
G-104    SEO Booster Pro              MEDIUM     6        2       45,000   2026-09-01
G-120    Update Available Plus        LOW        3        1       25,000   2026-11-16
G-128    Inactive Clean               LOW        3        1       20,000   2026-11-17
G-119    Missing Update Date          LOW        3        1        9,000            -
G-124    Tested Boundary              LOW        3        1        5,000   2026-11-14
G-125    Unknown Active               LOW        3        1        5,000   2026-11-13
G-114    No Version Plugin            LOW        3        1        3,000   2026-11-14
```

The sample has 28 rows; the malformed row 12 is skipped, so
27 plugins are audited. The headline numbers are 34 findings,
18 errors, 16 warnings, and 10,235,070 total active installs.
G-117 is the riskiest plugin on the site: abandoned at 1043.0
days, inactive, only 800 installs, and tested only up to
WordPress 6.0, for a risk score of 26. G-107 is next at 23:
abandoned at 900.0 days, 120 installs, tested up to 6.5.
G-103 has had no release in 1344.0 days and is tested only up
to WordPress 6.1. G-108 requires PHP 8.3 while the site runs
PHP 8.2, so it will not run. G-112 duplicates the slug of
G-105, so the two rows describe the same plugin or one of
them is a copy. The boundary cases behave as documented:
G-121 was last updated exactly 365 days before the as-of
date and passes the stale check, G-122 was last updated
exactly 730 days before and is stale but not abandoned, and
G-123 has exactly 1000 installs and passes the low installs
check. G-124 is tested up to 6.7, exactly 2 releases behind,
so it is a warning, not an error.

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 wp_plugin_audit_doctor.py examples/plugins.csv --as-of 2026-11-18 --check
```

On `examples/clean.csv`, four clean plugins, it exits 0.
The clean file uses 2027 dates, so it passes at the default
"now" as well as at the pinned date:

```bash
python3 wp_plugin_audit_doctor.py examples/clean.csv --check
```

```

Plugins: 4, findings: 0, errors: 0, warnings: 0
Active: 4, inactive: 0, stale plugins: 0, abandoned plugins: 0, updates available: 0, duplicate slugs: 0
Total active installs: 10,003,500

Risk table:
plugin   name                         risk   score findings     installs last updated

All plugins clean.
```

The clean file tests a boundary: C-203 has exactly 1000
installs and passes the low installs check. The exact 365
day stale boundary and the exact 730 day abandoned boundary
are covered in the test suite, where a plugin updated
exactly 365 days before the as-of date passes, a plugin
updated exactly 730 days before is stale but not
abandoned, and a plugin updated 731 days before is
abandoned.

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one plugin with an update
available and a one release WordPress lag, and one inactive
plugin, so it passes `--check` (exit 0) and fails
`--check --strict` (exit 1). It also uses 2027 dates, so
it behaves the same at the default "now".

With a 2000 day stale threshold and a 3000 day abandoned
threshold the stale and abandoned plugins drop out of the
sample report:

```bash
python3 wp_plugin_audit_doctor.py examples/plugins.csv --as-of 2026-11-18 --stale-days 2000 --abandoned-days 3000 --check
```

That run leaves 29 findings, 13 errors, and 16 warnings,
with stale plugins at 0 and abandoned plugins at 0. With
a 100 install minimum the low install warnings drop out
instead:

```bash
python3 wp_plugin_audit_doctor.py examples/plugins.csv --as-of 2026-11-18 --min-installs 100 --check
```

That run leaves 30 findings, 18 errors, and 12 warnings.
Checking against WordPress 6.5 instead of 6.9 changes the
lag findings:

```bash
python3 wp_plugin_audit_doctor.py examples/plugins.csv --as-of 2026-11-18 --current-wp 6.5 --check
```

That run leaves 30 findings, 17 errors, and 13 warnings,
since G-104, G-106, G-124, and G-107 are no longer behind
the current version.

`--json` emits the summary, the risk table, and the
findings as JSON, and `--out` writes the report to a file.

## Options

| Flag | Meaning |
| --- | --- |
| `--stale-days` | A plugin not updated in more than this many days is flagged as stale (default: 365) |
| `--abandoned-days` | A plugin not updated in more than this many days is flagged as abandoned (default: 730) |
| `--min-installs` | A plugin with fewer active installs than this is flagged as low installs (default: 1000) |
| `--current-wp` | Current WordPress version, for the tested-up-to lag check (default: 6.9) |
| `--max-wp-lag` | A plugin tested up to more than this many minor WordPress releases behind the current version is an error instead of a warning (default: 2) |
| `--current-php` | PHP version the site runs, for the required PHP check (default: 8.2) |
| `--as-of` | Date to compare last updated dates against, for example 2026-11-18 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A bad date is an invalid-date error, and the row is still
  audited on the fields that did parse, so one bad date
  never hides the other problems on the plugin. A plugin
  with an unreadable date does not also get a
  missing-last-updated warning.
* A plugin updated exactly `--stale-days` ago passes the
  stale check, a plugin updated exactly `--abandoned-days`
  ago is stale but not abandoned, and a plugin with
  exactly `--min-installs` installs passes the low
  installs check. All thresholds are strict.
* Stale and abandoned are one rule each: a plugin older
  than the abandoned threshold gets only the abandoned
  finding, not a stale one as well.
* The WordPress lag counts minor releases: tested up to
  6.8 against current 6.9 is a lag of 1, tested up to 6.1
  is a lag of 8. A plugin tested up to a newer WordPress
  than the current one has no lag finding.
* Version comparison is numeric per dotted part, so 1.10
  is newer than 1.9, and 6.9 and 6.9.0 compare equal. A
  trailing pre-release suffix such as `-beta` is ignored.
* Duplicate slugs compare case-insensitively. Each
  duplicate is reported once, on the later row. A plugin
  with no slug is not counted as a duplicate of another
  plugin with no slug.
* An empty `active` value means inactive. An unrecognised
  active value is warned about and treated as active.
* A blank line in the file is skipped silently. A plugin
  whose version is present but invalid is an
  `invalid-version` error and does not also get a
  `missing-version` warning.
* `--as-of` makes runs reproducible: without it, the stale
  and abandoned checks compare against the current time.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

116 tests, all passing: date, integer, version, and flag
parsing, version comparison and WordPress lag math, header
aliases and BOM handling, malformed rows, invalid dates,
install counts, versions, tested-up-to versions, and PHP
versions, unknown active flags, stale and abandoned plugins
at and around both thresholds, available updates, inactive
plugins, low installs at and around the threshold, tested-up-to
lag at and around the error limit, PHP version mismatches,
duplicate slugs, missing names, slugs, versions, and update
dates, risk score and level thresholds, risk table ranking
and tie-breaking, summary counts and totals, text and JSON
output, and `--check` and `--strict` exit codes. The same
116 tests pass under pytest.

## License

MIT. See [LICENSE](LICENSE).

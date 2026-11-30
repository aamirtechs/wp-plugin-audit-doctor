# Changelog

## 1.0.0 - 2026-11-30

Initial release.

* WordPress plugin inventory audit over a plugin CSV
  export: plugins not updated in more than --stale-days
  (default 365), plugins with no release in more than
  --abandoned-days (default 730), inactive plugins still
  installed, plugins tested only up to an old WordPress
  version, plugins that need a newer PHP than the site
  runs, plugins with an update available, plugins with
  very low install counts, duplicate plugin slugs, and
  bad data.
* A risk-ranked plugin table with the plugins that have
  findings, ranked by risk score (10 points per error, 3
  per warning) and then by active installs, both highest
  first, so the riskiest widely installed plugin is the
  one to deal with first, plus summary counts for active
  and inactive plugins, stale and abandoned plugins,
  available updates, duplicate slugs, and total active
  installs.
* Stale, abandoned, and low install rules use strict
  thresholds: a plugin updated exactly --stale-days ago
  passes, a plugin updated exactly --abandoned-days ago
  is stale but not abandoned, and a plugin with exactly
  --min-installs installs passes.
* WordPress lag counts minor releases against
  --current-wp (default 6.9): a lag up to --max-wp-lag
  (default 2) is a warning, a larger lag is an error.
  PHP is checked against --current-php (default 8.2).
* Data quality checks: duplicate slugs compared
  case-insensitively, malformed rows, invalid or missing
  dates, invalid install counts, versions, tested-up-to
  versions, and required PHP versions, missing names,
  slugs, versions, and update dates, and unknown active
  flags.
* Defensive date parsing (ISO 8601 with or without a
  timezone, plus common day/month/year forms) and
  defensive version parsing (dotted numbers, with a
  trailing pre-release suffix ignored); a bad row is
  reported as a finding and never crashes the run.
  UTF-8 BOM headers and extra columns handled.
* Findings carry a plugin id, a rule name, a severity
  (error or warning), and a message; errors and warnings
  are counted in the summary.
* Text and --json output, --out file output, --stale-days,
  --abandoned-days, --min-installs, --current-wp,
  --max-wp-lag, --current-php, and --as-of thresholds, and
  a --check CI gate that exits 1 on errors (and on
  warnings with --strict).
* Zero dependencies, Python 3.9 or newer.

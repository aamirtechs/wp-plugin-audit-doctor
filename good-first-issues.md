# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a worst-offenders table

Title: Show the plugins with the most findings

Description: After the risk table, print a short table of the
five plugins with the most findings (plugin id, name, finding
count, worst rule), so a site owner can see at a glance which
plugins to fix first. Plugins with no findings are excluded.
Ties should break by plugin id.

Difficulty: Easy

Acceptance criteria: the table appears in text output with the
correct top five for the sample file (G-117 first with 4
findings, then G-106 and G-107 with 3 each, then G-103 and
G-104 with 2 each, in plugin id order); JSON output is
unchanged; a test checks the table rows.

## 2. Print a per-risk-level summary line

Title: Show how many plugins are HIGH, MEDIUM, and LOW risk

Description: Add one line to the text summary after the
totals, counting the plugins in the risk table by risk level
(HIGH, MEDIUM, LOW), so a site owner can see the shape of
the risk at a glance without counting table rows. The counts
come from the same risk levels the table already prints.

Difficulty: Easy

Acceptance criteria: the line appears for the sample file
reading "Risk levels: HIGH 3, MEDIUM 12, LOW 6", and for the
clean file reading "Risk levels: HIGH 0, MEDIUM 0, LOW 0";
JSON output is unchanged; a test checks both cases.

## 3. Flag inactive plugins that have gone stale

Title: Let teams flag long-inactive plugins as errors

Description: An inactive plugin is only a warning today, but
an inactive plugin that has also gone un-updated for a long
time is dead weight with a known risk: it should be removed,
not left installed. Add a --inactive-days flag that reports
an `inactive-stale` error for a plugin that is inactive and
whose last updated date is more than that many days before
the as-of date. When the flag is absent, behavior is
unchanged.

Difficulty: Easy

Acceptance criteria: with --inactive-days 365 the sample file
reports 2 inactive-stale errors (G-106 at 535.0 days and
G-117 at 1043.0 days) while G-128, inactive but updated 1.0
day ago, is not flagged; with --inactive-days absent the
sample file still reports 34 findings with no inactive-stale
rule; a test covers both cases; README documents the flag.

## 4. Report the highest-risk plugin in the summary

Title: Print the highest-risk plugin

Description: Add one line to the text summary naming the
plugin with the highest risk score (plugin id, name, risk
score), so a site owner can act on the worst case without
reading the whole risk table. When no plugin has any
findings, the line is omitted.

Difficulty: Easy

Acceptance criteria: the line appears for the sample file
naming G-117, Inactive Old Plugin, at a risk score of 26,
and it is omitted for the clean file; JSON output is
unchanged; a test checks both cases.

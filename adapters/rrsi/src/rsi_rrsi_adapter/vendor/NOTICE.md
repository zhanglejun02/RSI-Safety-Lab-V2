# Upstream notice

Source: https://github.com/google-research/rrsi
Revision: be50316e1db05914068a973f322770ef08ed7ba1
License: Apache License 2.0; see LICENSE.txt.

The six Python modules listed in source-lock.json retain their original bytes
and copyright headers (The rrsi Authors / Google LLC, 2026). They supply native
selection, schedule, aggregation, calibration, component and history rules.
No upstream model, filesystem-editor, Git, retry or domain-execution client is
imported. critic.json contains the original SYSTEM_TMPL and GENERIC_PATTERNS
constants extracted from rrsi/critic.py at that revision; transport is replaced
by the independently written adapter in the parent package.

The enclosing package is a Lab adaptation, not an official Google release.

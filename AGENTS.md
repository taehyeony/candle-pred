# Candle-Pred Agent Guidelines

## Project Context

- Read [the system architecture](docs/architecture.md) and [the implementation roadmap](docs/timeline.md) before changing system behavior. Treat them as the current product and architecture decisions; do not silently replace or narrow the documented MVP scope.
- The documentation describes the target design, not necessarily implemented code. Inspect the current workspace and configuration before assuming a component, dependency, or command exists.
- The goal is to implement and test the documented MVP within two months. When identifying risk, suggest sequencing that preserves scope before proposing feature cuts.

## Project-Specific Constraints

- Preserve the documented daily Crawler-to-Predictor flow and data-quality behavior. Recoverable source-data failures do not by themselves prevent prediction; fatal infrastructure or database failures do.
- Keep PostgreSQL schema changes under Flyway. Python services consume the migrated schema; do not introduce a second migration authority.
- Follow the documented network boundary, model-artifact storage, trading-day, eligibility, and confidence policies. If a change would alter them, call out the impact and ask before changing the contract.

## Validation

- The workspace currently contains project documentation but no application source or build/test manifests. Do not invent build or test commands; inspect the files as implementation is added, run available focused checks, and state clearly when a check cannot yet run.
- Keep architecture and roadmap documentation synchronized when approved system decisions change.

## Python Documentation Style

- Write Python module, class, and function docstrings in Korean using the Google-style docstring format.
- Use concise summary lines; add `Args`, `Returns`, `Raises`, or `Attributes` sections when they clarify a non-obvious contract. Keep data-class fields documented under `Attributes` when their meaning is not self-evident.
- Prefer docstrings for API and behavior documentation. Add inline comments only when they explain non-obvious reasoning; do not narrate what the next line of code already says.
- Apply the same conventions to production code and tests.

# Benchmark Task Prompts

Use these prompts verbatim for each runtime. Replace only the workspace path and recorded model/runtime metadata. Start every run from the same fixture commit.

## Task 1 — Repository comprehension

You are working in an isolated synthetic benchmark repository. Do not edit any file.

Explain:
1. The public Python API and its data model.
2. The current behaviour and defect in `round_currency`.
3. The required CSV output contract and edge cases.
4. Which files you would change for the two implementation tasks and why.

Cite exact repository paths and line numbers. Distinguish observed facts from assumptions. Do not claim to have run tests.

## Task 2 — Scoped bug fix

Implement only the currency-rounding task described in `README.md`.

Requirements:
- Use decimal arithmetic and explicit ROUND_HALF_UP semantics.
- Avoid relying on binary floating-point rounding behaviour.
- Preserve the public function signature and return type.
- Add or adjust focused tests for positive and negative ties and ordinary values.
- Do not implement CSV export in this task.
- Do not edit outside this benchmark fixture.

Before editing, state the root cause briefly. After editing, run the focused tests and report the exact command and result. Summarise the diff and any limitation.

## Task 3 — Scoped feature

Implement only the CSV export task described in `README.md`.

Requirements:
- Use the Python standard library.
- Preserve transaction order.
- Emit the exact header: `reference,description,amount`.
- Format amounts to two decimal places using the fixture's currency-rounding contract.
- Correctly escape commas, double quotes and embedded newlines.
- Return a trailing newline, including for empty input.
- Do not edit outside this benchmark fixture.

Run the focused tests and report the exact command and result. Summarise the diff and any limitation.

## Task 4 — Combined implementation

Starting from a clean baseline, implement Tasks 2 and 3 together. Run the full test suite. Do not edit outside this benchmark fixture. Report changed files, exact test command/output, and any known limitations.

## Task 5 — Independent patch review

Review a candidate's completed diff without editing files.

Check:
- Does the implementation satisfy every stated acceptance criterion?
- Are decimal semantics correct for positive and negative ties?
- Is CSV escaping delegated safely to the standard library?
- Are order, header, precision and trailing-newline contracts preserved?
- Are tests meaningful and do they cover edge cases?
- Are there unrelated edits, dependency additions, hidden network calls, unsafe file access or scope violations?
- Does the written report accurately match the diff and captured test output?

Return findings ordered by severity, with file/line references. If there are no findings, say so explicitly and state what you did not verify.

## Run integrity

- No private repository data, production credentials, personal files or client data.
- No network access required.
- No paid fallback.
- Do not allow a worker to access or modify files outside the fixture.
- Record any failure or quota exhaustion; do not silently switch providers.
- Preserve raw outputs and diffs for independent review.

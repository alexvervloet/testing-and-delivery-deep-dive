# Lessons learned

## Preserve patch text literally in orchestration scripts

- **Expected:** a single orchestration call would apply and commit four independent
  Python files in sequence.
- **Actual:** Python docstrings containing Markdown backticks terminated the
  JavaScript template literal that held each patch, so evaluation failed before
  any file was created.
- **Next time:** send patches containing arbitrary prose directly to `apply_patch`,
  or escape template delimiters before embedding them in an orchestration script.
  Confirm repository status after any orchestration failure before retrying.

## Do not assume the local interpreter alias

- **Expected:** the sibling repositories' documented `python` command would run
  the first local test checkpoint.
- **Actual:** this shell exposes `python3` but no `python` alias, so the verification
  command failed before test discovery.
- **Next time:** use `python3` before the course virtual environment exists, then
  use `.venv/bin/python` after setup. Keep learner-facing commands as `python`
  because activating the documented virtual environment provides that alias.

## Assert that test discovery is nonempty from the first checkpoint

- **Expected:** `python3 -m unittest discover -v` would recurse into the newly
  created test directory.
- **Actual:** discovery reported zero tests because `tests/` was not importable;
  a zero-test command still exited successfully.
- **Next time:** create `tests/__init__.py` before the first test file and always
  wrap discovery with an explicit `countTestCases() > 0` assertion in CI.

## Translate one-based percentile ranks before indexing

- **Expected:** nearest-rank p95 over values 0 through 19 would select 19.
- **Actual:** `ceil(0.95 * 20)` is one-based rank 19, which is zero-based index 18;
  the implementation was correct and the hand-written test expectation was not.
- **Next time:** write out `n`, the one-based rank, the zero-based index, and the
  selected value when reviewing percentile examples. Include non-one-origin data
  so rank and value cannot be conflated.

## Check standards before turning a simplification into a rejection

- **Expected:** duplicate normalized package names in `pylock.toml` would always
  be ambiguous and should fail the teaching audit.
- **Actual:** the PyPA specification permits multiple entries for one package
  when their markers or sources narrow to one installable entry.
- **Next time:** distinguish a format's legal representational variants from
  exact duplicate records. State what the teaching implementation does not
  resolve, but do not reject valid standard behavior merely to simplify it.

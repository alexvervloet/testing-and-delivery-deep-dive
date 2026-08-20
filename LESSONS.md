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

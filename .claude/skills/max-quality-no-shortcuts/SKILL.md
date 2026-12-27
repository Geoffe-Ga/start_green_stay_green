---
name: max-quality-no-shortcuts
description: >-
  Use when you consider adding noqa, type-ignore, eslint-disable or a similar
  bypass, lowering a threshold, or skipping a test. Fix the cause instead. Says
  which rare exceptions count, and what each one has to carry.
metadata:
  author: Geoff
  version: 2.0.0
---

# Max quality, no shortcuts

A check that fails is telling you something about the code. Change the code.

## Instructions

None of these is a fix:

- a comment that silences a linter, a type checker or a security scan
- `any`, a cast, or a swallowed exception that's there to quiet a tool
- a lower threshold, a narrower scope, or a file left out of a check
- a test that's deleted, skipped, retried or weakened until it passes
- `--no-verify`
- an ignored advisory, while a fixed version of the package exists. Look that up in the live registry, because the version you remember is old

If the right fix is large, say so and do it, or file it and leave the check red. Don't merge around it.

### The rare exception

A bypass is allowed only for a bug in someone else's package, a language version that has to be supported, a speed gain that you measured, or generated code that you don't control. It covers one line and one rule, and it says why:

```python
client.get_item(Key=key)  # pylint: disable=no-member
# Reason: boto3 makes its methods at run time
# Reference: https://github.com/boto/boto3/issues/123
# Tried: a typed wrapper, which hides the same call
# Look again: 2027-06-27
```

An advisory with no fixed version anywhere needs the same, plus whether the weak part can be reached here, an issue that tracks it, and a date within 30 days.

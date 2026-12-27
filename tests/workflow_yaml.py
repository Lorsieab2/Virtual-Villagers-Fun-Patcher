"""PyYAML for the tests that parse the workflows and the issue form.

On a developer's machine without PyYAML those tests skip (their text checks still run).  In CI (the CI environment
variable, which GitHub Actions sets) and in a release run (VVFP_RELEASE=1) a skip would hide that the parsed checks
never ran, so there a missing PyYAML FAILS the test instead.  requirements-dev.txt installs it.
"""
from __future__ import annotations

import os
import unittest


def required() -> bool:
    """True in CI and in a release run, where the parsed checks must run."""
    ci = os.environ.get("CI", "").strip().lower()
    return os.environ.get("VVFP_RELEASE") == "1" or ci not in ("", "0", "false", "no")


def need_yaml():
    """The yaml module; without it, unittest.SkipTest (pytest skips it too), or AssertionError when required()."""
    try:
        import yaml  # noqa: PLC0415
    except ImportError:
        why = "PyYAML is not installed (pip install -r requirements-dev.txt)"
        if required():
            raise AssertionError(why + "; CI and release runs must parse the workflows, not skip") from None
        raise unittest.SkipTest(why) from None
    return yaml

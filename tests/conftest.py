"""Tests never touch the shop of a server that is running, and never send their made-up calls to Future AGI."""
import os

os.environ["SABOOT_TEST"] = "1"

from saboot.agent import trace  # noqa: E402

trace.secret = lambda name: ""

# agents/__init__.py
# Makes `agents` a Python package.
# The three agent modules expose a single build_*_prompt() function each.
from agents.writer import build_writer_prompt
from agents.reviewer import build_reviewer_prompt
from agents.tester import build_tester_prompt

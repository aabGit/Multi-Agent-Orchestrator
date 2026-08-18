"""Multi-agent orchestrator: a supervisor-led rank strategy.

This project uses the multi-agent rank pattern, where one orchestrator
(supervisor) decides which specialist worker should act next. The researcher,
writer, coder, and reviewer all return to the supervisor instead of calling
one another directly. This keeps the workflow readable, debuggable, and easy
to trace in LangSmith.

Run locally:
    python -m orchestrator.cli "Brief me on LangGraph supervisor vs swarm patterns"
"""

__version__ = "0.1.0"

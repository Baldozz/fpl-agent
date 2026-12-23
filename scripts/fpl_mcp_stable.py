#!/usr/bin/env python3
"""Entry point for fpl_mcp with the stable credential key — see
fpl_agent/fpl_mcp_stable.py. Runnable from any working directory."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fpl_agent.fpl_mcp_stable import main  # noqa: E402

main()

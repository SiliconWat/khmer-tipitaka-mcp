#!/usr/bin/env python3
"""Run the server from a checkout: `python3 server.py` (the installed command is `khmer-tipitaka-mcp`)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from khmer_tipitaka_mcp.server import main

main()

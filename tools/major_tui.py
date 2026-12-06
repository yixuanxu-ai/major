#!/usr/bin/env python3
"""Compatibility wrapper: the terminal chat now lives in the major_chat package (full-screen, sign-in, themes). Run `major-chat`."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from major_chat.cli import main
main()

"""Decides whether the scanner may contact an address. Everything that sends a request asks here first."""

from .decision import Decision, check

__all__ = ['Decision', 'check']

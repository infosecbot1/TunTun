"""Closed, default-deny authorization policy for typed actions."""

from .action_registry import ActionRegistry, ActionRule
from .engine import PolicyEngine

__all__ = ["ActionRegistry", "ActionRule", "PolicyEngine"]

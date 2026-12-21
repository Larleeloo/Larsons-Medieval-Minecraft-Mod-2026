"""Landmark families outside the market towns."""
from . import fortifications, wilds


def register(reg):
    fortifications.register(reg)
    wilds.register(reg)

"""Shared scene data structures for diagram builders and renderers."""
from __future__ import annotations
from dataclasses import dataclass, field

@dataclass
class Node:
    id: str
    label: str
    kind: str
    x: float
    y: float
    w: float = 220
    h: float = 100
    details: list[str] = field(default_factory=list)

@dataclass
class Edge:
    source: str
    target: str
    label: str = ""
    kind: str = "association"

@dataclass
class Scene:
    title: str
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)

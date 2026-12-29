"""Depth as a tree of categories: each layer splits the one above.

Layer 1 is the main categories of the topic. Layer 2 is the
subcategories of each of those, and so on. Ten unrelated topics are ten
layer-1 categories, however they are numbered.

A layer is reached when every category in it has its own executed search
and its own opened page, and every category above it was split further,
marked saturated (nothing left to split), or put out of scope by name.
A category covered in another round or by another category's page is
in scope but not searched here, so it is named and still owed.
The agent types the parent names, so this proves the tree is complete
and searched, not that a subcategory truly belongs to its parent.

Standard library only. Pure functions over normalized log events.
"""

from __future__ import annotations

from dataclasses import dataclass

TREE_SINCE = (2, 5, 0)
EARNED_FIRST_LAYER_SINCE = (2, 5, 2)
CLOSING_KINDS = ("saturation", "out_of_scope", "covered_elsewhere")


@dataclass
class Node:
    """One category in the tree."""

    name: str
    parent: str
    layer: int
    searched: bool = False
    opened: bool = False
    saturated: bool = False
    out_of_scope: bool = False
    covered_elsewhere: bool = False

    @property
    def evidenced(self) -> bool:
        return self.searched and self.opened

    @property
    def status(self) -> str:
        if self.out_of_scope:
            return "out_of_scope"
        if not self.evidenced and self.covered_elsewhere:
            return "covered_elsewhere"
        if not self.evidenced:
            return "not_searched" if not self.searched else "no_page_opened"
        return "saturated" if self.saturated else "searched"


def key(value: object) -> str:
    """Category names compare without case or extra spaces."""
    return " ".join(str(value or "").split()).casefold()


def _name(event: dict[str, object]) -> str:
    return str(event.get("category") or event.get("message") or "").strip()


def declare(nodes: dict[str, Node], event: dict[str, object]) -> str:
    """Add one category event to the tree; return a problem or ""."""
    name, parent = _name(event), key(event.get("parent"))
    known = nodes.get(key(name))
    if known:
        if parent and parent != known.parent:
            return (f"category {name!r} already sits under "
                    f"{known.parent or 'the main topic'!r}; use a distinct name")
        return ""
    if parent:
        if parent not in nodes:
            nodes[key(name)] = Node(name, "", 1)
            return f"category {name!r} names unknown parent {event.get('parent')!r}"
        nodes[key(name)] = Node(name, parent, nodes[parent].layer + 1)
        return ""
    nodes[key(name)] = Node(name, "", 1)
    label = event.get("depth", 1)
    if isinstance(label, int) and label > 1:
        return (f"category {name!r} is labelled layer {label} but names no "
                "parent, so it is a main category")
    return ""


def build(events: list[dict[str, object]], executed: list[dict[str, object]],
          opened: list[dict[str, object]]) -> tuple[dict[str, Node], list[str]]:
    """The tree with its evidence, and what is wrong with it."""
    nodes: dict[str, Node] = {}
    problems = [declare(nodes, e) for e in events
                if e.get("kind") == "category" and _name(e)]
    problems += [declare(nodes, {"category": q["category"], "depth": q.get("depth", 1)})
                 for q in executed if key(q.get("category"))]
    for query in executed:
        if key(query.get("category")):
            nodes[key(query["category"])].searched = True
    used: set[str] = set()  # one page is evidence for one category
    for page in opened:
        node, url = nodes.get(key(page.get("category"))), str(page.get("url"))
        if node and url not in used:
            used.add(url)
            node.opened = True
    for event in events:
        if event.get("kind") not in CLOSING_KINDS or not event.get("category"):
            continue
        node = nodes.get(key(event["category"]))
        if node is None:
            problems.append(f"{event['kind']} names unknown category {event['category']!r}")
        elif event["kind"] == "saturation":
            node.saturated = True
        elif event["kind"] == "covered_elsewhere":
            node.covered_elsewhere = True
        else:
            node.out_of_scope = True
    return nodes, [p for p in problems if p]


def branch_only(nodes: dict[str, Node], own: set[str]) -> dict[str, Node]:
    """A branch log answers for its own categories and their ancestors."""
    keep: set[str] = set()
    for name in own:
        while name and name in nodes and name not in keep:
            keep.add(name)
            name = nodes[name].parent
    return {name: node for name, node in nodes.items() if name in keep}


def open_branches(nodes: dict[str, Node], goal: int) -> list[str]:
    """Categories still owed work before the goal layer, shallowest first."""
    parents = {node.parent for node in nodes.values()}
    owed = []
    for name, node in sorted(nodes.items(), key=lambda item: item[1].layer):
        if node.out_of_scope or node.layer > goal:
            continue
        if not node.evidenced:
            owed.append(f"{node.name}: {node.status.replace('_', ' ')}")
        elif node.layer < goal and not node.saturated and name not in parents:
            owed.append(f"{node.name}: not split into subcategories")
    return owed


def reached_depth(nodes: dict[str, Node]) -> int:
    """Deepest layer with evidence and nothing owed at or above it."""
    depth = 0
    while (any(n.layer == depth + 1 and n.evidenced and not n.out_of_scope
               for n in nodes.values())
           and not open_branches(nodes, depth + 1)):
        depth += 1
    return depth


def deepest_chain(nodes: dict[str, Node]) -> int:
    """Longest single branch searched all the way down."""
    best = 0
    for node in nodes.values():
        step: Node | None = node
        while step and step.evidenced:
            step = nodes.get(step.parent)
        if step is None:
            best = max(best, node.layer)
    return best


def depth_result(reached: int, target: int, owed: list[str]) -> str:
    """How the round ended against its declared depth."""
    if not target:
        return "no target depth declared"
    if reached >= target:
        return "reached"
    return "incomplete" if owed else "stopped early: nothing left to split"

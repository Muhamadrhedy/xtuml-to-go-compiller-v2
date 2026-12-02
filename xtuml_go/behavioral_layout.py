"""Behavioral diagram composition and action-group layout."""
from __future__ import annotations
from .scene import Node, Edge, Scene

def layout_behavioral_scene(model, state_scene, action_scene, positions=None):
    """Build a compact, grouped state/action view with predictable geometry.

    Each action is laid out as its own vertical flow. Action groups are placed
    in a two-column grid instead of inheriting the old single, very tall stack.
    Invocation cards sit in a dedicated gutter between the state and action
    areas so that the relationship remains visible without covering either.
    """
    positions = positions or {}
    scene = Scene("BEHAVIORAL DIAGRAM — STATE MACHINE + ACTION FLOW")

    state_x, state_y = 70, 125
    state_width = 690
    call_x, call_width = 820, 220
    action_xs = (1080, 1660)
    action_top = 125
    group_gap_x = 580
    group_row_y = []

    scene.nodes.extend([
        Node("lane:state", "STATE MACHINE", "lane", state_x, 35, state_width, 48),
        Node("lane:action", "ACTION FLOWS", "lane", call_x, 35, 1280, 48),
    ])

    # Place state nodes in a compact grid while preserving the semantic IDs.
    state_id_map = {}
    state_nodes = [n for n in state_scene.nodes if n.kind != "initial"]
    initial_nodes = [n for n in state_scene.nodes if n.kind == "initial"]
    state_cols = 2
    state_row_heights = []
    for row in range((len(state_nodes) + state_cols - 1) // state_cols):
        row_nodes = state_nodes[row * state_cols:(row + 1) * state_cols]
        state_row_heights.append(max((min(n.h, 100) for n in row_nodes), default=100))
    row_y = []
    y = state_y
    for h in state_row_heights:
        row_y.append(y)
        y += h + 90
    for i, node in enumerate(state_nodes):
        col, row = i % state_cols, i // state_cols
        old_id = node.id
        node.x = state_x + col * 355
        node.y = row_y[row]
        node.w = min(max(node.w * 0.78, 210), 285)
        node.h = min(max(node.h * 0.82, 82), 105)
        state_id_map[old_id] = old_id
        scene.nodes.append(node)
    for i, node in enumerate(initial_nodes):
        # Initial markers are placed just above the first state in their machine.
        target = next((n for n in state_nodes if n.id.endswith("." + node.id.split(":")[-1])), None)
        node.x = state_x + 120
        node.y = max(95, state_y - 45 + i * 24)
        state_id_map[node.id] = node.id
        scene.nodes.append(node)
    for edge in state_scene.edges:
        scene.edges.append(Edge(state_id_map.get(edge.source, edge.source),
                                state_id_map.get(edge.target, edge.target),
                                edge.label, edge.kind))

    # Group action nodes by ActionBlock. The parser's IDs use
    # action:<Owner>.<ActionName>:<local-node-id>.
    action_groups = {}
    for node in action_scene.nodes:
        parts = node.id.split(":", 2)
        if len(parts) < 3:
            continue
        action_key = parts[1]
        action_groups.setdefault(action_key, []).append(node)
    action_keys = list(action_groups)
    action_start = {}
    group_geometry = {}
    # Calculate each action's true rendered dimensions first. Rows are then
    # packed using the tallest group in that row instead of a magic 760px step.
    prepared = []
    scale = 0.72
    for key in action_keys:
        group = action_groups[key]
        min_x = min(n.x for n in group)
        min_y = min(n.y for n in group)
        max_x = max(n.x + n.w for n in group)
        max_y = max(n.y + n.h for n in group)
        prepared.append((key, group, min_x, min_y, (max_x-min_x)*scale,
                         (max_y-min_y)*scale))
    row_heights = []
    for row in range((len(prepared)+1)//2):
        row_heights.append(max((prepared[i][5] for i in range(row*2, min(row*2+2, len(prepared)))), default=0))
    row_offsets = []
    running_y = action_top
    for height in row_heights:
        row_offsets.append(running_y)
        running_y += height + 95
    for index, (key, group, min_x, min_y, group_width, group_height) in enumerate(prepared):
        col, row = index % 2, index // 2
        base_x = action_xs[col]
        base_y = row_offsets[row]
        for node in group:
            node.x = base_x + (node.x - min_x) * scale
            node.y = base_y + (node.y - min_y) * scale
            node.w = min(node.w * scale, 225)
            node.h = min(node.h * scale, 68)
            scene.nodes.append(node)
            if node.kind == "start":
                action_start[key] = node.id
        group_geometry[key] = (base_x, base_y, group_height)

    # Preserve every control-flow edge from the original action graph.
    # Node IDs are stable across the scaled/translated layout, so semantic
    # endpoints remain exact and only the router changes their geometry.
    action_node_ids = {node.id for node in scene.nodes}
    for edge in action_scene.edges:
        if edge.source in action_node_ids and edge.target in action_node_ids:
            scene.edges.append(Edge(edge.source, edge.target, edge.label, edge.kind))

    # The lane header spans the complete action area; invocation cards are
    # positioned in the gutter immediately before their matching action group.
    invocation_sources = {}
    for cls in model.classes:
        sm = cls.state_machine
        if not sm:
            continue
        for tr in sm.transitions:
            if tr.action:
                key = f"{cls.name}.{tr.action}"
                target_id = f"state:{cls.name}.{sm.name}.{tr.target}"
                if any(n.id == target_id for n in state_nodes):
                    invocation_sources.setdefault(key, []).append(
                        (target_id, f"{tr.event} → {tr.target}"))
        for state in sm.states:
            state_id = f"state:{cls.name}.{sm.name}.{state.name}"
            if not any(n.id == state_id for n in state_nodes):
                continue
            for role, action_name in (("entry", state.entry_action), ("exit", state.exit_action)):
                if action_name:
                    invocation_sources.setdefault(f"{cls.name}.{action_name}", []).append(
                        (state_id, f"{role} / {state.name}"))

    action_node_map = {n.id: n for n in scene.nodes if n.kind == "start"}
    for key, sources in invocation_sources.items():
        start_id = action_start.get(key)
        start_node = action_node_map.get(start_id)
        if not start_node:
            continue
        call_id = f"invoke:{key}"
        call_y = start_node.y + (start_node.h - 42) / 2
        labels = [label for _sid, label in sources]
        detail = ", ".join(labels[:2]) + (f" +{len(labels)-2} more" if len(labels) > 2 else "")
        card_x = max(call_x, start_node.x - call_width - 35)
        scene.nodes.append(Node(call_id, f"CALL {key.split('.', 1)[1]}", "invoke",
                               card_x, call_y, call_width, 52, [detail]))
        for source_id, label in sources:
            scene.edges.append(Edge(source_id, call_id, label, "invocation"))
        scene.edges.append(Edge(call_id, start_id, "", "invocation"))

    # Preserve only explicit user positions; auto layout is always deterministic.
    for node in scene.nodes:
        saved = positions.get(node.id)
        if isinstance(saved, (list, tuple)) and len(saved) == 2:
            try:
                node.x, node.y = float(saved[0]), float(saved[1])
            except (TypeError, ValueError):
                pass
    return scene

class BehavioralLayoutEngine:
    """Compose state-machine and action-flow scenes without changing semantics."""
    def layout(self, model, state_scene: Scene, action_scene: Scene, positions=None) -> Scene:
        return layout_behavioral_scene(model, state_scene, action_scene, positions)

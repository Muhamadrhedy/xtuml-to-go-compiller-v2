"""Class diagram component layout, independent from scene construction."""
from __future__ import annotations
from .scene import Node, Edge, Scene

def _layout_class_components(scene, gap_x=72, gap_y=82, margin_x=70, margin_y=105):
    """Lay out connected class components compactly, then pack components in rows.

    Each component uses a small layered layout around its highest-degree class.
    Independent components are packed left-to-right, wrapping only when the
    available layout width is reached. Explicit saved positions are applied later.
    """
    nodes = [n for n in scene.nodes if n.kind == "class"]
    if len(nodes) < 2:
        return
    by_id = {n.id: n for n in nodes}
    adjacency = {n.id: set() for n in nodes}
    for edge in scene.edges:
        if edge.source in adjacency and edge.target in adjacency and edge.source != edge.target:
            adjacency[edge.source].add(edge.target)
            adjacency[edge.target].add(edge.source)

    unseen = set(adjacency)
    components = []
    while unseen:
        root = min(unseen)
        stack, component = [root], []
        unseen.remove(root)
        while stack:
            current = stack.pop()
            component.append(current)
            for neighbor in sorted(adjacency[current]):
                if neighbor in unseen:
                    unseen.remove(neighbor)
                    stack.append(neighbor)
        components.append(component)
    components.sort(key=lambda c: (-len(c), min(c)))

    # Build compact layered coordinates for each component before packing.
    packed = []
    for component in components:
        hub = max(component, key=lambda item: (len(adjacency[item]), item))
        layers, visited, frontier = [[hub]], {hub}, [hub]
        while frontier:
            following = sorted({n for item in frontier for n in adjacency[item]
                                if n in component and n not in visited},
                               key=lambda item: (-len(adjacency[item]), item))
            if not following:
                break
            layers.append(following)
            visited.update(following)
            frontier = following
        remaining = sorted(set(component) - visited)
        if remaining:
            layers.append(remaining)

        local_y = 0
        local_positions = {}
        comp_width = 0
        for layer in layers:
            layer_width = sum(by_id[item].w for item in layer) + gap_x * (len(layer)-1)
            comp_width = max(comp_width, layer_width)
        for layer in layers:
            layer_width = sum(by_id[item].w for item in layer) + gap_x * (len(layer)-1)
            x = (comp_width-layer_width)/2
            row_height = max(by_id[item].h for item in layer)
            for item in layer:
                local_positions[item] = (x, local_y)
                x += by_id[item].w + gap_x
            local_y += row_height + gap_y
        packed.append((local_positions, comp_width, max(0, local_y-gap_y)))

    # A wide row prevents the old one-component-per-row waterfall effect.
    target_width = max(1500, min(2200, sum(min(w, 760) for _, w, _ in packed)))
    cursor_x, cursor_y, row_height = margin_x, margin_y, 0
    row_gap = 100
    for local_positions, comp_width, comp_height in packed:
        width = min(comp_width, target_width)
        if cursor_x > margin_x and cursor_x + width > margin_x + target_width:
            cursor_x = margin_x
            cursor_y += row_height + row_gap
            row_height = 0
        for item, (lx, ly) in local_positions.items():
            by_id[item].x = cursor_x + lx
            by_id[item].y = cursor_y + ly
        cursor_x += width + 100
        row_height = max(row_height, comp_height)


class ClassLayoutEngine:
    """Place connected class components using deterministic layered packing."""
    def layout(self, scene: Scene, **options) -> Scene:
        _layout_class_components(scene, **options)
        return scene

"""Shared orthogonal routing engine for class and behavioral diagrams."""
from __future__ import annotations
from .scene import Node, Edge, Scene

def _rect_intersection(node, toward_x, toward_y):
    cx,cy=node.x+node.w/2,node.y+node.h/2
    dx,dy=toward_x-cx,toward_y-cy
    if dx==0 and dy==0: return cx,cy
    tx=(node.w/2)/abs(dx) if dx else float("inf")
    ty=(node.h/2)/abs(dy) if dy else float("inf")
    t=min(tx,ty)
    return cx+dx*t,cy+dy*t

def _self_loop_points(node, index=0, scale=1.0):
    """Return a cubic loop routed outside the right edge of a self-associated node."""
    offset=34+index*28
    x=node.x+node.w
    top=node.y+node.h*(0.22-index*0.04)
    bottom=node.y+node.h*(0.78+index*0.04)
    reach=x+78+index*42
    return [(x-2,top),(reach,top-offset),(reach,bottom+offset),(x-2,bottom)]

def _edge_points(edge, node_map, self_index=0):
    """Legacy straight-line endpoints; retained for callers outside the renderer."""
    a=node_map.get(edge.source); b=node_map.get(edge.target)
    if not a or not b: return None
    if edge.source==edge.target:
        return _self_loop_points(a,self_index)
    ac=(a.x+a.w/2,a.y+a.h/2); bc=(b.x+b.w/2,b.y+b.h/2)
    return [_rect_intersection(a,*bc),_rect_intersection(b,*ac)]


def _segment_hits_rect(p1, p2, node, padding=10):
    """True when an axis-aligned segment crosses a node other than its endpoints."""
    x1,y1=p1; x2,y2=p2
    left=node.x-padding; right=node.x+node.w+padding
    top=node.y-padding; bottom=node.y+node.h+padding
    if abs(y1-y2) < 1e-6:
        return top < y1 < bottom and max(min(x1,x2),left) < min(max(x1,x2),right)
    if abs(x1-x2) < 1e-6:
        return left < x1 < right and max(min(y1,y2),top) < min(max(y1,y2),bottom)
    return False


def _polyline_length(points):
    return sum(abs(points[i+1][0]-points[i][0])+abs(points[i+1][1]-points[i][1])
               for i in range(len(points)-1))


def _route_orthogonal(edge, node_map, obstacles=(), occupied=()):
    """Route an edge on a visibility-style Manhattan grid.

    Candidate channels are placed beside obstacle boundaries. Routes are scored
    lexicographically by obstacle hits, crossings, collinear conflicts, length,
    and bends. Edge direction is never reversed.
    """
    a=node_map.get(edge.source); b=node_map.get(edge.target)
    if not a or not b or edge.source == edge.target:
        return None

    def ports(node, toward, preferred_axis):
        cx, cy = node.x + node.w/2, node.y + node.h/2
        all_ports = {
            "R": (node.x+node.w, cy, "R"),
            "L": (node.x, cy, "L"),
            "B": (cx, node.y+node.h, "B"),
            "T": (cx, node.y, "T"),
        }
        # Prefer the midpoint of the side facing the other node. This keeps
        # activity/control-flow connectors visually centered on each node.
        if preferred_axis == "H":
            primary = ("R", "L") if toward[0] >= cx else ("L", "R")
            secondary = ("B", "T") if toward[1] >= cy else ("T", "B")
        else:
            primary = ("B", "T") if toward[1] >= cy else ("T", "B")
            secondary = ("R", "L") if toward[0] >= cx else ("L", "R")
        order = (*primary, *secondary)
        return [all_ports[side] for side in order]

    ac=(a.x+a.w/2,a.y+a.h/2); bc=(b.x+b.w/2,b.y+b.h/2)
    preferred_axis = "H" if abs(bc[0]-ac[0]) >= abs(bc[1]-ac[1]) else "V"
    start_ports=ports(a,bc,preferred_axis); end_ports=ports(b,ac,preferred_axis)
    pad=24
    x_channels=set()
    y_channels=set()
    for n in obstacles:
        if n.id in (a.id,b.id) or n.kind=="lane":
            continue
        x_channels.update((n.x-pad,n.x+n.w+pad))
        y_channels.update((n.y-pad,n.y+n.h+pad))
    # Also offer outer channels for layouts with dense/overlapping obstacles.
    x_channels.update((min(a.x,b.x)-pad,max(a.x+a.w,b.x+b.w)+pad))
    y_channels.update((min(a.y,b.y)-pad,max(a.y+a.h,b.y+b.h)+pad))
    mid_x=(ac[0]+bc[0])/2
    mid_y=(ac[1]+bc[1])/2
    x_channels=set(sorted(x_channels,key=lambda value:abs(value-mid_x))[:8])
    y_channels=set(sorted(y_channels,key=lambda value:abs(value-mid_y))[:8])

    candidates=[]
    for sx,sy,ss in start_ports:
        for ex,ey,es in end_ports:
            raw=[[(sx,sy),(ex,sy),(ex,ey)],
                 [(sx,sy),(sx,ey),(ex,ey)]]
            # H-V-H and V-H-V channels around each obstacle boundary.
            raw.extend([[(sx,sy),(cx,sy),(cx,ey),(ex,ey)] for cx in x_channels])
            raw.extend([[(sx,sy),(sx,cy),(ex,cy),(ex,ey)] for cy in y_channels])
            # Prefer exiting/entering on the selected side.
            for pts in raw:
                if len(pts)<2: continue
                first,second=pts[0],pts[1]
                penultimate,last=pts[-2],pts[-1]
                outward=((ss=="R" and second[0]>=first[0]) or
                         (ss=="L" and second[0]<=first[0]) or
                         (ss=="B" and second[1]>=first[1]) or
                         (ss=="T" and second[1]<=first[1]))
                inward=((es=="R" and penultimate[0]>=last[0]) or
                        (es=="L" and penultimate[0]<=last[0]) or
                        (es=="B" and penultimate[1]>=last[1]) or
                        (es=="T" and penultimate[1]<=last[1]))
                if not outward or not inward: continue
                compact=[]
                for point in pts:
                    if not compact or point!=compact[-1]: compact.append(point)
                i=1
                while i<len(compact)-1:
                    p0,p1,p2=compact[i-1:i+2]
                    if ((abs(p0[0]-p1[0])<1e-6 and abs(p1[0]-p2[0])<1e-6) or
                        (abs(p0[1]-p1[1])<1e-6 and abs(p1[1]-p2[1])<1e-6)):
                        compact.pop(i)
                    else: i+=1
                segments=list(zip(compact,compact[1:]))
                collisions=sum(1 for p1,p2 in segments for n in obstacles
                               if n.id not in (a.id,b.id)
                               and _segment_hits_rect(p1,p2,n,padding=3))
                crossings=0
                overlaps=0
                if collisions == 0:
                    for p1,p2 in segments:
                        for route in occupied:
                            for q1,q2 in zip(route,route[1:]):
                                if abs(p1[1]-p2[1])<1e-6 and abs(q1[0]-q2[0])<1e-6:
                                    crossings += int(min(p1[0],p2[0])<q1[0]<max(p1[0],p2[0]) and
                                                     min(q1[1],q2[1])<p1[1]<max(q1[1],q2[1]))
                                elif abs(p1[0]-p2[0])<1e-6 and abs(q1[1]-q2[1])<1e-6:
                                    crossings += int(min(q1[0],q2[0])<p1[0]<max(q1[0],q2[0]) and
                                                     min(p1[1],p2[1])<q1[1]<max(p1[1],p2[1]))
                                if abs(p1[1]-p2[1])<1e-6 and abs(q1[1]-q2[1])<1e-6 and abs(p1[1]-q1[1])<1e-6:
                                    overlaps += int(max(min(p1[0],p2[0]),min(q1[0],q2[0])) <
                                                     min(max(p1[0],p2[0]),max(q1[0],q2[0])))
                                if abs(p1[0]-p2[0])<1e-6 and abs(q1[0]-q2[0])<1e-6 and abs(p1[0]-q1[0])<1e-6:
                                    overlaps += int(max(min(p1[1],p2[1]),min(q1[1],q2[1])) <
                                                     min(max(p1[1],p2[1]),max(q1[1],q2[1])))
                length=_polyline_length(compact)
                bends=max(0,len(compact)-2)
                score=(collisions*1_000_000 + crossings*25_000 +
                       overlaps*8_000 + length + bends*45)
                candidates.append((score,compact))
    return min(candidates,key=lambda item:item[0])[1] if candidates else None

def _scene_routes(scene):
    """Return deterministic orthogonal routes keyed by edge index."""
    node_map={n.id:n for n in scene.nodes}
    obstacles=list(scene.nodes)
    occupied=[]; routes={}
    # Short local edges first reserve clean corridors before long cross-lane calls.
    ordered=sorted(enumerate(scene.edges), key=lambda pair: (
        pair[1].kind == 'invocation',
        0 if pair[1].kind in ('flow','merge','branch_true','branch_false','loop_back') else 1,
        _polyline_length(_edge_points(pair[1],node_map) or [(0,0),(0,0)])))
    for index,edge in ordered:
        if edge.source==edge.target:
            continue
        points=_route_orthogonal(edge,node_map,obstacles,occupied)
        if points:
            routes[index]=points; occupied.append(points)
    return routes

class OrthogonalRoutingEngine:
    """Deterministic Manhattan router shared by every diagram layout."""
    def route_scene(self, scene: Scene) -> dict[int, list[tuple[float, float]]]:
        return _scene_routes(scene)

    def route_edge(self, edge: Edge, nodes: dict[str, Node], obstacles=(), occupied=()):
        return _route_orthogonal(edge, nodes, obstacles, occupied)


def edge_label_positions(scene: Scene, routes=None):
    """Place relationship labels beside route segments without covering nodes.

    The returned mapping uses edge indices so Tk, SVG, and PNG share identical
    label geometry.
    """
    routes = routes or _scene_routes(scene)
    node_map = {n.id:n for n in scene.nodes}
    placed = []
    result = {}
    for index, edge in enumerate(scene.edges):
        if not edge.label or edge.kind == "invocation" or edge.source == edge.target:
            continue
        points = routes.get(index)
        if not points:
            continue
        segments = list(zip(points, points[1:]))
        candidates = []
        for p1, p2 in segments:
            length = abs(p2[0]-p1[0]) + abs(p2[1]-p1[1])
            if length < 30:
                continue
            horizontal = abs(p1[1]-p2[1]) < 1e-6
            mx, my = (p1[0]+p2[0])/2, (p1[1]+p2[1])/2
            offsets = [(0,-13),(0,13)] if horizontal else [(-14,0),(14,0)]
            for ox, oy in offsets:
                x,y=mx+ox,my+oy
                width=max(34,min(220,len(edge.label)*6.2+10))
                box=(x-width/2,y-9,x+width/2,y+9)
                node_hits=sum(1 for n in scene.nodes if n.id not in (edge.source,edge.target)
                              and
                              box[0] < n.x+n.w and box[2] > n.x and
                              box[1] < n.y+n.h and box[3] > n.y)
                label_hits=sum(1 for other in placed if
                               box[0] < other[0]+other[2]/2 and box[2] > other[0]-other[2]/2 and
                               box[1] < other[1]+9 and box[3] > other[1]-9)
                # Prefer a longer horizontal segment, then a clear label region.
                score=node_hits*100000 + label_hits*25000 - min(length,500)*0.1
                candidates.append((score,x,y,width))
        if candidates:
            _,x,y,width=min(candidates,key=lambda item:item[0])
            result[index]=(x,y,width)
            placed.append((x,y,width))
    return result

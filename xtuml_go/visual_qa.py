"""Geometry and semantic completeness checks for rendered diagram scenes."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from itertools import combinations
from .scene import Scene
from .routing import _scene_routes, _segment_hits_rect, _polyline_length

EPS = 1e-6

@dataclass
class SceneQA:
    node_count: int
    edge_count: int
    missing_endpoints: int
    overlapping_node_pairs: int
    orthogonal_route_violations: int
    obstacle_collisions: int
    edge_crossings: int
    min_node_gap: float
    node_occupancy: float
    bounds_width: float
    bounds_height: float

    def to_dict(self):
        return asdict(self)

def _overlap(a, b):
    return (a.x < b.x+b.w-EPS and a.x+a.w > b.x+EPS and
            a.y < b.y+b.h-EPS and a.y+a.h > b.y+EPS)

def _segment_crosses(p1, p2, q1, q2):
    # Strict interior crossing; touching endpoints or collinear overlaps are not counted.
    p_h = abs(p1[1]-p2[1]) < EPS
    q_h = abs(q1[1]-q2[1]) < EPS
    if p_h == q_h:
        return False
    h1,h2 = (p1,p2) if p_h else (q1,q2)
    v1,v2 = (q1,q2) if p_h else (p1,p2)
    x,y = v1[0],h1[1]
    return (min(h1[0],h2[0])+EPS < x < max(h1[0],h2[0])-EPS and
            min(v1[1],v2[1])+EPS < y < max(v1[1],v2[1])-EPS)

def inspect_scene(scene: Scene) -> SceneQA:
    nodes = list(scene.nodes)
    node_map = {n.id:n for n in nodes}
    missing = sum(1 for e in scene.edges if e.source not in node_map or e.target not in node_map)
    overlaps = sum(1 for a,b in combinations(nodes,2)
                   if a.kind != "lane" and b.kind != "lane" and _overlap(a,b))
    routes = _scene_routes(scene)
    orthogonal = 0
    obstacle_hits = 0
    route_items = []
    for idx,e in enumerate(scene.edges):
        if e.source == e.target or e.source not in node_map or e.target not in node_map:
            continue
        pts = routes.get(idx)
        if not pts:
            orthogonal += 1
            continue
        for p,q in zip(pts,pts[1:]):
            if abs(p[0]-q[0]) > EPS and abs(p[1]-q[1]) > EPS:
                orthogonal += 1
            for n in nodes:
                if n.id not in (e.source,e.target):
                    if _segment_hits_rect(p,q,n,padding=2):
                        obstacle_hits += 1
        route_items.append((idx,e,pts))
    crossings = 0
    for (i,e1,p),(j,e2,q) in combinations(route_items,2):
        if {e1.source,e1.target} & {e2.source,e2.target}:
            continue
        crossings += sum(1 for p1,p2 in zip(p,p[1:]) for q1,q2 in zip(q,q[1:])
                         if _segment_crosses(p1,p2,q1,q2))
    if nodes:
        left=min(n.x for n in nodes); top=min(n.y for n in nodes)
        right=max(n.x+n.w for n in nodes); bottom=max(n.y+n.h for n in nodes)
        width=max(0,right-left); height=max(0,bottom-top)
        occupied=sum(n.w*n.h for n in nodes if n.kind != "lane")
        occupancy=occupied/(width*height) if width and height else 0
    else:
        width=height=occupancy=0
    gaps=[]
    for a,b in combinations(nodes,2):
        if a.kind=="lane" or b.kind=="lane": continue
        dx=max(0,b.x-(a.x+a.w),a.x-(b.x+b.w))
        dy=max(0,b.y-(a.y+a.h),a.y-(b.y+b.h))
        if not _overlap(a,b):
            gaps.append((dx*dx+dy*dy)**0.5)
    return SceneQA(len(nodes),len(scene.edges),missing,overlaps,orthogonal,
                   obstacle_hits,crossings,min(gaps) if gaps else 0,
                   occupancy,width,height)

def validate_scene(scene: Scene):
    report=inspect_scene(scene)
    errors=[]
    if report.missing_endpoints: errors.append(f"{report.missing_endpoints} edge(s) reference missing nodes")
    if report.overlapping_node_pairs: errors.append(f"{report.overlapping_node_pairs} node pair(s) overlap")
    if report.orthogonal_route_violations: errors.append(f"{report.orthogonal_route_violations} route(s) are missing/non-orthogonal")
    if report.obstacle_collisions: errors.append(f"{report.obstacle_collisions} route segment(s) intersect unrelated nodes")
    return report, errors

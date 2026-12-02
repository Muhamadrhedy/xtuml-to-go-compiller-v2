"""Interactive diagram scene generation and rendering for the supported xtUML subset.

This module is intentionally isolated from parsing, semantic validation and code generation.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import html
import math

NAVY="#0C2C55"; TEAL="#296374"; CYAN="#629FAF"; IVORY="#EDEEDC"
WHITE="#FFFFFF"; INK="#17283D"; MUTED="#607487"; BORDER="#D5DFDF"
PURPLE="#6C5B7B"; ORANGE="#A66A32"; BG="#F8FAF8"

from .scene import Node, Edge, Scene
from .class_layout import _layout_class_components, ClassLayoutEngine
from .routing import (
    _rect_intersection, _self_loop_points, _edge_points, _segment_hits_rect,
    _polyline_length, _route_orthogonal, _scene_routes, edge_label_positions, OrthogonalRoutingEngine,
)
from .behavioral_layout import BehavioralLayoutEngine

def _position(positions, key, default):
    value=positions.get(key)
    if isinstance(value,(list,tuple)) and len(value)==2:
        try: return float(value[0]),float(value[1])
        except (TypeError,ValueError): pass
    return default

def _auto_grid(items, positions, prefix, start=(80,100), cols=3, gap=(300,210), size=(230,110)):
    result=[]
    for i,item in enumerate(items):
        x,y=_position(positions,f"{prefix}:{item[0]}",(start[0]+(i%cols)*gap[0],start[1]+(i//cols)*gap[1]))
        result.append(Node(f"{prefix}:{item[0]}",item[1],item[2],x,y,item[3] if len(item)>3 else size[0],item[4] if len(item)>4 else size[1],item[5] if len(item)>5 else []))
    return result

def _bounds(scene):
    if not scene.nodes: return (0,0,900,500)
    right=max(n.x+n.w+(210 if any(e.source==e.target==n.id for e in scene.edges) else 0) for n in scene.nodes)
    bottom=max(n.y+n.h for n in scene.nodes)
    return (0,0,max(900,right+100),max(500,bottom+100))

def build_scene(kind, model, positions=None):
    positions=positions or {}
    if kind not in ("class","state","action"):
        raise ValueError(f"Unknown diagram kind: {kind}")
    scene=Scene({"class":"CLASS DIAGRAM","state":"STATE MACHINE DIAGRAM","action":"ACTION LANGUAGE DIAGRAM"}[kind])
    if kind=="class":
        items=[]
        for c in model.classes:
            details=[f"{a.visibility} {a.name}: {a.type_name}" for a in c.attributes]
            details += [f"{o.visibility} {o.name}({', '.join(p.name+': '+p.type_name for p in o.params)})"+(f": {o.return_type}" if o.return_type else "") for o in c.operations]
            if c.is_abstract: details.insert(0,"«abstract»")
            h=max(100,58+len(details)*23)
            longest=max((len(line) for line in details),default=len(c.name))
            w=max(260,min(560,int(max(longest*7.1+42,len(c.name)*10+42))))
            items.append((c.name,c.name,"class",w,h,details))
        max_h=max((item[4] for item in items),default=140)
        scene.nodes=_auto_grid(items,positions,"class",gap=(360,max(230,max_h+75)))
        names={c.name for c in model.classes}
        for c in model.classes:
            if c.parent and c.parent in names:
                scene.edges.append(Edge(f"class:{c.name}",f"class:{c.parent}","generalization","inheritance"))
        self_counts={}
        for a in model.associations:
            if a.source not in names or a.target not in names: continue
            label=f"{a.field_name} [{a.multiplicity}]"
            scene.edges.append(Edge(f"class:{a.source}",f"class:{a.target}",label,
                                    "self_association" if a.source==a.target else "association"))
            if a.source==a.target:
                self_counts[a.source]=self_counts.get(a.source,0)+1
        ClassLayoutEngine().layout(scene)
        for node in scene.nodes:
            if node.kind == "class":
                saved = positions.get(node.id)
                if isinstance(saved, (list, tuple)) and len(saved) == 2:
                    try:
                        node.x, node.y = float(saved[0]), float(saved[1])
                    except (TypeError, ValueError):
                        pass
    elif kind=="state":
        all_items=[]
        for c in model.classes:
            sm=c.state_machine
            if not sm: continue
            for st in sm.states:
                details=[]
                if st.entry_action: details.append(f"entry / {st.entry_action}")
                if st.exit_action: details.append(f"exit / {st.exit_action}")
                all_items.append((f"{c.name}.{sm.name}.{st.name}",st.name,"state",260,120,details))
            for tr in sm.transitions:
                src=f"state:{c.name}.{sm.name}.{tr.source}"
                dst=f"state:{c.name}.{sm.name}.{tr.target}"
                label=tr.event+(f" [{tr.guard}]" if tr.guard else "")+(f" / {tr.action}" if tr.action else "")
                scene.edges.append(Edge(src,dst,label,"transition"))
            if sm.initial:
                init_id=f"initial:{c.name}.{sm.name}"
                target=f"state:{c.name}.{sm.name}.{sm.initial}"
                scene.edges.append(Edge(init_id,target,"","initial"))
                all_items.append((f"@initial.{c.name}.{sm.name}","●","initial",30,30,[]))
        scene.nodes=_auto_grid(all_items,positions,"state",gap=(360,230))
        for n in scene.nodes:
            if n.kind=="initial":
                n.id=n.id.replace("state:@initial.","initial:")
    else:
        # Build a control-flow graph for each ActionBlock. IF creates true/false
        # branches that rejoin at MERGE; WHILE creates a back-edge to its test.
        cursor_y=80
        for action_index, action in enumerate(model.actions):
            prefix=f"{action.owner}.{action.name}"
            start_id=f"action:{prefix}:start"
            end_id=f"action:{prefix}:end"
            start=Node(start_id,"START","start",380,cursor_y,150,54)
            scene.nodes.append(start)
            previous=start_id
            next_y=cursor_y+105
            max_y=cursor_y
            counter=[0]

            def add_node(node_id,label,node_kind,x,y,w=250,h=64,details=None):
                node=Node(node_id,label,node_kind,*_position(positions,node_id,(x,y)),w,h,details or [])
                scene.nodes.append(node)
                return node

            def sequence(statements, incoming, x, y, path="root", entry_label=""):
                nonlocal max_y
                current=incoming
                current_y=y
                for stmt_index, stmt in enumerate(statements):
                    sid=f"action:{prefix}:{path}:{stmt_index}"
                    edge_label = entry_label if stmt_index == 0 else ""
                    if stmt.kind=="if":
                        decision=add_node(sid,f"IF {stmt.expression}","decision",x,current_y,200,82)
                        scene.edges.append(Edge(current,sid,edge_label,"branch_true" if edge_label else "flow"))
                        then_last,then_y=sequence(stmt.body,sid,x-205,current_y+145,path+f":{stmt_index}:then","TRUE") if stmt.body else (sid,current_y+145)
                        if not stmt.body:
                            scene.edges.append(Edge(sid,f"{sid}:merge","TRUE","branch_true"))
                        branch_y=current_y+145
                        else_id=f"{sid}:else"
                        if stmt.else_body:
                            else_node=add_node(else_id,"ELSE","branch",x+245,branch_y,150,54)
                            scene.edges.append(Edge(sid,else_id,"FALSE","branch_false"))
                            else_last,else_y=sequence(stmt.else_body,else_id,x+245,branch_y+95,path+f":{stmt_index}:else")
                        else:
                            else_last,else_y=sid,branch_y
                        merge_y=max(then_y,else_y)+65
                        merge_id=f"{sid}:merge"
                        add_node(merge_id,"MERGE","merge",x+20,merge_y,160,54)
                        if stmt.body:
                            scene.edges.append(Edge(then_last,merge_id,"","merge"))
                        if stmt.else_body:
                            scene.edges.append(Edge(else_last,merge_id,"","merge"))
                        else:
                            scene.edges.append(Edge(sid,merge_id,"FALSE","branch_false"))
                        current=merge_id
                        current_y=merge_y+105
                        max_y=max(max_y,merge_y+54)
                    elif stmt.kind=="while":
                        decision=add_node(sid,f"WHILE {stmt.expression}","decision",x,current_y,220,82)
                        scene.edges.append(Edge(current,sid,edge_label,"branch_true" if edge_label else "flow"))
                        exit_id=f"{sid}:exit"
                        exit_node=add_node(exit_id,"LOOP EXIT","merge",x+300,current_y+145,160,54)
                        scene.edges.append(Edge(sid,exit_id,"FALSE","branch_false"))
                        if stmt.body:
                            body_last,body_y=sequence(stmt.body,sid,x-5,current_y+145,path+f":{stmt_index}:body","TRUE")
                            scene.edges.append(Edge(body_last,sid,"BACK","loop_back"))
                            max_y=max(max_y,body_y)
                        else:
                            scene.edges.append(Edge(sid,exit_id,"TRUE/FALSE","branch"))
                        current=exit_id
                        current_y=max(current_y+250, (max_y+100 if stmt.body else current_y+250))
                        max_y=max(max_y,exit_node.y+exit_node.h)
                    elif stmt.kind=="assign":
                        node=add_node(sid,f"{stmt.target} = {stmt.expression}","action",x,current_y,270,66)
                        scene.edges.append(Edge(current,sid,edge_label,"branch_true" if edge_label else "flow"))
                        current=sid; current_y+=105; max_y=max(max_y,node.y+node.h)
                    elif stmt.kind=="return":
                        node=add_node(sid,f"RETURN {stmt.expression or ''}","return",x,current_y,250,66)
                        scene.edges.append(Edge(current,sid,edge_label,"branch_true" if edge_label else "flow"))
                        current=sid; current_y+=105; max_y=max(max_y,node.y+node.h)
                    else:
                        node=add_node(sid,f"{stmt.kind}: {stmt.expression or stmt.target or ''}","action",x,current_y,260,66)
                        scene.edges.append(Edge(current,sid,edge_label,"branch_true" if edge_label else "flow"))
                        current=sid; current_y+=105; max_y=max(max_y,node.y+node.h)
                return current,current_y

            if action.statements:
                previous,next_y=sequence(action.statements,previous,380,next_y)
            end=add_node(end_id,"END","end",380,next_y,150,54)
            scene.edges.append(Edge(previous,end_id,"","flow"))
            max_y=max(max_y,end.y+end.h)
            cursor_y=max_y+145
    return scene


def build_behavioral_scene(model, positions=None):
    """Build semantic state/action scenes, then compose them via the layout engine."""
    positions = positions or {}
    state_scene = build_scene("state", model, positions)
    action_scene = build_scene("action", model, positions)
    return BehavioralLayoutEngine().layout(model, state_scene, action_scene, positions)


def _draw_text(canvas, x, y, text, *, fill=INK, font=("Segoe UI",9), anchor="center", width=None, tags=()):
    return canvas.create_text(x,y,text=text,fill=fill,font=font,anchor=anchor,width=width,tags=tags)


def _draw_edge_label(canvas, x, y, label, color, tags=()):
    text_id = _draw_text(canvas,x,y,label,fill=color,font=("Segoe UI",8,"bold"),width=260,tags=tags)
    bounds = canvas.bbox(text_id)
    if bounds and hasattr(canvas, "tag_lower"):
        pad=3
        bg_id=canvas.create_rectangle(bounds[0]-pad,bounds[1]-1,bounds[2]+pad,bounds[3]+1,
                                      fill=BG,outline=BG,tags=("edge-label-bg", *tags))
        canvas.tag_lower(bg_id,text_id)
    return text_id

def draw_scene(canvas, scene, on_drag=None):
    canvas.delete("all")
    canvas.configure(background=BG)
    node_map={n.id:n for n in scene.nodes}
    self_counts={}
    routes=OrthogonalRoutingEngine().route_scene(scene)
    label_positions=edge_label_positions(scene,routes)
    for edge_index,e in enumerate(scene.edges):
        if e.source==e.target:
            self_counts[e.source]=self_counts.get(e.source,0)+1
            idx=self_counts[e.source]-1
            n=node_map.get(e.source)
            if not n: continue
            x1,y1,x2,y2=_self_loop_points(n,idx)[0][0],_self_loop_points(n,idx)[0][1],_self_loop_points(n,idx)[3][0],_self_loop_points(n,idx)[3][1]
            pts=_self_loop_points(n,idx)
            flat=[v for p in pts for v in p]
            canvas.create_line(*flat,fill=TEAL,width=2,arrow="last",smooth=True,splinesteps=24,tags=("edge",f"edge:{edge_index}"))
            _draw_text(canvas,n.x+n.w+92+idx*42,n.y+n.h/2+(idx*30-15),e.label,fill=TEAL,font=("Segoe UI",8,"bold"),tags=(f"edge-label:{edge_index}",))
            continue
        a=node_map.get(e.source); b=node_map.get(e.target)
        pts=routes.get(edge_index) or _edge_points(e,node_map)
        if not pts or not a or not b: continue
        color=PURPLE if e.kind=="inheritance" else TEAL
        if e.kind=="initial": color=INK
        if e.kind=="invocation": color=ORANGE
        dash=(5, 3) if e.kind=="invocation" else None
        flat=[coordinate for point in pts for coordinate in point]
        canvas.create_line(*flat,fill=color,width=2,dash=dash,arrow="last",joinstyle="round",tags=("edge",f"edge:{edge_index}"))
        if e.label and e.kind != "invocation":
            label = label_positions.get(edge_index)
            if label:
                _draw_edge_label(canvas,label[0],label[1],e.label,color,tags=(f"edge-label:{edge_index}",))
    for n in scene.nodes:
        x,y,w,h=n.x,n.y,n.w,n.h
        tags=("node",f"node:{n.id}")
        if n.kind=="lane":
            canvas.create_rectangle(x,y,x+w,y+h,fill=NAVY,outline=NAVY,
                                    width=1,tags=tags)
            _draw_text(canvas,x+18,y+h/2,n.label,fill=WHITE,
                       font=("Segoe UI",11,"bold"),anchor="w",tags=tags)
        elif n.kind=="invoke":
            canvas.create_rectangle(x,y,x+w,y+h,fill="#FFF4E5",outline=ORANGE,
                                    width=2,dash=(4,2),tags=tags)
            _draw_text(canvas,x+w/2,y+17,n.label,fill="#7C4A1D",
                       font=("Segoe UI",8,"bold"),width=w-12,tags=tags)
            if n.details:
                _draw_text(canvas,x+w/2,y+37,n.details[0],fill=MUTED,
                           font=("Segoe UI",7),width=w-12,tags=tags)
        elif n.kind=="decision":
            pts=[x+w/2,y,x+w,y+h/2,x+w/2,y+h,x,y+h/2]
            canvas.create_polygon(pts,fill="#FFF2DD",outline=ORANGE,width=2,tags=tags)
            _draw_text(canvas,x+w/2,y+h/2,n.label,fill=INK,font=("Segoe UI",9,"bold"),width=w-18,tags=tags)
        elif n.kind in ("start","end","initial"):
            canvas.create_oval(x,y,x+w,y+h,fill=TEAL if n.kind=="start" else NAVY,outline=TEAL,tags=tags)
            if n.kind=="initial":
                canvas.create_oval(x+w*0.34,y+h*0.34,x+w*0.66,y+h*0.66,
                                   fill=WHITE,outline=WHITE,tags=tags)
            else:
                _draw_text(canvas,x+w/2,y+h/2,n.label,fill=WHITE,font=("Segoe UI",9,"bold"),tags=tags)
        else:
            fill={"class":WHITE,"state":"#EAF1F2","return":"#E8E2EF","branch":"#F3F0F6","merge":"#F3F0F6"}.get(n.kind,WHITE)
            canvas.create_rectangle(x,y,x+w,y+h,fill=fill,outline=TEAL if n.kind in ("class","state","action") else PURPLE,width=2,tags=tags)
            if n.kind=="class":
                canvas.create_rectangle(x,y,x+w,y+38,fill=NAVY,outline=NAVY,tags=tags)
                _draw_text(canvas,x+w/2,y+19,n.label,fill=WHITE,font=("Segoe UI",10,"bold"),tags=tags)
                yy=y+51
                for d in n.details:
                    _draw_text(canvas,x+10,yy,d,fill=INK,font=("Consolas",8),anchor="w",tags=tags); yy+=20
            else:
                _draw_text(canvas,x+w/2,y+24,n.label,fill=INK,font=("Segoe UI",9,"bold"),width=w-14,tags=tags)
                for i,d in enumerate(n.details):
                    _draw_text(canvas,x+w/2,y+52+i*17,d,fill=MUTED,font=("Segoe UI",8),tags=tags)
    if on_drag:
        canvas.tag_bind("node","<ButtonPress-1>",on_drag[0])
        canvas.tag_bind("node","<B1-Motion>",on_drag[1])
        canvas.tag_bind("node","<ButtonRelease-1>",on_drag[2])
    canvas.configure(scrollregion=_bounds(scene))

def draw_class_diagram(canvas, model): draw_scene(canvas,build_scene("class",model))
def draw_state_diagram(canvas, model): draw_scene(canvas,build_scene("state",model))
def draw_action_diagram(canvas, model): draw_scene(canvas,build_scene("action",model))

def export_scene(scene, path, fmt="svg", scale=2):
    """Export the same scene geometry to SVG or PNG."""
    path=Path(path); fmt=fmt.lower()
    _,_,width,height=_bounds(scene)
    nm={n.id:n for n in scene.nodes}
    if fmt=="svg":
        parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
               f'<rect width="100%" height="100%" fill="{BG}"/>',
               '<defs>'
               '<marker id="arrow-teal" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L0,6 L9,3 z" fill="#296374"/></marker>'
               '<marker id="arrow-purple" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L0,6 L9,3 z" fill="#6C5B7B"/></marker>'
               '<marker id="arrow-orange" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L0,6 L9,3 z" fill="#A66A32"/></marker>'
               '</defs>']
        self_counts={}
        routes=OrthogonalRoutingEngine().route_scene(scene)
        label_positions=edge_label_positions(scene,routes)
        for edge_index,e in enumerate(scene.edges):
            a=nm.get(e.source); b=nm.get(e.target)
            if not a or not b: continue
            if e.source==e.target:
                idx=self_counts.get(e.source,0); self_counts[e.source]=idx+1
                p=_self_loop_points(a,idx)
                d=f"M {p[0][0]} {p[0][1]} C {p[1][0]} {p[1][1]}, {p[2][0]} {p[2][1]}, {p[3][0]} {p[3][1]}"
                parts.append(f'<path d="{d}" fill="none" stroke="{TEAL}" stroke-width="2" marker-end="url(#arrow-teal)"/>')
                parts.append(f'<text x="{a.x+a.w+92+idx*42}" y="{a.y+a.h/2+(idx*30-15)}" text-anchor="middle" font-size="12" fill="{TEAL}">{html.escape(e.label)}</text>')
                continue
            p=routes.get(edge_index) or _edge_points(e,nm)
            if not p: continue
            color=PURPLE if e.kind=="inheritance" else (ORANGE if e.kind=="invocation" else TEAL)
            dash=' stroke-dasharray="6 4"' if e.kind=="invocation" else ''
            points=" ".join(f"{x},{y}" for x,y in p)
            marker_id = "arrow-purple" if e.kind == "inheritance" else ("arrow-orange" if e.kind == "invocation" else "arrow-teal")
            parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"{dash} marker-end="url(#{marker_id})"/>')
            if e.label and e.kind != "invocation":
                label = label_positions.get(edge_index)
                if label:
                    tx,ty,_width = label
                    parts.append(f'<text x="{tx}" y="{ty}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" fill="{color}" stroke="{BG}" stroke-width="4" paint-order="stroke">{html.escape(e.label)}</text>')
        for n in scene.nodes:
            fill={"class":WHITE,"state":"#EAF1F2","decision":"#FFF2DD","return":"#E8E2EF","start":TEAL,"end":NAVY,"initial":NAVY,"branch":"#F3F0F6","merge":"#F3F0F6"}.get(n.kind,WHITE)
            if n.kind in ("lane", "invoke"):
                fill = NAVY if n.kind == "lane" else "#FFF4E5"
                stroke = NAVY if n.kind == "lane" else ORANGE
                parts.append(f'<rect x="{n.x}" y="{n.y}" width="{n.w}" height="{n.h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
                text_fill = WHITE if n.kind == "lane" else "#7C4A1D"
                parts.append(f'<text x="{n.x+n.w/2}" y="{n.y+n.h/2+ (0 if n.kind == "invoke" else 5)}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="13" font-weight="bold" fill="{text_fill}">{html.escape(n.label)}</text>')
                if n.kind == "invoke" and n.details:
                    parts.append(f'<text x="{n.x+n.w/2}" y="{n.y+n.h-6}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="9" fill="{MUTED}">{html.escape(n.details[0])}</text>')
                continue
            elif n.kind=="decision":
                pts=f"{n.x+n.w/2},{n.y} {n.x+n.w},{n.y+n.h/2} {n.x+n.w/2},{n.y+n.h} {n.x},{n.y+n.h/2}"
                parts.append(f'<polygon points="{pts}" fill="{fill}" stroke="{ORANGE}" stroke-width="2"/>')
            elif n.kind in ("start","end","initial"):
                parts.append(f'<ellipse cx="{n.x+n.w/2}" cy="{n.y+n.h/2}" rx="{n.w/2}" ry="{n.h/2}" fill="{fill}" stroke="{TEAL}"/>')
                if n.kind=="initial":
                    parts.append(f'<circle cx="{n.x+n.w/2}" cy="{n.y+n.h/2}" r="{min(n.w,n.h)*0.16}" fill="{WHITE}"/>')
            else:
                parts.append(f'<rect x="{n.x}" y="{n.y}" width="{n.w}" height="{n.h}" rx="5" fill="{fill}" stroke="{TEAL}" stroke-width="2"/>')
                if n.kind=="class":
                    parts.append(f'<rect x="{n.x}" y="{n.y}" width="{n.w}" height="38" fill="{NAVY}"/>')
            color=WHITE if n.kind in ("start","end","initial") else INK
            if n.kind=="class":
                parts.append(f'<text x="{n.x+n.w/2}" y="{n.y+24}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="14" font-weight="bold" fill="{WHITE}">{html.escape(n.label)}</text>')
                for i,line in enumerate(n.details):
                    parts.append(f'<text x="{n.x+10}" y="{n.y+56+i*20}" font-family="Consolas, monospace" font-size="12" fill="{INK}">{html.escape(line)}</text>')
            else:
                anchor="middle" if n.kind not in ("start","end") else "middle"
                parts.append(f'<text x="{n.x+n.w/2}" y="{n.y+24}" text-anchor="{anchor}" font-family="Segoe UI, sans-serif" font-size="13" fill="{color}">{html.escape(n.label)}</text>')
                for i,line in enumerate(n.details):
                    parts.append(f'<text x="{n.x+n.w/2}" y="{n.y+48+i*17}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="11" fill="{MUTED}">{html.escape(line)}</text>')
        parts.append("</svg>")
        path.write_text("\n".join(parts),encoding="utf-8")
        return str(path)
    if fmt=="png":
        from PIL import Image, ImageDraw, ImageFont
        im=Image.new("RGB",(int(width*scale),int(height*scale)),BG); d=ImageDraw.Draw(im)
        def xy(v): return int(v*scale)
        try:
            font=ImageFont.truetype("DejaVuSans.ttf",int(12*scale))
            bold=ImageFont.truetype("DejaVuSans-Bold.ttf",int(13*scale))
            small=ImageFont.truetype("DejaVuSans.ttf",int(10*scale))
        except OSError:
            font=bold=small=ImageFont.load_default()
        self_counts={}
        routes=OrthogonalRoutingEngine().route_scene(scene)
        label_positions=edge_label_positions(scene,routes)
        for edge_index,e in enumerate(scene.edges):
            a=nm.get(e.source); b=nm.get(e.target)
            if not a or not b: continue
            if e.source==e.target:
                idx=self_counts.get(e.source,0); self_counts[e.source]=idx+1
                p=_self_loop_points(a,idx)
                points=[]
                for j in range(25):
                    t=j/24; mt=1-t
                    px=mt**3*p[0][0]+3*mt**2*t*p[1][0]+3*mt*t**2*p[2][0]+t**3*p[3][0]
                    py=mt**3*p[0][1]+3*mt**2*t*p[1][1]+3*mt*t**2*p[2][1]+t**3*p[3][1]
                    points.append((xy(px),xy(py)))
                d.line(points,fill=TEAL,width=2*scale)
                x2,y2=points[-1]; x1,y1=points[-2]
            else:
                p=routes.get(edge_index) or _edge_points(e,nm)
                if not p: continue
                scaled=[(xy(px),xy(py)) for px,py in p]
                d.line(scaled,fill=PURPLE if e.kind=="inheritance" else (ORANGE if e.kind=="invocation" else TEAL),width=2*scale,joint="curve")
                (x1,y1),(x2,y2)=scaled[-2],scaled[-1]
            ang=math.atan2(y2-y1,x2-x1); r=10*scale
            arrow_color=PURPLE if e.kind=="inheritance" else (ORANGE if e.kind=="invocation" else TEAL)
            d.polygon([(x2,y2),(x2-r*math.cos(ang-.45),y2-r*math.sin(ang-.45)),(x2-r*math.cos(ang+.45),y2-r*math.sin(ang+.45))],fill=arrow_color)
            if e.label and e.kind != "invocation":
                if e.source==e.target:
                    tx,ty=xy(a.x+a.w+92+idx*42),xy(a.y+a.h/2+(idx*30-15))
                else:
                    label=label_positions.get(edge_index)
                    if not label:
                        continue
                    tx,ty=xy(label[0]),xy(label[1])
                d.text((tx,ty),e.label,fill=arrow_color,font=small,anchor="mm",stroke_width=max(1,scale),stroke_fill=BG)
        for n in scene.nodes:
            box=(xy(n.x),xy(n.y),xy(n.x+n.w),xy(n.y+n.h))
            fill={"class":WHITE,"state":"#EAF1F2","decision":"#FFF2DD","return":"#E8E2EF","start":TEAL,"end":NAVY,"initial":NAVY,"branch":"#F3F0F6","merge":"#F3F0F6"}.get(n.kind,WHITE)
            if n.kind in ("lane", "invoke"):
                node_fill = NAVY if n.kind == "lane" else "#FFF4E5"
                outline = NAVY if n.kind == "lane" else ORANGE
                d.rounded_rectangle(box,radius=7*scale,fill=node_fill,outline=outline,width=2*scale)
                text_fill = WHITE if n.kind == "lane" else "#7C4A1D"
                d.text((xy(n.x+n.w/2),xy(n.y+n.h/2 - (5 if n.kind == "invoke" else 0))),n.label,fill=text_fill,font=bold,anchor="mm")
                if n.kind == "invoke" and n.details:
                    d.text((xy(n.x+n.w/2),xy(n.y+n.h-8)),n.details[0],fill=MUTED,font=small,anchor="mm")
                continue
            elif n.kind in ("start","end","initial"):
                d.ellipse(box,fill=fill,outline=TEAL,width=2*scale)
                if n.kind=="initial":
                    cx,cy=xy(n.x+n.w/2),xy(n.y+n.h/2)
                    r=max(2,xy(min(n.w,n.h)*0.16))
                    d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=WHITE)
            else:
                d.rounded_rectangle(box,radius=5*scale,fill=fill,outline=TEAL,width=2*scale)
            if n.kind=="class":
                d.rectangle((xy(n.x),xy(n.y),xy(n.x+n.w),xy(n.y+38)),fill=NAVY)
                d.text((xy(n.x+n.w/2),xy(n.y+19)),n.label,fill=WHITE,font=bold,anchor="mm")
                for i,line in enumerate(n.details): d.text((xy(n.x+10),xy(n.y+54+i*20)),line,fill=INK,font=small)
            elif n.kind in ("start","end"):
                d.text((xy(n.x+n.w/2),xy(n.y+n.h/2)),n.label,fill=WHITE,font=bold,anchor="mm")
            else:
                d.text((xy(n.x+n.w/2),xy(n.y+24)),n.label,fill=INK,font=font,anchor="mm")
                for i,line in enumerate(n.details): d.text((xy(n.x+n.w/2),xy(n.y+48+i*17)),line,fill=MUTED,font=small,anchor="mm")
        im.save(path)
        return str(path)
    raise ValueError("Format export harus 'png' atau 'svg'.")

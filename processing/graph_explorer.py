"""
processing/graph_explorer.py
-----------------------------
Generates an interactive D3.js graph visual rendered in Streamlit.

Click nodes to highlight connections.
Search to filter by name.
Drag to rearrange.
"""

import json
import networkx as nx


def graph_to_d3(G: nx.DiGraph) -> dict:
    nodes = []
    seen = set()
    for node_id, data in G.nodes(data=True):
        if node_id in seen:
            continue
        seen.add(node_id)
        label = node_id.split("/")[-1] if "/" in str(node_id) else str(node_id)
        nodes.append({
            "id":       node_id,
            "type":     data.get("type", "unknown"),
            "label":    label,
            "full_path": node_id
        })

    links = []
    for src, tgt, data in G.edges(data=True):
        links.append({
            "source":     src,
            "target":     tgt,
            "relation":   data.get("relation", "related"),
            "date":       data.get("date", ""),
            "commit_msg": str(data.get("commit_msg", ""))[:80]
        })

    return {"nodes": nodes, "links": links}


def build_graph_html(G: nx.DiGraph) -> str:
    graph_json = json.dumps(graph_to_d3(G))

    authors = [n for n, d in G.nodes(data=True) if d.get("type") == "author"]
    files   = [n for n, d in G.nodes(data=True) if d.get("type") == "file"]
    prs     = [n for n, d in G.nodes(data=True) if d.get("type") == "pr"]

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
* {{ box-sizing:border-box; margin:0; padding:0; }}
body {{ background:#0d1117; font-family:'Segoe UI',system-ui,sans-serif; color:#e6edf3; overflow:hidden; }}
#stats {{ position:absolute; top:0; left:0; right:0; display:flex; gap:24px; padding:12px 20px;
  background:rgba(22,27,34,0.95); border-bottom:1px solid #30363d; z-index:10; align-items:center; }}
.stat {{ display:flex; flex-direction:column; align-items:center; }}
.stat-number {{ font-size:20px; font-weight:700; color:#58a6ff; }}
.stat-label {{ font-size:11px; color:#8b949e; text-transform:uppercase; letter-spacing:.5px; }}
#search-box {{ margin-left:auto; padding:6px 12px; background:#161b22; border:1px solid #30363d;
  border-radius:6px; color:#e6edf3; font-size:13px; width:200px; outline:none; }}
#search-box:focus {{ border-color:#58a6ff; }}
#legend {{ position:absolute; bottom:20px; left:20px; background:rgba(22,27,34,.9);
  border:1px solid #30363d; border-radius:8px; padding:12px 16px; z-index:10; }}
.legend-item {{ display:flex; align-items:center; gap:8px; margin-bottom:6px; font-size:12px; color:#8b949e; }}
.legend-dot {{ width:10px; height:10px; border-radius:50%; flex-shrink:0; }}
#tooltip {{ position:absolute; background:rgba(22,27,34,.97); border:1px solid #30363d;
  border-radius:8px; padding:10px 14px; font-size:13px; pointer-events:none; display:none;
  max-width:280px; z-index:20; }}
.tt-title {{ font-weight:600; color:#e6edf3; margin-bottom:4px; }}
.tt-sub {{ color:#8b949e; font-size:12px; }}
svg {{ display:block; width:100vw; height:100vh; padding-top:52px; }}
.node circle {{ cursor:pointer; stroke-width:2px; transition:r .15s; }}
.node text {{ font-size:11px; fill:#8b949e; pointer-events:none; user-select:none; }}
.link {{ stroke:#30363d; stroke-opacity:.6; }}
.link.highlighted {{ stroke:#58a6ff; stroke-opacity:1; stroke-width:2; }}
.node.dimmed circle {{ opacity:.12; }}
.node.dimmed text {{ opacity:.08; }}
.node.highlighted circle {{ stroke:#fff; }}
</style></head><body>
<div id="stats">
  <div class="stat"><span class="stat-number">{len(authors)}</span><span class="stat-label">Engineers</span></div>
  <div class="stat"><span class="stat-number">{len(files)}</span><span class="stat-label">Files</span></div>
  <div class="stat"><span class="stat-number">{len(prs)}</span><span class="stat-label">PRs</span></div>
  <div class="stat"><span class="stat-number">{G.number_of_edges()}</span><span class="stat-label">Connections</span></div>
  <input id="search-box" placeholder="Search file or engineer..." type="text">
</div>
<div id="legend">
  <div class="legend-item"><div class="legend-dot" style="background:#58a6ff"></div>Engineer</div>
  <div class="legend-item"><div class="legend-dot" style="background:#3fb950"></div>File</div>
  <div class="legend-item"><div class="legend-dot" style="background:#d29922"></div>Pull Request</div>
  <div class="legend-item"><div class="legend-dot" style="background:#bc8cff"></div>Jira Ticket</div>
</div>
<div id="tooltip"><div class="tt-title" id="tt-title"></div><div class="tt-sub" id="tt-sub"></div></div>
<svg id="graph"></svg>
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.8.5/d3.min.js"></script>
<script>
const graphData = {graph_json};
const colorMap = {{ author:"#58a6ff", file:"#3fb950", pr:"#d29922", jira_ticket:"#bc8cff", unknown:"#8b949e" }};
const radMap   = {{ author:8, file:6, pr:5, jira_ticket:5, unknown:5 }};
const svg = d3.select("#graph");
const W = window.innerWidth, H = window.innerHeight - 52;
const g = svg.append("g");
svg.call(d3.zoom().scaleExtent([0.1,4]).on("zoom", e => g.attr("transform", e.transform)));
const sim = d3.forceSimulation(graphData.nodes)
  .force("link",      d3.forceLink(graphData.links).id(d=>d.id).distance(80))
  .force("charge",    d3.forceManyBody().strength(-200))
  .force("center",    d3.forceCenter(W/2, H/2))
  .force("collision", d3.forceCollide().radius(20));
const link = g.append("g").selectAll("line").data(graphData.links).join("line").attr("class","link");
const node = g.append("g").selectAll("g").data(graphData.nodes).join("g").attr("class","node")
  .call(d3.drag()
    .on("start",(e,d)=>{{ if(!e.active) sim.alphaTarget(.3).restart(); d.fx=d.x; d.fy=d.y; }})
    .on("drag", (e,d)=>{{ d.fx=e.x; d.fy=e.y; }})
    .on("end",  (e,d)=>{{ if(!e.active) sim.alphaTarget(0); d.fx=null; d.fy=null; }}));
node.append("circle").attr("r",d=>radMap[d.type]||5).attr("fill",d=>colorMap[d.type]||"#8b949e").attr("stroke",d=>colorMap[d.type]||"#8b949e");
node.append("text").attr("dy",d=>(radMap[d.type]||5)+12).attr("text-anchor","middle")
  .text(d=>d.label.length>20?d.label.slice(0,18)+"…":d.label);
const tooltip=document.getElementById("tooltip"),ttT=document.getElementById("tt-title"),ttS=document.getElementById("tt-sub");
node.on("mouseover",(e,d)=>{{
  tooltip.style.display="block";
  ttT.textContent=d.full_path||d.id;
  const c=graphData.links.filter(l=>l.source.id===d.id||l.target.id===d.id).length;
  ttS.textContent=`Type: ${{d.type}} · ${{c}} connection${{c!==1?"s":""}}`;
}}).on("mousemove",e=>{{
  tooltip.style.left=(e.pageX+12)+"px"; tooltip.style.top=(e.pageY-30)+"px";
}}).on("mouseout",()=>{{ tooltip.style.display="none"; }});
node.on("click",(e,d)=>{{
  e.stopPropagation();
  const ids=new Set([d.id]);
  graphData.links.forEach(l=>{{
    const s=l.source.id||l.source, t=l.target.id||l.target;
    if(s===d.id) ids.add(t); if(t===d.id) ids.add(s);
  }});
  node.classed("dimmed",n=>!ids.has(n.id)).classed("highlighted",n=>ids.has(n.id));
  link.classed("highlighted",l=>{{
    const s=l.source.id||l.source, t=l.target.id||l.target;
    return s===d.id||t===d.id;
  }});
}});
svg.on("click",()=>{{ node.classed("dimmed",false).classed("highlighted",false); link.classed("highlighted",false); }});
document.getElementById("search-box").addEventListener("input",function(){{
  const q=this.value.toLowerCase().trim();
  if(!q){{ node.classed("dimmed",false).classed("highlighted",false); return; }}
  const m=new Set(graphData.nodes.filter(n=>n.id.toLowerCase().includes(q)||n.label.toLowerCase().includes(q)).map(n=>n.id));
  node.classed("dimmed",d=>!m.has(d.id)).classed("highlighted",d=>m.has(d.id));
}});
sim.on("tick",()=>{{
  link.attr("x1",d=>d.source.x).attr("y1",d=>d.source.y).attr("x2",d=>d.target.x).attr("y2",d=>d.target.y);
  node.attr("transform",d=>`translate(${{d.x}},${{d.y}})`);
}});
</script></body></html>"""

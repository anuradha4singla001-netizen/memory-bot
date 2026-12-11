"""
processing/graph_builder.py
---------------------------
Builds a knowledge graph: WHO touched WHAT and WHEN.

Nodes = engineers, files, PRs, Jira tickets
Edges = "modified", "opened", "reported"

Lets us answer: "Who knows this file best?"
"""

import json
import networkx as nx


def build_knowledge_graph(documents: list[dict]) -> nx.DiGraph:
    G = nx.DiGraph()

    for doc in documents:
        dtype  = doc.get("type", "")
        author = doc.get("author", "unknown")

        if dtype == "commit":
            G.add_node(author, type="author")
            for file_path in doc.get("files", []):
                if not file_path:
                    continue
                G.add_node(file_path, type="file")
                if G.has_edge(author, file_path):
                    G[author][file_path]["count"] = G[author][file_path].get("count", 1) + 1
                else:
                    G.add_edge(author, file_path,
                               relation="modified",
                               date=doc.get("date", ""),
                               commit_msg=doc.get("message", "")[:100],
                               count=1)

        elif dtype == "pr":
            pr_id = f"PR#{doc.get('id','')}"
            G.add_node(author, type="author")
            G.add_node(pr_id, type="pr", title=doc.get("title", ""))
            G.add_edge(author, pr_id, relation="opened", date=doc.get("date", ""))

        elif dtype == "jira_ticket":
            ticket_id = doc.get("id", "TICKET")
            G.add_node(author, type="author")
            G.add_node(ticket_id, type="jira_ticket", title=doc.get("title", ""))
            G.add_edge(author, ticket_id, relation="reported", date=doc.get("date", ""))

    return G


def get_file_experts(G: nx.DiGraph, filename: str) -> list[tuple]:
    """Returns list of (engineer_name, touch_count) sorted by most touches."""
    experts = []
    for node, data in G.nodes(data=True):
        if data.get("type") == "author" and G.has_edge(node, filename):
            count = G[node][filename].get("count", 1)
            experts.append((node, count))
    return sorted(experts, key=lambda x: x[1], reverse=True)


def save_graph(G: nx.DiGraph, path: str = "graph.json"):
    with open(path, "w") as f:
        json.dump(nx.node_link_data(G), f)


def load_graph(path: str = "graph.json") -> nx.DiGraph:
    with open(path) as f:
        return nx.node_link_graph(json.load(f))

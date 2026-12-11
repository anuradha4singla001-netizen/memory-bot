"""
ingestion/jira_ingester.py
--------------------------
Pulls tickets and comments from Jira.

What it gives us:
- Every ticket: title, description, status, priority
- Every comment engineers left on each ticket

GitHub tells us WHAT changed in code.
Jira tells us WHY — the business reason behind the change.
"""

import requests
from requests.auth import HTTPBasicAuth


def ingest_jira(
    jira_url: str,
    email: str,
    api_token: str,
    project_key: str,
    max_issues: int = 300
) -> list[dict]:
    """
    Fetches Jira tickets and comments.

    Args:
        jira_url:    e.g. "https://yourcompany.atlassian.net"
        email:       your Jira login email
        api_token:   from id.atlassian.com → Security → API tokens
        project_key: e.g. "ENG" or "BACKEND"
        max_issues:  max tickets to fetch
    """
    auth = HTTPBasicAuth(email, api_token)
    headers = {"Accept": "application/json"}
    documents = []
    start = 0
    batch_size = 50

    print(f"Fetching Jira issues for project {project_key}...")

    while start < max_issues:
        response = requests.get(
            f"{jira_url}/rest/api/3/search",
            headers=headers,
            auth=auth,
            params={
                "jql": f"project = {project_key} ORDER BY created DESC",
                "startAt": start,
                "maxResults": batch_size,
                "fields": "summary,description,status,assignee,reporter,created,comment,issuetype,priority"
            }
        )

        if response.status_code != 200:
            print(f"Jira error {response.status_code}: {response.text[:200]}")
            break

        issues = response.json().get("issues", [])
        if not issues:
            break

        for issue in issues:
            fields = issue["fields"]
            description = _extract_text(fields.get("description") or {})
            comments_raw = fields.get("comment", {}).get("comments", [])
            comments = " | ".join([
                f"{c.get('author',{}).get('displayName','?')}: {_extract_text(c.get('body',{}))}"
                for c in comments_raw[:8]
            ])

            assignee = (fields.get("assignee") or {}).get("displayName", "Unassigned")
            reporter = (fields.get("reporter") or {}).get("displayName", "Unknown")
            status   = fields.get("status", {}).get("name", "Unknown")
            priority = fields.get("priority", {}).get("name", "Medium")
            itype    = fields.get("issuetype", {}).get("name", "Task")

            documents.append({
                "type":   "jira_ticket",
                "id":     issue["key"],
                "author": reporter,
                "date":   fields.get("created", "")[:10],
                "title":  fields.get("summary", ""),
                "content": (
                    f"JIRA {itype.upper()} [{issue['key']}] - {priority} priority - {status}\n"
                    f"Title: {fields.get('summary','')}\n"
                    f"Reporter: {reporter} | Assignee: {assignee}\n"
                    f"Date: {fields.get('created','')[:10]}\n\n"
                    f"Description:\n{description}\n\n"
                    f"Comments:\n{comments or 'None'}"
                )
            })

        start += batch_size
        print(f"  Fetched {min(start, max_issues)} issues...")

    print(f"Jira ingestion complete: {len(documents)} tickets")
    return documents


def _extract_text(node: dict) -> str:
    """Recursively pulls plain text out of Jira's nested JSON format."""
    if not node or not isinstance(node, dict):
        return ""
    if node.get("type") == "text":
        return node.get("text", "")
    children = node.get("content", [])
    parts = [_extract_text(c) for c in children]
    sep = "\n" if node.get("type") == "paragraph" else " "
    return sep.join(filter(None, parts))

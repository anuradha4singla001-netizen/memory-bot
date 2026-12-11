"""
ingestion/github_ingester.py
----------------------------
Reads a GitHub repo's commit and PR history.

What it collects:
- Every commit: who changed what file, when, and the commit message
- Every PR: title, description, and review comments

This answers WHAT changed and by WHO.
Jira answers WHY it was requested.
"""

"""
ingestion/github_ingester.py
----------------------------
Reads a GitHub repo's commit and PR history.
"""

from github import Github


def ingest_repo(repo_name: str, token: str, max_commits: int = 300, max_prs: int = 150) -> list[dict]:
    g = Github(token)
    repo = g.get_repo(repo_name)
    documents = []

    # ── Commits ──────────────────────────────────────────────────────────
    print(f"Fetching commits from {repo_name}...")
    for commit in repo.get_commits()[:max_commits]:
        try:
            changed_files = [f.filename for f in commit.files[:10]]
            documents.append({
                "type":    "commit",
                "id":      commit.sha[:8],
                "author":  commit.commit.author.name,
                "date":    str(commit.commit.author.date)[:10],
                "message": commit.commit.message,
                "files":   changed_files,
                "content": (
                    f"COMMIT {commit.sha[:8]} by {commit.commit.author.name} "
                    f"on {str(commit.commit.author.date)[:10]}:\n"
                    f"{commit.commit.message}\n"
                    f"Files changed: {', '.join(changed_files)}"
                )
            })
        except Exception as e:
            print(f"  Skipping commit: {e}")
            continue

    print(f"  Got {len(documents)} commits")

    # ── Pull Requests ─────────────────────────────────────────────────────
    # Use a plain iterator instead of slicing to avoid IndexError
    # on repos that have fewer PRs than max_prs
    print("Fetching pull requests...")
    pr_count = 0
    try:
        for pr in repo.get_pulls(state="closed"):
            if pr_count >= max_prs:
                break
            try:
                comments = " | ".join([c.body for c in pr.get_comments()][:5])
                documents.append({
                    "type":   "pr",
                    "id":     str(pr.number),
                    "author": pr.user.login,
                    "date":   str(pr.created_at)[:10],
                    "title":  pr.title,
                    "content": (
                        f"PULL REQUEST #{pr.number}: '{pr.title}'\n"
                        f"Author: {pr.user.login} | Date: {str(pr.created_at)[:10]}\n"
                        f"Description: {pr.body or 'No description'}\n"
                        f"Review comments: {comments or 'None'}"
                    )
                })
                pr_count += 1
            except Exception as e:
                print(f"  Skipping PR: {e}")
                continue
    except Exception as e:
        print(f"  Could not fetch PRs (repo may have none): {e}")

    print(f"  Got {pr_count} PRs. Total: {len(documents)} documents")
    return documents
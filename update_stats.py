import os
import re
import requests

TOKEN = os.environ["ACCESS_TOKEN"]
USERNAME = os.environ["GITHUB_ACTOR"]
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
GRAPHQL_URL = "https://api.github.com/graphql"


def run_query(query, variables=None):
    response = requests.post(
        GRAPHQL_URL,
        json={"query": query, "variables": variables or {}},
        headers=HEADERS,
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]


def fetch_github_metrics(username):
    user_query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
          totalCount
          nodes {
            nameWithOwner
            stargazerCount
            defaultBranchRef {
              target {
                ... on Commit {
                  history(first: 100) {
                    totalCount
                    nodes {
                      additions
                      deletions
                      author { user { login } }
                    }
                  }
                }
              }
            }
          }
        }
      }
    }
    """
    result = run_query(user_query, {"login": username})["user"]
    followers = result["followers"]["totalCount"]
    repos = result["repositories"]["totalCount"]

    stars = 0
    commits = 0
    additions = 0
    deletions = 0

    for repo in result["repositories"]["nodes"]:
        stars += repo["stargazerCount"]
        branch = repo.get("defaultBranchRef")
        if not branch or not branch.get("target"):
            continue
        history = branch["target"]["history"]
        commits += history["totalCount"]
        for commit in history["nodes"]:
            author = (commit.get("author") or {}).get("user") or {}
            if author.get("login") == username:
                additions += commit.get("additions", 0)
                deletions += commit.get("deletions", 0)

    return {
        "repos": f"{repos:,}",
        "stars": f"{stars:,}",
        "commits": f"{commits:,}",
        "followers": f"{followers:,}",
        "loc": f"{additions - deletions:,}",
        "loc_add": f"{additions:,}++",
        "loc_del": f"{deletions:,}--",
    }


def pad_dots(value_str, total_width):
    dot_count = max(2, total_width - len(value_str))
    return " " + ("." * dot_count) + " "


def update_svg_file(filepath, stats):
    if not os.path.exists(filepath):
        return
    with open(filepath, "r", encoding="utf-8") as f:
        svg = f.read()

    replacements = {
        "repo_data": stats["repos"],
        "repo_dots": pad_dots(stats["repos"], 8),
        "star_data": stats["stars"],
        "star_dots": pad_dots(stats["stars"], 18),
        "commit_data": stats["commits"],
        "commit_dots": pad_dots(stats["commits"], 6),
        "follower_data": stats["followers"],
        "follower_dots": pad_dots(stats["followers"], 14),
        "loc_data": stats["loc"],
        "loc_dots": pad_dots(stats["loc"], 10),
        "loc_add": stats["loc_add"],
        "loc_del": stats["loc_del"],
    }

    for element_id, new_val in replacements.items():
        pattern = rf'(<tspan id="{element_id}"[^>]*>)(.*?)(</tspan>)'
        svg = re.sub(pattern, rf"\g<1>{new_val}\g<3>", svg)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    metrics = fetch_github_metrics(USERNAME)
    update_svg_file("dark_mode.svg", metrics)
    update_svg_file("light_mode.svg", metrics)

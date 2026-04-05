from collections import defaultdict, deque
from itertools import combinations
from typing import Any


def _add_edge(graph: dict[int, dict[int, int]], left: int, right: int, weight: int = 1) -> None:
    if left == right:
        return
    graph[left][right] = graph[left].get(right, 0) + weight
    graph[right][left] = graph[right].get(left, 0) + weight


def build_user_interaction_graph(posts: list[Any], users: list[Any]) -> dict[int, dict[int, int]]:
    graph: dict[int, dict[int, int]] = defaultdict(dict)

    for user in users:
        graph[user.id] = graph.get(user.id, {})

    for post in posts:
        author_id = post.user_id
        unique_commenters = sorted({comment.user_id for comment in post.comments})

        for comment in post.comments:
            _add_edge(graph, author_id, comment.user_id, 1)

        for left, right in combinations(unique_commenters, 2):
            _add_edge(graph, left, right, 1)

    return {node: neighbors for node, neighbors in graph.items()}


def adjacency_by_username(
    graph: dict[int, dict[int, int]],
    users_by_id: dict[int, Any],
) -> dict[str, list[dict[str, Any]]]:
    adjacency: dict[str, list[dict[str, Any]]] = {}

    for user_id, neighbors in graph.items():
        user = users_by_id.get(user_id)
        if user is None:
            continue

        neighbor_rows = []
        for neighbor_id, weight in neighbors.items():
            neighbor_user = users_by_id.get(neighbor_id)
            if neighbor_user is None:
                continue
            neighbor_rows.append({"neighbor": neighbor_user.username, "weight": weight})

        adjacency[user.username] = sorted(neighbor_rows, key=lambda row: (-row["weight"], row["neighbor"]))

    return adjacency


def bfs_order(graph: dict[int, dict[int, int]], start_node: int) -> list[int]:
    if start_node not in graph:
        return []

    visited = {start_node}
    queue = deque([start_node])
    order: list[int] = []

    while queue:
        node = queue.popleft()
        order.append(node)

        for neighbor in sorted(graph[node].keys()):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)

    return order


def build_post_comment_forest(posts: list[Any], users_by_id: dict[int, Any]) -> list[dict[str, Any]]:
    forest: list[dict[str, Any]] = []

    for post in posts:
        author_name = users_by_id.get(post.user_id).username if users_by_id.get(post.user_id) else "unknown"
        root_label = f"Post#{post.id} by @{author_name}"

        children = []
        for comment in post.comments:
            commenter_name = users_by_id.get(comment.user_id).username if users_by_id.get(comment.user_id) else "unknown"
            preview = comment.content if len(comment.content) <= 80 else f"{comment.content[:77]}..."
            children.append(
                {
                    "label": f"Comment#{comment.id} by @{commenter_name}",
                    "content": preview,
                }
            )

        forest.append(
            {
                "label": root_label,
                "caption": post.caption,
                "children": children,
            }
        )

    return forest


def dfs_tree_labels(forest: list[dict[str, Any]]) -> list[str]:
    traversal: list[str] = []

    for root in forest:
        traversal.append(root["label"])
        for child in root.get("children", []):
            traversal.append(f"  -> {child['label']}")

    return traversal


def recommend_users(
    graph: dict[int, dict[int, int]],
    current_user_id: int,
    users_by_id: dict[int, Any],
    limit: int = 5,
) -> list[dict[str, Any]]:
    if current_user_id not in graph:
        return []

    direct_neighbors = set(graph[current_user_id].keys())
    candidate_scores: dict[int, int] = defaultdict(int)
    used_fallback = False

    for neighbor in direct_neighbors:
        for candidate, edge_weight in graph.get(neighbor, {}).items():
            if candidate == current_user_id or candidate in direct_neighbors:
                continue
            candidate_scores[candidate] += edge_weight

    if not candidate_scores:
        used_fallback = True
        for candidate, edges in graph.items():
            if candidate == current_user_id or candidate in direct_neighbors:
                continue
            candidate_scores[candidate] = sum(edges.values())

    ranked_candidates = sorted(candidate_scores.items(), key=lambda item: (-item[1], item[0]))[:limit]

    recommendations = []
    for candidate_id, score in ranked_candidates:
        user = users_by_id.get(candidate_id)
        if user is None:
            continue
        recommendations.append(
            {
                "user_id": user.id,
                "username": user.username,
                "score": score,
                "reason": "global-activity" if used_fallback else "friends-of-friends",
            }
        )

    return recommendations


def recommend_posts(posts: list[Any], recommended_user_ids: list[int], limit: int = 5) -> list[Any]:
    filtered_posts = [post for post in posts if post.user_id in set(recommended_user_ids)]
    filtered_posts.sort(key=lambda post: post.created_at, reverse=True)
    return filtered_posts[:limit]

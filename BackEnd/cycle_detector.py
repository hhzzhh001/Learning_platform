# -*- coding: utf-8 -*-
"""
cycle_detector.py — 先修关系逻辑循环检测
使用 DFS 三色标记法检测有向图中的环

Graph 方向: prereq → course (先修课 → 后修课)
环例: A 要求先修 B, B 要求先修 A → 死循环
"""

# 颜色常量
WHITE = 0   # 未访问
GRAY = 1    # 正在访问（在递归栈中）
BLACK = 2   # 已完成访问


def detect_cycles(course_names, existing_edges, new_edges):
    """
    检测加入新边后是否形成环

    参数:
        course_names: list[str] 所有课程名称
        existing_edges: list[tuple] [(先修课, 后修课), ...]  即 prerequisite → course
        new_edges: list[tuple]  [(先修课, 后修课), ...]  待添加的边

    返回:
        dict: {
            "has_cycle": bool,
            "cycles": [[课程1, 课程2, ...], ...],   # 发现的环
            "safe_edges": [(先修课, 后修课), ...],   # 安全可添加的边
            "blocked_edges": [(先修课, 后修课), ...]  # 会造成环的边
        }
    """
    # 合并所有边
    all_edges = set(existing_edges + new_edges)

    # 构建邻接表: prereq → [courses that depend on it]
    # 边方向: 先修课 → 后修课
    adj = {}
    all_nodes = set(course_names)
    for pre, post in all_edges:
        all_nodes.add(pre)
        all_nodes.add(post)
        if pre not in adj:
            adj[pre] = []
        adj[pre].append(post)
        # 确保所有节点都在 adj 中
        if post not in adj:
            adj[post] = []

    # DFS 三色标记环检测
    color = {node: WHITE for node in all_nodes}
    parent = {}  # 用于回溯环路径

    all_cycles = []  # 存储所有发现的环

    def dfs(node):
        color[node] = GRAY
        for neighbor in adj.get(node, []):
            if color[neighbor] == GRAY:
                # 发现后向边 → 环！
                cycle = _reconstruct_cycle(node, neighbor, parent)
                all_cycles.append(cycle)
            elif color[neighbor] == WHITE:
                parent[neighbor] = node
                dfs(neighbor)
        color[node] = BLACK

    for node in all_nodes:
        if color[node] == WHITE:
            dfs(node)

    # 判断哪些新边是安全的
    safe_edges = []
    blocked_edges = []

    if all_cycles:
        # 有环 → 逐条检查新边
        for edge in new_edges:
            pre, post = edge
            # 检查: 如果只有 existing_edges + 这条边，是否成环
            test_edges = set(existing_edges)
            test_edges.add(edge)
            if _has_cycle_with_edges(all_nodes | {pre, post}, test_edges):
                blocked_edges.append(edge)
            else:
                safe_edges.append(edge)
    else:
        safe_edges = list(new_edges)

    return {
        "has_cycle": len(all_cycles) > 0,
        "cycles": all_cycles,
        "safe_edges": safe_edges,
        "blocked_edges": blocked_edges
    }


def _reconstruct_cycle(start, end, parent):
    """从 DFS 父节点链重建环路径"""
    cycle = [end, start]
    current = start
    while current != end and current in parent:
        current = parent[current]
        cycle.append(current)
    cycle.reverse()
    return cycle


def _has_cycle_with_edges(nodes, edges):
    """检查给定节点和边集合是否包含环"""
    adj = {}
    for node in nodes:
        adj[node] = []
    for pre, post in edges:
        adj.setdefault(pre, []).append(post)
        adj.setdefault(post, [])

    color = {node: WHITE for node in nodes}

    def dfs(node):
        color[node] = GRAY
        for neighbor in adj.get(node, []):
            if color[neighbor] == GRAY:
                return True  # 发现环
            if color[neighbor] == WHITE:
                if dfs(neighbor):
                    return True
        color[node] = BLACK
        return False

    for node in nodes:
        if color[node] == WHITE:
            if dfs(node):
                return True
    return False


if __name__ == '__main__':
    # 自测
    courses = ["A", "B", "C", "D"]
    existing = [("A", "B"), ("B", "C"), ("A", "D")]
    new_safe = [("C", "D")]
    new_cycle = [("C", "A")]  # A→B→C→A 成环

    print("=== 安全边测试 ===")
    r1 = detect_cycles(courses, existing, new_safe)
    print(f"has_cycle: {r1['has_cycle']}")
    print(f"safe: {r1['safe_edges']}")
    print(f"blocked: {r1['blocked_edges']}")

    print("\n=== 环路边测试 ===")
    r2 = detect_cycles(courses, existing, new_cycle)
    print(f"has_cycle: {r2['has_cycle']}")
    print(f"cycles: {r2['cycles']}")
    print(f"safe: {r2['safe_edges']}")
    print(f"blocked: {r2['blocked_edges']}")

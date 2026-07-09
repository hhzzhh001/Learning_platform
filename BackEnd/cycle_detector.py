# -*- coding: utf-8 -*-
"""
cycle_detector.py — 先修关系逻辑循环检测
使用 DFS 三色标记法检测有向图中的环

Graph 方向约定:
  - 边方向: prereq → course（先修课 → 后修课）
  - 环例: A 要求先修 B，B 要求先修 A → 死循环，无法形成有效学习路径

算法: 经典 DFS 三色标记 (WHITE / GRAY / BLACK)
  - 遇到 GRAY 节点 = 发现后向边 = 环
  - 用 parent 链回溯，重构环路径
  - 支持新增边的逐条安全性检查
"""

from collections import deque

# 颜色常量
WHITE = 0   # 未访问
GRAY = 1    # 正在访问（在递归栈中）
BLACK = 2   # 已完成访问


def detect_cycles(course_names, existing_edges, new_edges):
    """
    检测加入新边后是否会形成环

    参数:
        course_names:   list[str]  所有已知课程名称
        existing_edges: list[tuple] [(先修课, 后修课), ...]  即 prerequisite → course
        new_edges:      list[tuple] [(先修课, 后修课), ...]  待添加的边

    返回:
        dict: {
            "has_cycle":       bool,
            "cycles":          [[课程1, 课程2, ...], ...],
            "safe_edges":      [(先修课, 后修课), ...],
            "blocked_edges":   [(先修课, 后修课), ...]
        }
    """
    # ── 输入校验 ──────────────────────────────────────────────────
    if not isinstance(course_names, list):
        course_names = list(course_names) if course_names else []

    # ── 合并所有边 ──────────────────────────────────────────────────
    all_edges = list(existing_edges) + list(new_edges)

    # 构建邻接表: prereq → [courses that depend on it]
    adj = {}
    all_nodes = set(course_names)
    for pre, post in all_edges:
        all_nodes.add(pre)
        all_nodes.add(post)

    # 确保所有节点都在邻接表中有条目
    for node in all_nodes:
        if node not in adj:
            adj[node] = []

    for pre, post in all_edges:
        adj[pre].append(post)

    # ── DFS 三色环检测（迭代栈模式，避免大数据递归溢出）──────────
    color = {node: WHITE for node in all_nodes}
    parent = {}         # node → 其在 DFS 树上的父节点
    dfs_path = []       # 当前递归栈中的节点路径（仅用于环重构）
    all_cycles = []

    def find_cycles_from(start_node):
        """从 start_node 开始做迭代 DFS，检测所有可达环"""
        stack = [(start_node, 0)]  # (node, neighbor_index)
        color[start_node] = GRAY
        dfs_path.append(start_node)

        while stack:
            node, idx = stack[-1]

            if idx < len(adj.get(node, [])):
                # 还有邻居未访问
                neighbor = adj[node][idx]
                stack[-1] = (node, idx + 1)  # 推进索引

                if color[neighbor] == GRAY:
                    # 发现后向边 → 环！
                    cycle = _reconstruct_cycle_from_path(
                        neighbor, node, dfs_path
                    )
                    all_cycles.append(cycle)
                elif color[neighbor] == WHITE:
                    # 进入新节点
                    color[neighbor] = GRAY
                    parent[neighbor] = node
                    dfs_path.append(neighbor)
                    stack.append((neighbor, 0))
                # color == BLACK: 已完成的节点，跳过
            else:
                # 所有邻居已访问完
                stack.pop()
                color[node] = BLACK
                dfs_path.pop()

    for node in all_nodes:
        if color[node] == WHITE:
            find_cycles_from(node)

    # ── 判断新边安全性 ────────────────────────────────────────────
    safe_edges = []
    blocked_edges = []

    if all_cycles:
        # 有环 → 逐条检查新边：只加入 existing + 这一条边是否成环
        for edge in new_edges:
            pre, post = edge
            test_edges = list(existing_edges) + [edge]
            if _has_cycle_with_edges(all_nodes | {pre, post}, test_edges):
                blocked_edges.append(edge)
            else:
                safe_edges.append(edge)
    else:
        # 无环 → 所有新边都是安全的
        safe_edges = list(new_edges)

    return {
        "has_cycle": len(all_cycles) > 0,
        "cycles": all_cycles,
        "safe_edges": safe_edges,
        "blocked_edges": blocked_edges,
    }


def _reconstruct_cycle_from_path(cycle_start, cycle_end, dfs_path):
    """
    从当前 DFS 路径中提取环

    当从 cycle_end 发现后向边指向 cycle_start 时，
    cycle_start 一定在 dfs_path 中（因为它的 color 是 GRAY）

    参数:
        cycle_start: 后向边的目标（环的起点和终点）
        cycle_end:   后向边的起点（当前节点）
        dfs_path:    当前 DFS 栈中的节点列表（从根到 cycle_end）

    返回:
        [cycle_start, ..., cycle_end, cycle_start]  环的完整节点序列
    """
    cycle = []

    # 从 dfs_path 中找到 cycle_start 的位置
    try:
        start_idx = dfs_path.index(cycle_start)
    except ValueError:
        # 异常情况：cycle_start 不在 dfs_path 中（不应发生）
        # 退化为简单的 [cycle_start, cycle_end, cycle_start]
        return [cycle_start, cycle_end, cycle_start]

    # 提取 cycle_start 到 cycle_end 之间的路径
    cycle = list(dfs_path[start_idx:])  # [cycle_start, ..., cycle_end]
    cycle.append(cycle_start)           # 闭合环

    return cycle


# ── 辅助函数 ──────────────────────────────────────────────────────────

def _has_cycle_with_edges(nodes, edges):
    """
    检查给定节点和边集合是否包含环（迭代 DFS）

    参数:
        nodes: set/iterable  所有节点
        edges: list[tuple]   边列表 [(prereq, course), ...]

    返回:
        bool  True = 有环
    """
    # 构建邻接表
    adj = {}
    for node in nodes:
        adj[node] = []

    for pre, post in edges:
        if pre not in adj:
            adj[pre] = []
        if post not in adj:
            adj[post] = []
        adj[pre].append(post)

    color = {node: WHITE for node in adj}

    for node in adj:
        if color[node] == WHITE:
            if _dfs_has_cycle_iterative(node, adj, color):
                return True
    return False


def _dfs_has_cycle_iterative(start_node, adj, color):
    """
    单节点迭代 DFS 环检测（不使用递归，避免栈溢出）
    """
    stack = [(start_node, 0)]
    color[start_node] = GRAY

    while stack:
        node, idx = stack[-1]

        if idx < len(adj.get(node, [])):
            neighbor = adj[node][idx]
            stack[-1] = (node, idx + 1)

            if color.get(neighbor) == GRAY:
                return True  # 发现后向边 → 有环
            if color.get(neighbor) == WHITE:
                color[neighbor] = GRAY
                stack.append((neighbor, 0))
        else:
            stack.pop()
            color[node] = BLACK

    return False


# ── 自测 ──────────────────────────────────────────────────────────────

if __name__ == '__main__':
    # 测试 1: 安全边
    courses = ["A", "B", "C", "D"]
    existing = [("A", "B"), ("B", "C"), ("A", "D")]
    new_safe = [("C", "D")]      # C → D: A→B→C 和 A→D，没有逆向边，安全
    new_cycle = [("C", "A")]     # C → A: 与 A→B→C 形成 A→B→C→A 环

    print("=== 安全边测试 ===")
    r1 = detect_cycles(courses, existing, new_safe)
    print(f"has_cycle: {r1['has_cycle']}")
    print(f"safe:      {r1['safe_edges']}")
    print(f"blocked:   {r1['blocked_edges']}")

    print("\n=== 环路边测试 ===")
    r2 = detect_cycles(courses, existing, new_cycle)
    print(f"has_cycle: {r2['has_cycle']}")
    print(f"cycles:    {r2['cycles']}")
    print(f"safe:      {r2['safe_edges']}")
    print(f"blocked:   {r2['blocked_edges']}")

    # 测试 2: 复杂环
    print("\n=== 复杂环测试 ===")
    # A → B → C → D → E → B  (B-C-D-E-B 成环)
    courses2 = ["A", "B", "C", "D", "E"]
    existing2 = [("A", "B"), ("B", "C"), ("C", "D"), ("D", "E")]
    new_cycle2 = [("E", "B")]
    r3 = detect_cycles(courses2, existing2, new_cycle2)
    print(f"has_cycle: {r3['has_cycle']}")
    print(f"cycles:    {r3['cycles']}")
    print(f"blocked:   {r3['blocked_edges']}")

    # 测试 3: 空输入
    print("\n=== 空输入测试 ===")
    r4 = detect_cycles([], [], [])
    print(f"has_cycle: {r4['has_cycle']}")
    print(f"cycles:    {r4['cycles']}")

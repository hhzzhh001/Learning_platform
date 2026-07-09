# -*- coding: utf-8 -*-
"""
path_planner.py — 基于图拓扑排序的自适应智能学习路径规划
利用 Neo4j [:StartWith] 先修关系构建 DAG，拓扑排序 + 关键路径

Graph 方向约定：
  - Neo4j 存储: (course)-[:StartWith]->(prereq)  → 课程"以…为先修"
  - 算法内部邻接表: adj[course] = [prereq_list]    → 课程依赖的先修课
  - rev_adj[prereq] = [dependent_list]            → 先修课被哪些课程依赖

算法流程:
  1. DAG 构建（Neo4j → 邻接表）
  2. 传递闭包 BFS（找到目标课程所有需要的先修课）
  3. 拓扑分层 Kahn（将所需课程按学期分层）
  4. 关键路径回溯（最长先修链 = 最短毕业时间）
"""

from collections import deque
from neo4j import Neo4j


class PathPlanner:
    """学习路径规划器 —— 基于拓扑排序的 DAG 学习路径规划"""

    def __init__(self, neo4j_instance=None):
        """
        参数:
            neo4j_instance: Neo4j 数据库实例，为 None 时延迟连接
        """
        self._neo4j = neo4j_instance
        # 缓存
        self._adj = None        # {course_name: [prereq_names]}
        self._rev_adj = None    # {course_name: [dependent_names]}
        self._all_courses = None
        self._entry_courses = None  # 全局入口课程（无先修课的课程）

    # ── 数据访问 ──────────────────────────────────────────────────────

    @property
    def neo4j(self):
        """延迟获取 Neo4j 实例"""
        if self._neo4j is None:
            self._neo4j = Neo4j()
        return self._neo4j

    def _build_dag(self):
        """
        从 Neo4j 构建完整 DAG 邻接表（带缓存）

        返回:
            adj:      {course_name: [direct_prereq_names]}
            rev_adj:  {course_name: [dependent_names]}
        """
        if self._adj is not None:
            return self._adj, self._rev_adj, self._all_courses

        adj = {}
        rev_adj = {}

        # 使用 OPTIONAL MATCH 确保没有先修课的课程也会被查询出来
        query = (
            "MATCH (c:Course) "
            "OPTIONAL MATCH (c)-[:StartWith]->(pre:Course) "
            "RETURN c.name AS course, collect(pre.name) AS prerequisites"
        )
        result = self.neo4j.graph.run(query).data()

        for row in result:
            course = row['course']
            # collect() 在没有匹配时返回列表包含 null，需要过滤
            prereqs = [p for p in row['prerequisites'] if p is not None]

            # 确保所有节点都在 adj 中
            if course not in adj:
                adj[course] = []
            adj[course] = prereqs

            if course not in rev_adj:
                rev_adj[course] = []

            for pre in prereqs:
                if pre not in rev_adj:
                    rev_adj[pre] = []
                rev_adj[pre].append(course)
                # 确保先修课也在邻接表中
                if pre not in adj:
                    adj[pre] = []

        self._adj = adj
        self._rev_adj = rev_adj
        self._all_courses = list(adj.keys())
        self._entry_courses = [c for c, prereqs in adj.items() if len(prereqs) == 0]
        return adj, rev_adj, self._all_courses

    def clear_cache(self):
        """
        清除所有缓存，强制下次访问重新从 Neo4j 加载数据。
        在 syllabus/import 后调用，确保路径规划使用最新数据。
        """
        self._adj = None
        self._rev_adj = None
        self._all_courses = None
        self._entry_courses = None

    # ── 基础查询 ──────────────────────────────────────────────────────

    def get_all_courses(self):
        """获取所有课程名称列表（按名称排序）"""
        _, _, courses = self._build_dag()
        return sorted(courses)

    def get_entry_courses(self):
        """获取所有无先修课的入口课程（全局）"""
        self._build_dag()
        return sorted(self._entry_courses)

    # ── 核心算法 ──────────────────────────────────────────────────────

    def get_all_prerequisites(self, target_course):
        """
        获取目标课程的所有先修课程（传递闭包）
        使用 BFS 从目标课程反向遍历 [:StartWith] 关系

        参数:
            target_course: 目标课程名称

        返回:
            set of course_name  —— 不含目标课程本身
            如果课程不存在返回空 set
        """
        adj, _, _ = self._build_dag()
        if target_course not in adj:
            return set()

        visited = set()
        queue = deque([target_course])
        visited.add(target_course)

        while queue:
            current = queue.popleft()
            for pre in adj.get(current, []):
                if pre not in visited:
                    visited.add(pre)
                    queue.append(pre)

        visited.discard(target_course)
        return visited

    def topological_levels(self, course_set):
        """
        对给定课程集合进行拓扑分层（Kahn 算法）

        层级语义：
          - Level 0 = 在 course_set 内没有未满足先修课的课程（可最先修读）
          - Level N = 其最长先修链包含 N 门前置课程

        图方向: prereq → dependent（先修课 → 后修课）
                adj[course] = [prereqs] 表示 course 依赖这些先修课
                in_degree[course] = course 在 course_set 内尚未满足的先修课数

        参数:
            course_set: set/iterable of course names

        返回:
            levels:     [[level_0_courses], [level_1_courses], ...]
            level_map:  {course_name: level_index}
            orphans:    [courses not reachable due to cycles]  正常情况应为空
        """
        adj, rev_adj, _ = self._build_dag()

        # 构建子图（仅保留 course_set 内的依赖关系）
        sub_adj = {}       # course -> [prereqs in course_set]
        dependents = {}    # prereq -> [courses in course_set that depend on it]
        in_degree = {}     # course -> unsatisfied prereq count within course_set

        for course in course_set:
            sub_adj[course] = [pre for pre in adj.get(course, []) if pre in course_set]
            in_degree[course] = len(sub_adj[course])

        # 利用缓存的 rev_adj 加速：只处理 course_set 内的被依赖关系
        for course in course_set:
            for dependent in rev_adj.get(course, []):
                if dependent in course_set:
                    if course not in dependents:
                        dependents[course] = []
                    dependents[course].append(dependent)

        # 拓扑排序分层
        levels = []
        level_map = {}

        # 第 0 层：在 course_set 内没有先修课的课程
        queue = deque()
        for course in course_set:
            if in_degree.get(course, 0) == 0:
                queue.append(course)

        while queue:
            level_size = len(queue)
            current_level = []
            for _ in range(level_size):
                course = queue.popleft()
                current_level.append(course)
                level_map[course] = len(levels)

                for dependent in dependents.get(course, []):
                    in_degree[dependent] -= 1
                    if in_degree[dependent] == 0:
                        queue.append(dependent)

            levels.append(sorted(current_level))

        # 检测未能拓扑排序的节点（通常表示子图中存在环，正常不应出现）
        orphans = [c for c in course_set if c not in level_map]

        return levels, level_map, orphans

    def find_critical_path(self, target_course, all_prereqs=None):
        """
        找到到达目标课程的「关键路径」（最长先修链）

        算法：从目标课程反向贪心回溯，每次选择层级最深（level 最大）
        的先修课。Kahn 分层保证此贪心策略能得到最长路径。

        参数:
            target_course: 目标课程名
            all_prereqs:   传递闭包结果（复用，避免重复 BFS）

        返回:
            critical_path: [entry_course, ..., target_course]  从入口到目标
            levels:        [[level_0], [level_1], ...]  完整分层计划
            has_cycle:     bool  子图中是否检测到异常环
        """
        if all_prereqs is None:
            all_prereqs = self.get_all_prerequisites(target_course)

        all_courses_set = all_prereqs | {target_course}

        levels, level_map, orphans = self.topological_levels(all_courses_set)

        if orphans:
            # 数据异常：子图中存在环，记录警告但仍尝试规划
            import logging
            logging.warning(
                f"PathPlanner: 检测到课程子图中存在无法拓扑排序的节点 "
                f"(疑似数据环): {orphans}"
            )

        if not levels:
            # 目标课程无先修课
            return [target_course], [[target_course]], bool(orphans)

        # 从目标课程回溯构建关键路径
        # 贪心策略：每次选择层级最深（level 最大）的先修课
        adj, _, _ = self._build_dag()
        critical_path = []
        visited_in_path = set()  # 防止异常数据导致的无限循环
        current = target_course

        while current is not None:
            if current in visited_in_path:
                break  # 安全阀：数据异常导致循环
            visited_in_path.add(current)
            critical_path.append(current)

            # 找到当前课程在目标子图中的所有先修课
            prereqs_in_set = [
                p for p in adj.get(current, []) if p in all_courses_set
            ]
            if not prereqs_in_set:
                break

            # 选择层级编号最大的先修课（离入口最远 = 在最长路径上）
            best_pre = None
            best_level = -1
            for p in prereqs_in_set:
                lv = level_map.get(p, -1)
                if lv > best_level:
                    best_level = lv
                    best_pre = p

            if best_pre is None or best_level < 0:
                break

            current = best_pre

        critical_path.reverse()  # 入口 → 目标
        return critical_path, levels, bool(orphans)

    # ── 规划入口 ──────────────────────────────────────────────────────

    def plan(self, target_course):
        """
        完整学习路径规划：为目标课程生成最优学习路径

        参数:
            target_course: 目标课程名称

        返回 dict:
            target:              目标课程名
            exists:              课程是否存在于知识图谱中
            critical_path:       [入口课程, ..., 目标课程] 关键路径
            critical_path_length: 关键路径包含的课程数
            semester_plan:       [{semester: N, courses: [...], count: M}, ...]
            total_semesters:     完成目标所需学期数
            total_courses_needed: 需要修读的课程总数（含目标）
            all_prerequisites:   所有先修课程列表（排序）
            entry_courses:       该规划路径的入口课程（第1学期课程）
            has_cycle:           是否检测到数据环异常（正常为 false）
        """
        adj, _, _ = self._build_dag()

        if target_course not in adj:
            return {
                'target': target_course,
                'exists': False,
                'error': f'课程「{target_course}」不存在于知识图谱中',
                'has_cycle': False,
            }

        # 1. 传递闭包：所有需要的先修课
        all_prereqs = self.get_all_prerequisites(target_course)

        # 2. 关键路径 + 拓扑分层（复用 all_prereqs）
        critical_path, levels, has_cycle = self.find_critical_path(
            target_course, all_prereqs
        )

        # 3. 构建学期计划
        semester_plan = []
        for i, level_courses in enumerate(levels):
            semester_plan.append({
                'semester': i + 1,
                'courses': level_courses,
                'count': len(level_courses),
            })

        # 4. 该路径的入口课程（第 0 层）
        entry_courses = levels[0] if levels else [target_course]

        return {
            'target': target_course,
            'exists': True,
            'critical_path': critical_path,
            'critical_path_length': len(critical_path),
            'semester_plan': semester_plan,
            'total_semesters': len(levels),
            'total_courses_needed': len(all_prereqs) + 1,
            'all_prerequisites': sorted(all_prereqs),
            'entry_courses': entry_courses,
            'has_cycle': has_cycle,
        }

    def plan_multiple(self, target_courses):
        """
        批量规划：为多个目标课程同时规划学习路径
        复用 DAG 构建和缓存，避免重复的 Neo4j 查询

        参数:
            target_courses: list of course names

        返回:
            {course_name: plan_result, ...}
        """
        results = {}
        for target in target_courses:
            results[target] = self.plan(target)
        return results

    def validate_graph(self):
        """
        验证知识图谱完整性

        返回:
            {
                'total_courses': int,
                'total_edges': int,
                'entry_courses': int,
                'max_depth': int,
                'isolated_courses': [names],    # 孤立节点（无先修、无后修）
                'has_global_cycle': bool,
                'issues': [descriptions]         # 发现的问题
            }
        """
        adj, rev_adj, _ = self._build_dag()

        total_courses = len(adj)
        total_edges = sum(len(v) for v in adj.values())
        entry_count = len(self._entry_courses)

        # 孤立节点：既无先修也无后修的课程
        isolated = [
            c for c in adj
            if len(adj[c]) == 0 and len(rev_adj.get(c, [])) == 0
        ]

        # 全局拓扑排序检测环
        all_courses_set = set(adj.keys())
        _, _, orphans = self.topological_levels(all_courses_set)

        issues = []
        if orphans:
            issues.append(f"检测到 {len(orphans)} 个课程存在循环依赖")
        if isolated:
            issues.append(f"检测到 {len(isolated)} 个孤立课程（无先修无后修）")

        # 计算最大深度
        max_depth = 0
        if not orphans:
            levels, _, _ = self.topological_levels(all_courses_set)
            max_depth = len(levels)

        return {
            'total_courses': total_courses,
            'total_edges': total_edges,
            'entry_courses': entry_count,
            'max_depth': max_depth,
            'isolated_courses': isolated,
            'has_global_cycle': len(orphans) > 0,
            'issues': issues,
        }


# ── 测试入口 ──────────────────────────────────────────────────────────

def main():
    """测试路径规划"""
    planner = PathPlanner()

    # 测试 1: 列出所有课程
    print("=== 所有课程 ===")
    courses = planner.get_all_courses()
    print(f"共 {len(courses)} 门课程")
    for c in courses[:5]:
        print(f"  - {c}")
    print("  ...")

    # 测试 2: 入口课程
    print("\n=== 入口课程（无先修课）===")
    entries = planner.get_entry_courses()
    for c in entries:
        print(f"  - {c}")

    # 测试 3: 图验证
    print("\n=== 图谱完整性检查 ===")
    report = planner.validate_graph()
    print(f"  总课程数: {report['total_courses']}")
    print(f"  总边数:   {report['total_edges']}")
    print(f"  入口课程: {report['entry_courses']}")
    print(f"  最大深度: {report['max_depth']}")
    if report['issues']:
        for issue in report['issues']:
            print(f"  ⚠ {issue}")
    else:
        print("  ✅ 图谱正常")

    # 测试 4: 规划路径
    test_targets = [
        "软件工程理论与实践",
        "编译原理和技术",
        "操作系统原理",
    ]
    for target in test_targets:
        print(f"\n=== 学习路径规划: {target} ===")
        result = planner.plan(target)
        if result['exists']:
            print(f"  关键路径 ({result['critical_path_length']} 步):")
            path_str = " → ".join(result['critical_path'])
            print(f"    {path_str}")
            print(f"  学期计划 ({result['total_semesters']} 学期):")
            for sem in result['semester_plan']:
                print(f"    第{sem['semester']}学期: {', '.join(sem['courses'])}")
            if result.get('has_cycle'):
                print("  ⚠ 警告：检测到数据环异常")
        else:
            print(f"  ❌ {result.get('error', '规划失败')}")

    # 测试 5: 批量规划
    print("\n=== 批量规划测试 ===")
    batch = planner.plan_multiple(test_targets[:2])
    for name, r in batch.items():
        status = "✅" if r['exists'] else "❌"
        semesters = r.get('total_semesters', 'N/A')
        print(f"  {status} {name}: {semesters} 学期")


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""
path_planner.py — 基于图拓扑排序的自适应智能学习路径规划
利用 Neo4j [:StartWith] 先修关系构建 DAG，拓扑排序 + 最短路径
"""

from collections import deque
from neo4j import Neo4j


class PathPlanner:
    """学习路径规划器"""

    def __init__(self):
        self.neo4j = Neo4j()
        # 缓存：课程名 -> 直接先修课程列表
        self._prereq_cache = None
        # 缓存：课程名列表
        self._all_courses = None

    def _build_dag(self):
        """
        从 Neo4j 构建完整 DAG（邻接表）
        返回:
            adj: {course_name: [direct_prereq_names]}  先修关系邻接表
            rev_adj: {course_name: [dependent_names]}   反向邻接表（后修课程）
        """
        if self._prereq_cache is not None and self._all_courses is not None:
            return self._prereq_cache, self._all_courses

        adj = {}       # course -> [prerequisites]
        rev_adj = {}   # course -> [dependents]

        # 查询所有课程及其直接先修关系
        query = (
            "MATCH (c:Course) "
            "OPTIONAL MATCH (c)-[:StartWith]->(pre:Course) "
            "RETURN c.name AS course, collect(pre.name) AS prerequisites"
        )
        result = self.neo4j.graph.run(query).data()

        for row in result:
            course = row['course']
            prereqs = [p for p in row['prerequisites'] if p is not None]

            if course not in adj:
                adj[course] = []
            adj[course] = prereqs

            if course not in rev_adj:
                rev_adj[course] = []

            for pre in prereqs:
                if pre not in rev_adj:
                    rev_adj[pre] = []
                rev_adj[pre].append(course)
                if pre not in adj:
                    adj[pre] = []

        self._prereq_cache = adj
        self._all_courses = list(adj.keys())
        return adj, self._all_courses

    def get_all_courses(self):
        """获取所有课程名称列表"""
        _, courses = self._build_dag()
        return sorted(courses)

    def get_entry_courses(self):
        """获取所有无先修课的入口课程"""
        adj, _ = self._build_dag()
        return sorted([c for c, prereqs in adj.items() if len(prereqs) == 0])

    def get_all_prerequisites(self, target_course):
        """
        获取目标课程的所有先修课程（传递闭包）
        使用 BFS 从目标课程反向遍历先修关系
        返回: set of course names
        """
        adj, _ = self._build_dag()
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

        visited.discard(target_course)  # 不含目标课程本身
        return visited

    def topological_levels(self, course_set):
        """
        对给定课程集合进行拓扑分层
        层级 0 = 无先修课（入口课程）
        层级 N = 先修链最长长度为 N

        Graph direction: prereq -> dependent (先修课 -> 后修课)
        adj[course] = [prerequisites] means course depends on prereqs
        in_degree[course] = number of prereqs within course_set (unsatisfied)

        返回:
            levels: [[level_0_courses], [level_1_courses], ...]
            level_map: {course_name: level_index}
        """
        adj, _ = self._build_dag()

        # 子图：只保留 course_set 内的先修关系
        sub_adj = {}       # course -> [prereqs in course_set]
        dependents = {}    # prereq -> [courses in course_set that depend on it]
        in_degree = {}     # course -> number of unsatisfied prereqs

        for course in course_set:
            sub_adj[course] = [pre for pre in adj.get(course, []) if pre in course_set]
            in_degree[course] = len(sub_adj[course])

        # Build reverse mapping: who depends on this prereq?
        for course in course_set:
            for pre in sub_adj[course]:
                if pre not in dependents:
                    dependents[pre] = []
                dependents[pre].append(course)

        # 拓扑排序分层
        levels = []
        level_map = {}

        # 第 0 层：在 course_set 中没有先修的课程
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

                # 当此课程被"修完"，依赖它的后修课减少一个未满足先修
                for dependent in dependents.get(course, []):
                    in_degree[dependent] -= 1
                    if in_degree[dependent] == 0:
                        queue.append(dependent)

            levels.append(sorted(current_level))

        return levels, level_map

    def find_critical_path(self, target_course):
        """
        找到到达目标课程的「关键路径」（最长先修链）
        这是学生必须经过的最短可能学期数

        返回:
            critical_path: [course_0, course_1, ..., target]  从入口到目标的路径
            levels: 完整的分层计划
        """
        all_prereqs = self.get_all_prerequisites(target_course)
        all_courses_set = all_prereqs | {target_course}

        levels, level_map = self.topological_levels(all_courses_set)

        if not levels:
            # 目标课程无先修课，路径就是它自己
            return [target_course], [[target_course]]

        # 找到 critical path：从入口到目标的最长路径
        adj, _ = self._build_dag()
        # 反向找：从目标课程出发，每次选择层级最深（level最大）的先修课
        critical_path = []
        current = target_course
        while current:
            critical_path.append(current)
            # 找当前课程在 course_set 中的先修课中 level 最大的
            prereqs_in_set = [p for p in adj.get(current, []) if p in all_courses_set]
            if not prereqs_in_set:
                break
            # 选择层级编号最大的（离入口最远的）
            current = max(prereqs_in_set, key=lambda p: level_map.get(p, -1))
            if level_map.get(current, -1) < 0:
                break

        critical_path.reverse()  # 从入口到目标
        return critical_path, levels

    def plan(self, target_course):
        """
        完整规划：对于一个目标课程，输出最优学习路径

        返回 dict:
            target: 目标课程名
            exists: 课程是否存在
            critical_path: 关键路径（入门→目标）
            semester_plan: [{semester: N, courses: [...]}, ...]
            total_semesters: 总学期数
            all_prerequisites: 所有先修课列表
            entry_courses: 入口课程
        """
        adj, all_courses = self._build_dag()

        if target_course not in adj:
            return {
                'target': target_course,
                'exists': False,
                'error': f'课程「{target_course}」不存在于知识图谱中'
            }

        all_prereqs = self.get_all_prerequisites(target_course)
        critical_path, levels = self.find_critical_path(target_course)

        # 构建学期计划
        semester_plan = []
        for i, level_courses in enumerate(levels):
            semester_plan.append({
                'semester': i + 1,
                'courses': level_courses,
                'count': len(level_courses)
            })

        # 入口课程（第0层的课程，无先修课）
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
            'entry_courses': entry_courses
        }


def main():
    """测试路径规划"""
    planner = PathPlanner()

    # 测试1: 列出所有课程
    print("=== 所有课程 ===")
    courses = planner.get_all_courses()
    print(f"共 {len(courses)} 门课程")
    for c in courses[:5]:
        print(f"  - {c}")
    print("  ...")

    # 测试2: 入口课程
    print("\n=== 入口课程（无先修课）===")
    entries = planner.get_entry_courses()
    for c in entries:
        print(f"  - {c}")

    # 测试3: 规划路径
    test_targets = [
        "软件工程理论与实践",
        "编译原理和技术",
        "操作系统原理"
    ]
    for target in test_targets:
        print(f"\n=== 学习路径规划: {target} ===")
        result = planner.plan(target)
        if result['exists']:
            print(f"  关键路径 ({result['critical_path_length']} 步):")
            for i, c in enumerate(result['critical_path']):
                arrow = " → " if i < len(result['critical_path']) - 1 else ""
                print(f"    {c}{arrow}", end="")
            print()
            print(f"  学期计划 ({result['total_semesters']} 学期):")
            for sem in result['semester_plan']:
                print(f"    第{sem['semester']}学期: {', '.join(sem['courses'])}")
        else:
            print(f"  {result['error']}")


if __name__ == '__main__':
    main()

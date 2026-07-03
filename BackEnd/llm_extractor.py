# -*- coding: utf-8 -*-
"""
llm_extractor.py — DeepSeek 大模型驱动的教学大纲结构化提取
使用 OpenAI 兼容 API 格式调用 DeepSeek
"""

import json
import os
import re

# DeepSeek 配置
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"  # DeepSeek-V3

SYSTEM_PROMPT = """你是一个专业的教学大纲解析专家。你的任务是从用户提供的教学大纲文本中，提取出所有课程的结构化信息。

请严格按照以下 JSON schema 输出，不要输出任何其他内容：

{
  "courses": [
    {
      "name": "课程中文名称",
      "english_name": "课程英文名称（如无则留空字符串）",
      "id": "课程编号（如无则留空字符串）",
      "credit": "学分（数字字符串，如无则留空）",
      "credit_hour": "学时（数字字符串，如无则留空）",
      "semester": "开课学期（如'1'、'2'、'春季'、'秋季'等，如无则留空）",
      "optional": "选修或必修，'y'表示选修，'n'表示必修，无法判断则填'n'",
      "teacher": "授课教师姓名（如无则留空字符串）",
      "details": "课程简介/描述原文（如无则留空字符串）"
    }
  ],
  "relationships": [
    {
      "course": "后修课程名（必须先和courses中的name完全一致）",
      "prerequisite": "先修课程名（必须先和courses中的name完全一致）"
    }
  ]
}

解析规则：
1. 仔细阅读全部文本，识别所有出现的课程
2. 每个课程提取：名称、编号、英文名、学分、学时、开课学期、选修/必修、教师、课程描述
3. 识别先修关系：文本中出现"先修课程"、"预修课程"、"前置课程"、"先修课"等关键词后面的课程名
4. 如果某字段在文本中找不到，留空字符串，不要编造
5. 课程名称使用中文全称，不要缩写
6. 如果有表格，逐行解析每个课程的字段
7. relationships 中的 course 和 prerequisite 必须与 courses 中的 name 完全一致
8. 输出必须是合法的 JSON，不要有注释或多余文本"""


def extract_courses(text_content):
    """
    从文本中提取课程结构化信息
    优先使用 DeepSeek API，无 Key 时回退到正则模拟解析
    """
    # 有 API Key → 走 LLM 路径
    if DEEPSEEK_API_KEY:
        return _extract_via_llm(text_content)

    # 无 API Key → 正则模拟解析
    print("[llm_extractor] No API key, using regex fallback mode")
    return _extract_via_regex(text_content)


def _extract_via_llm(text_content):
    """通过 DeepSeek API 提取"""
    try:
        from openai import OpenAI
    except ImportError:
        return {"error": "请先安装 openai 包: pip install openai"}

    client = OpenAI(
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL
    )

    max_chars = 50000
    if len(text_content) > max_chars:
        text_content = text_content[:max_chars] + "\n\n[文本过长已截断...]"

    try:
        response = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"请解析以下教学大纲文本：\n\n{text_content}"}
            ],
            temperature=0.1,
            max_tokens=8192,
        )
        raw_output = response.choices[0].message.content.strip()
        return _parse_llm_output(raw_output)
    except Exception as e:
        return {"error": f"DeepSeek API 调用失败: {str(e)}"}


def _extract_via_regex(text):
    """
    正则模拟解析 — 不依赖 LLM
    支持 Word 表格导出格式：标题在前，表格数据（| 分隔）在后
    """
    text = text.replace('\r', '\n')
    text = re.sub(r'\n{3,}', '\n\n', text)

    courses = []
    relationships = []

    # ===== Step1: 找课程名（从 "一、XXX" 等标题） =====
    heading_pattern = re.compile(
        r'[一二三四五六七八九十\d]+[、.]\s*([^\n]{2,40}?)\s*(?:\n|$)'
    )
    course_names = []
    for m in heading_pattern.finditer(text):
        name = m.group(1).strip()
        skip_words = ['适用', '制定', '学院', '前言', '目录', '说明', '总则', '课程简介']
        if any(w in name for w in skip_words):
            continue
        if len(name) >= 2 and name not in course_names:
            course_names.append(name)

    if not course_names:
        return {'courses': [], 'relationships': []}

    # ===== Step2: 解析表格行（字段名 | 值） =====
    field_rows = []
    for line in text.split('\n'):
        line = line.strip()
        if '|' in line and not line.startswith('━'):
            parts = line.split('|')
            if len(parts) >= 2:
                key = parts[0].strip()
                val = parts[1].strip()
                if key and val:
                    field_rows.append((key, val))

    # ===== Step3: 将字段行按课程分组 =====
    # 每个课程有7个字段：课程编号、英文名称、学分/学时、课程性质、开课学期、授课教师、先修课程
    fields_per_course = 7
    num_courses = min(len(course_names), len(field_rows) // fields_per_course)

    for i in range(num_courses):
        info = {
            'name': course_names[i],
            'english_name': '',
            'id': '',
            'credit': '',
            'credit_hour': '',
            'semester': '',
            'optional': 'n',
            'teacher': '',
            'details': '',
            '_prerequisites': []
        }

        start = i * fields_per_course
        for j in range(fields_per_course):
            if start + j >= len(field_rows):
                break
            key, val = field_rows[start + j]

            if '编号' in key:
                info['id'] = val
            elif '英文' in key:
                info['english_name'] = val
            elif '学分' in key or '学时' in key:
                m = re.search(r'(\d+)\s*学分', val)
                if m: info['credit'] = m.group(1)
                m = re.search(r'(\d+)\s*学时', val)
                if m: info['credit_hour'] = m.group(1)
                m = re.match(r'(\d+)\s*[\/\、]\s*(\d+)', val)
                if m:
                    if not info['credit']: info['credit'] = m.group(1)
                    if not info['credit_hour']: info['credit_hour'] = m.group(2)
            elif '性质' in key or '选修' in key or '必修' in key:
                info['optional'] = 'y' if '选' in val else 'n'
            elif '学期' in key:
                m = re.search(r'(\d+)', val)
                if m: info['semester'] = m.group(1)
            elif '教师' in key:
                info['teacher'] = val
            elif '先修' in key or '预修' in key or '前置' in key:
                if val and val not in ('无', '—', '-', '/'):
                    names = re.split(r'[、,，\s]+', val)
                    for n in names:
                        n = n.strip().rstrip('课程')
                        if len(n) >= 2:
                            info['_prerequisites'].append(n)

        courses.append(info)

    # ===== Step4: 构建关系 =====
    course_names_set = set(c['name'] for c in courses)
    for c in courses:
        for pre in c.get('_prerequisites', []):
            if pre in course_names_set:
                relationships.append({'course': c['name'], 'prerequisite': pre})

    # 清理内部字段
    for c in courses:
        c.pop('_prerequisites', None)

    # 也提取课程简介文本作为 details
    for i, c in enumerate(courses):
        # 找标题后的简介段落
        name_escaped = re.escape(c['name'])
        m = re.search(name_escaped + r'\s*\n(?:课程简介\s*\n)?(.+?)(?=\n[一二三四五六七八九十\d]+[、.]|\n课程编号|\Z)',
                       text, re.DOTALL)
        if m:
            details = m.group(1).strip()
            # 只取前200字作为简介
            if len(details) > 200:
                details = details[:200] + '...'
            c['details'] = details

    result = {
        'courses': courses,
        'relationships': relationships,
        '_parser': 'regex'
    }
    return _validate_result(result)


def _parse_llm_output(raw_output):
    """解析 LLM 返回的文本，提取 JSON"""
    # 尝试直接解析
    try:
        result = json.loads(raw_output)
        return _validate_result(result)
    except json.JSONDecodeError:
        pass

    # 尝试提取 ```json ... ``` 代码块
    json_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', raw_output, re.DOTALL)
    if json_match:
        try:
            result = json.loads(json_match.group(1))
            return _validate_result(result)
        except json.JSONDecodeError:
            pass

    # 尝试找到最外层 { }
    brace_match = re.search(r'\{.*\}', raw_output, re.DOTALL)
    if brace_match:
        try:
            result = json.loads(brace_match.group(0))
            return _validate_result(result)
        except json.JSONDecodeError:
            pass

    return {
        "error": "无法解析 LLM 返回的 JSON",
        "raw_output": raw_output[:500]
    }


def _validate_result(result):
    """验证并规范化提取结果"""
    if not isinstance(result, dict):
        return {"error": "LLM 返回格式错误，期望 JSON 对象"}

    courses = result.get("courses", [])
    relationships = result.get("relationships", [])

    if not isinstance(courses, list):
        courses = []
    if not isinstance(relationships, list):
        relationships = []

    # 规范化课程数据
    valid_courses = []
    course_names = set()
    for c in courses:
        if not isinstance(c, dict):
            continue
        name = str(c.get("name", "")).strip()
        if not name or name in course_names:
            continue
        course_names.add(name)
        valid_courses.append({
            "name": name,
            "english_name": str(c.get("english_name", "")).strip(),
            "id": str(c.get("id", "")).strip(),
            "credit": str(c.get("credit", "")).strip(),
            "credit_hour": str(c.get("credit_hour", "")).strip(),
            "semester": str(c.get("semester", "")).strip(),
            "optional": "y" if str(c.get("optional", "n")).strip().lower() in ("y", "yes", "true", "选修") else "n",
            "teacher": str(c.get("teacher", "")).strip(),
            "details": str(c.get("details", "")).strip(),
        })

    # 验证关系（两端课程都必须存在）
    valid_relationships = []
    for r in relationships:
        if not isinstance(r, dict):
            continue
        course = str(r.get("course", "")).strip()
        prereq = str(r.get("prerequisite", "")).strip()
        if course and prereq and course in course_names and prereq in course_names:
            if course != prereq:  # 不自环
                valid_relationships.append({
                    "course": course,
                    "prerequisite": prereq
                })

    return {
        "courses": valid_courses,
        "relationships": valid_relationships
    }


if __name__ == '__main__':
    # 自测：用一段模拟大纲测试
    test_text = """
    课程名称：高级软件工程
    课程编号：CS401
    英文名称：Advanced Software Engineering
    学分/学时：3/48
    必修
    开课学期：6
    先修课程：软件工程理论与实践
    授课教师：王安生

    课程名称：软件工程理论与实践
    课程编号：CS301
    学分/学时：3/48
    必修
    开课学期：5
    先修课程：JavaSE程序设计
    授课教师：杨金翠
    """
    result = extract_courses(test_text)
    print(json.dumps(result, ensure_ascii=False, indent=2))

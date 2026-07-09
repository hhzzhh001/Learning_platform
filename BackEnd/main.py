from flask import Flask, request, make_response
from ModelProcess import *
from Service import *
from path_planner import PathPlanner
from syllabus_parser import extract_text
from llm_extractor import extract_courses
from cycle_detector import detect_cycles


def after_request(response):
    response.headers['Access-Control-Allow-Origin'] = '*' # 通过设置Access-Control-Allow-Origin实现跨域，”*”表示允许所有的域名都可以访问
    response.headers['Access-Control-Allow-Methods'] = 'PUT,GET,POST,DELETE,OPTIONS' # 设置允许的请求类型
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization,X-Requested-With'  # 设置允许的请求头字段
    response.headers['Access-Control-Max-Age'] = '3600'  # 预检请求缓存1小时
    # Set proper Content-Type for JSON API responses
    if response.content_type == 'text/html; charset=utf-8':
        data = response.get_data(as_text=True)
        if data.startswith('{') and data.endswith('}'):
            response.content_type = 'application/json; charset=utf-8'
    return response


def main():
    app = Flask(__name__)  # 初始化Flask实例
    app.after_request(after_request)  # 更改responese的请求头信息

    # 处理 CORS 预检请求 (OPTIONS)
    @app.before_request
    def handle_preflight():
        if request.method == 'OPTIONS':
            resp = make_response()
            resp.headers['Access-Control-Allow-Origin'] = '*'
            resp.headers['Access-Control-Allow-Methods'] = 'PUT,GET,POST,DELETE,OPTIONS'
            resp.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization,X-Requested-With'
            resp.headers['Access-Control-Max-Age'] = '3600'
            return resp
    query_process = ModelProcess()  # 实例化ModelProcess类
    service = Service()  # 实例化Service类
    neo4j = Neo4j()  # 实例化Neo4j类
    path_planner = PathPlanner()  # 实例化PathPlanner类

    @app.route('/')  # 定义路由，当地址是根路径时，则执行以下函数
    def index():
        return "index"

    # 定义路由规则，获取一门课程的所有先修课程
    @app.route('/course/adv', methods={"GET"})
    def get_adv_courses():
        course_name = request.form.get('course_name')  # 获取课程名称
        if not course_name:  # 如果没有获取到课程名称
            return ResponseData(ExceptionMsg.REQUIRE_COURSE_NAME).encode()  # 返回响应信息
        return service.get_adv_courses(course_name)  # 请求Service.py中的get_course_info函数来获取查询结果

    # 定义路由，获取课程的详细信息
    @app.route('/course/info', methods={"GET"})
    def get_course_info():
        course_name = request.form.get('course_name')  # 获取课程名称
        if not course_name:  # 如果没有获取到课程名称
            return ResponseData(ExceptionMsg.REQUIRE_COURSE_NAME).encode()  # 返回响应信息
        return service.get_course_info(course_name)  # 请求Service.py中的get_course_info函数来获取查询结果

    # 定义路由，获取某课程的授课教师
    @app.route('/course/teacher', methods={"GET"})
    def get_course_teacher():
        course_name = request.form.get('course_name')
        if not course_name:
            return ResponseData(ExceptionMsg.REQUIRE_COURSE_NAME).encode()
        return service.get_course_teacher(course_name)  # 请求Service.py中的get_course_info函数来获取查询结果

    # 定义路由，根据用户输入的问题进行搜索
    @app.route('/query')
    def query():

        # 获取question参数
        question = request.args.get('question')  # 获取用户输入的问题
        question = question.upper()  # 将小写字母替换为大写字母
        if not question:  # 如果没有获取到问题
            return ResponseData(
                ExceptionMsg.REQUIRE_QUESTION).encode()  # 返回信息，如：{"code": "0006", "message": "需要问题参数(question)"}
        question_index, pattern = query_process.analysis_query(question)  # 将用户问题转化成系统能够识别的表示

        data = {'type': question_index}  # 问题的类别
        if question_index == 1:  # 如果用户想查询某课程的先修课
            course_name = pattern[0]  # 课程名称
            course = neo4j.get_course_node(course_name)  # 在Neo4j图数据库中查询课程节点
            if not course:
                return ResponseData(ExceptionMsg.NONEXISTENT_COURSE).encode()
            data['result'] = neo4j.get_course_adv(course_name)  # 查询该课程的先修课程
        # question_index == 8，代表想问老师姓名类的问题
        elif question_index == 8:  # 如果用户想查询某门课程的授课教师
            course_name = pattern[0]  # 课程名称
            course = neo4j.get_course_node(course_name)
            if not course:
                return ResponseData(ExceptionMsg.NONEXISTENT_COURSE).encode()
            teacher = neo4j.get_course_teacher(course_name)  # 查询授课教师
            if not teacher:
                return ResponseData(ExceptionMsg.NO_INFO_ABOUT_THIS_COURSE).encode()
            data['result'] = teacher['name']
        else:
            course_name = pattern[0]  # 课程名称
            course_info = neo4j.get_course_node(course_name)
            if question_index == 0:  # 课程介绍
                data['result'] = course_info['details']
            elif question_index == 2:  # 开课学期
                data['result'] = course_info['semester']
            elif question_index == 3:  # 选修/必修
                data['result'] = course_info['optional']
            elif question_index == 4:  # 学分
                data['result'] = course_info['credit']
            elif question_index == 5:  # 学时
                data['result'] = course_info['credit_hour']
            elif question_index == 6:  # 课程编号
                data['result'] = course_info['id']
            elif question_index == 7:  # 英文名称
                data['result'] = course_info['english_name']
            else:
                return ResponseData(
                    ExceptionMsg.QUESTION_IDENTIFICATION_WRONG).encode()  # question_index的值不在模板中，返回异常信息为"0007", "识别问题出错"
        return ResponseData(data=data).encode()

    # ===== 学习路径规划 API =====

    # 获取所有课程名称列表（供前端下拉选择）
    @app.route('/path/courses')
    def get_all_courses():
        courses = path_planner.get_all_courses()
        return ResponseData(data={'courses': courses}).encode()

    # 获取入口课程（无先修课的课程）
    @app.route('/path/entry_courses')
    def get_entry_courses():
        courses = path_planner.get_entry_courses()
        return ResponseData(data={'entry_courses': courses}).encode()

    # 学习路径规划：给定目标课程，返回最优学习路径
    @app.route('/path/plan')
    def plan_path():
        target_course = request.args.get('target_course')
        if not target_course:
            return ResponseData(ExceptionMsg.REQUIRE_COURSE_NAME).encode()

        result = path_planner.plan(target_course)
        if not result.get('exists'):
            return ResponseData(
                data={'error': result.get('error', '课程不存在')},
                exceptionMsg=ExceptionMsg.NONEXISTENT_COURSE
            ).encode()

        return ResponseData(data=result).encode()

    # 知识图谱完整性验证
    @app.route('/path/validate')
    def validate_graph():
        report = path_planner.validate_graph()
        return ResponseData(data=report).encode()

    # 清除路径规划器缓存（在 syllabus/import 成功后自动调用，也可手动调用）
    @app.route('/path/clear_cache', methods=["POST"])
    def clear_path_cache():
        path_planner.clear_cache()
        return ResponseData(data={'status': 'ok', 'message': '缓存已清除'}).encode()

    # ===== 多模态教学大纲动态入库 API =====

    # Step 1: 上传文件，提取文本
    @app.route('/syllabus/upload', methods=["POST"])
    def upload_syllabus():
        if 'file' not in request.files:
            return ResponseData(
                data={'error': '请上传文件'},
                exceptionMsg=ExceptionMsg.REQUIRE_QUESTION
            ).encode()

        file = request.files['file']
        if file.filename == '':
            return ResponseData(
                data={'error': '文件名为空'},
                exceptionMsg=ExceptionMsg.REQUIRE_QUESTION
            ).encode()

        try:
            file_bytes = file.read()
            text = extract_text(file_bytes, file.filename)

            return ResponseData(data={
                'filename': file.filename,
                'text_length': len(text),
                'text_preview': text[:2000],  # 前端预览前 2000 字符
                'text_full': text             # 完整文本供后续 LLM 分析
            }).encode()
        except ValueError as e:
            return ResponseData(
                data={'error': str(e)},
                exceptionMsg=ExceptionMsg.QUESTION_IDENTIFICATION_WRONG
            ).encode()
        except Exception as e:
            return ResponseData(
                data={'error': f'文件解析失败: {str(e)}'},
                exceptionMsg=ExceptionMsg.QUESTION_IDENTIFICATION_WRONG
            ).encode()

    # Step 2: LLM 智能解析
    @app.route('/syllabus/analyze', methods=["POST"])
    def analyze_syllabus():
        data = request.get_json(silent=True) or {}
        text_content = data.get('text_content', '')

        if not text_content:
            return ResponseData(
                data={'error': '缺少文本内容 (text_content)'},
                exceptionMsg=ExceptionMsg.REQUIRE_QUESTION
            ).encode()

        # 调用 DeepSeek 提取课程结构化信息
        result = extract_courses(text_content)

        if 'error' in result:
            return ResponseData(
                data=result,
                exceptionMsg=ExceptionMsg.QUESTION_IDENTIFICATION_WRONG
            ).encode()

        return ResponseData(data=result).encode()

    # Step 3: 确认入库（含环检测）
    @app.route('/syllabus/import', methods=["POST"])
    def import_syllabus():
        data = request.get_json(silent=True) or {}
        courses = data.get('courses', [])
        relationships = data.get('relationships', [])

        if not courses:
            return ResponseData(
                data={'error': '缺少课程数据 (courses)'},
                exceptionMsg=ExceptionMsg.REQUIRE_COURSE_NAME
            ).encode()

        # 获取现有边用于环检测
        existing_edges = neo4j.get_all_existing_edges()
        existing_courses = neo4j.get_all_course_names()

        # 构建新边列表: (先修课, 后修课)
        new_edges = [(r['prerequisite'], r['course']) for r in relationships]

        # 环检测
        all_course_names = set(existing_courses)
        for c in courses:
            all_course_names.add(c['name'])
        cycle_result = detect_cycles(list(all_course_names), existing_edges, new_edges)

        # 如果有环，返回警告但不阻止（用户可选择只导入安全的边）
        if cycle_result['has_cycle']:
            return ResponseData(data={
                'status': 'warning',
                'message': '检测到逻辑循环！部分先修关系无法添加',
                'cycles': [[str(n) for n in cycle] for cycle in cycle_result['cycles']],
                'safe_relationships': [{'course': p[1], 'prerequisite': p[0]}
                                       for p in cycle_result['safe_edges']],
                'blocked_relationships': [{'course': p[1], 'prerequisite': p[0]}
                                          for p in cycle_result['blocked_edges']],
                'courses': courses
            }).encode()

        # 无环 → 安全导入
        imported = _import_to_neo4j(neo4j, courses, relationships)

        # 清除路径规划器缓存，确保后续规划使用最新数据
        if imported.get('status') == 'success':
            path_planner.clear_cache()

        return ResponseData(data=imported).encode()

    app.run(debug=False)  # 关闭debug避免reloader干扰


def _import_to_neo4j(neo4j_instance, courses, relationships):
    """执行 Neo4j 增量导入"""
    imported_courses = 0
    imported_teachers = 0
    imported_relationships = 0
    errors = []

    for c in courses:
        try:
            neo4j_instance.create_or_update_course(
                name=c.get('name', ''),
                details=c.get('details', ''),
                course_id=c.get('id', ''),
                english_name=c.get('english_name', ''),
                credit=c.get('credit', ''),
                credit_hour=c.get('credit_hour', ''),
                optional=c.get('optional', 'n'),
                semester=c.get('semester', '')
            )
            imported_courses += 1

            # 处理教师
            teacher = c.get('teacher', '').strip()
            if teacher:
                neo4j_instance.create_or_update_teacher(teacher)
                neo4j_instance.create_teach_relationship(teacher, c['name'])
                imported_teachers += 1
        except Exception as e:
            errors.append(f"导入课程 '{c.get('name', '?')}' 失败: {str(e)}")

    for r in relationships:
        try:
            neo4j_instance.create_prereq_relationship(
                r['course'], r['prerequisite']
            )
            imported_relationships += 1
        except Exception as e:
            errors.append(f"导入关系 '{r.get('course')} ← {r.get('prerequisite')}' 失败: {str(e)}")

    return {
        'status': 'success',
        'imported_courses': imported_courses,
        'imported_teachers': imported_teachers,
        'imported_relationships': imported_relationships,
        'errors': errors
    }


if __name__ == '__main__':
    main()
    
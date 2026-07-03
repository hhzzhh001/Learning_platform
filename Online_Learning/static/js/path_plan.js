/**
 * path_plan.js — 学习路径规划模块
 * 依赖：graph.js 已加载（提供 drawAllNodes(), nodes[], edges[] 等）
 *       D3.js, jQuery 已加载
 */

// 当前高亮的关键路径节点集合
var _cpNodes = {};

// ===== 显示错误 =====
function _showPathErr(msg) {
    $('#path-error').text(msg).slideDown(200);
    setTimeout(function() { $('#path-error').slideUp(500); }, 4000);
}

// ===== 规划路径（按钮回调） =====
function planPath() {
    var target = $('#target-course-select').val();
    if (!target) {
        _showPathErr('请先选择目标课程');
        return;
    }

    $('#btn-plan').prop('disabled', true);
    $('#path-loading').show();
    $('#path-result').hide();
    $('#path-error').hide();
    $('#path-legend-bar').hide();

    $.ajax({
        url: 'http://127.0.0.1:5000/path/plan',
        type: 'GET',
        dataType: 'json',
        crossDomain: true,
        cache: false,
        data: { target_course: target },
        success: function(resp) {
            $('#btn-plan').prop('disabled', false);
            $('#path-loading').hide();

            if (resp.code === '0000' && resp.data) {
                _showResult(resp.data);
                _highlightPath(resp.data);
                $('#path-legend-bar').show();
            } else {
                var err = (resp.data && resp.data.error) || '路径规划失败';
                _showPathErr(err);
            }
        },
        error: function() {
            $('#btn-plan').prop('disabled', false);
            $('#path-loading').hide();
            _showPathErr('无法连接到后端服务，请确认 Flask 已启动（端口 5000）');
        }
    });
}

// ===== 显示规划结果 =====
function _showResult(data) {
    // 关键路径
    var cp = data.critical_path.join(' <span class="cp-arrow">→</span> ');
    $('#cp-text').html(cp);
    $('#cp-stat').html('共 ' + data.total_semesters + ' 学期 · '
        + data.critical_path_length + ' 步关键路径 · '
        + data.total_courses_needed + ' 门课');

    // 学期计划
    var html = '';
    data.semester_plan.forEach(function(sem) {
        html += '<div class="sem-item">';
        html += '<span class="sem-num">第' + sem.semester + '学期</span> ';
        html += '<span>(' + sem.count + '门) ' + sem.courses.join('、') + '</span>';
        html += '</div>';
    });
    $('#sem-plan').html(html);
    $('#path-result').slideDown(300);
}

// ===== D3 图谱高亮 =====
function _highlightPath(data) {
    _cpNodes = {};
    data.critical_path.forEach(function(name) { _cpNodes[name] = true; });

    // 所有相关课程
    var relNodes = {};
    if (data.all_prerequisites) {
        data.all_prerequisites.forEach(function(name) { relNodes[name] = 'pre'; });
    }
    relNodes[data.target] = 'target';

    // 构建关键路径边集合（方向：后修课 -> 先修课，即 edges 中的 target 是先修课）
    var cpEdges = {};
    for (var i = 0; i < data.critical_path.length - 1; i++) {
        var from = data.critical_path[i];      // 先修课
        var to = data.critical_path[i + 1];    // 后修课
        // edge: source=后修课, target=先修课
        cpEdges[to + '|||' + from] = true;
        cpEdges[from + '|||' + to] = true;  // 反向也能匹配
    }

    // --- 节点 ---
    d3.select('#svg1 .nodes').selectAll('circle')
        .attr('class', function (d) {
            if (_cpNodes[d.name]) return 'cp-node';
            if (relNodes[d.name]) return 'pre-node';
            return 'inactive';
        });

    // --- 文本 ---
    d3.select('#svg1 .texts').selectAll('text')
        .attr('class', function (d) {
            if (_cpNodes[d.name]) return 'cp-text';
            if (relNodes[d.name]) return 'pre-text';
            return 'inactive';
        });

    // --- 连线 ---
    d3.select('#svg1 .links').selectAll('line')
        .attr('class', function (d) {
            var key1 = d.source.name + '|||' + d.target.name;
            var key2 = d.target.name + '|||' + d.source.name;
            if (cpEdges[key1] || cpEdges[key2]) return 'cp-edge';
            if (_cpNodes[d.source.name] && _cpNodes[d.target.name]) return 'pre-edge';
            return 'inactive';
        });
}

// ===== 清除高亮 =====
function clearPath() {
    _cpNodes = {};
    d3.select('#svg1 .nodes').selectAll('circle').attr('class', '');
    d3.select('#svg1 .texts').selectAll('text').attr('class', '');
    d3.select('#svg1 .links').selectAll('line').attr('class', '');
    $('#path-result').slideUp(200);
    $('#path-legend-bar').hide();
}

/**
 * path_plan.js — 学习路径规划前端模块
 *
 * 依赖: graph.js (drawAllNodes, nodes[], edges[]), D3.js, jQuery
 *
 * 功能:
 *   1. 调用 Flask /path/plan API 获取学习路径
 *   2. 渲染关键路径卡片 + 学期计划
 *   3. D3 力导向图节点/边高亮
 */

// ── 模块状态 ─────────────────────────────────────────────────────────
var _cpNodes = {};              // 当前关键路径上的节点名 → true
var _pendingRequest = null;     // 当前进行中的 AJAX 请求 (jqXHR)

// ── 显示错误 ─────────────────────────────────────────────────────────
function _showPathErr(msg) {
    var $err = $('#path-error');
    $err.text(msg).stop(true, true).slideDown(200);
    clearTimeout($err.data('_hideTimer'));
    $err.data('_hideTimer', setTimeout(function () {
        $err.slideUp(500);
    }, 5000));
}

// ── 规划路径（按钮回调）───────────────────────────────────────────────
function planPath() {
    var target = $('#target-course-select').val();
    if (!target) {
        _showPathErr('请先选择目标课程');
        return;
    }

    // 取消上一次未完成的请求（防止快速点击导致的请求堆叠）
    if (_pendingRequest) {
        _pendingRequest.abort();
        _pendingRequest = null;
    }

    // UI 进入加载状态
    var $btn = $('#btn-plan');
    $btn.prop('disabled', true).text('⏳ 计算中...');
    $('#path-loading').show();
    $('#path-result').slideUp(200);
    $('#path-error').slideUp(200);
    $('#path-legend-bar').hide();
    clearPath();  // 先清除旧的高亮

    _pendingRequest = $.ajax({
        url: 'http://127.0.0.1:5000/path/plan',
        type: 'GET',
        dataType: 'json',
        crossDomain: true,
        cache: false,
        data: { target_course: target },
        success: function (resp) {
            _pendingRequest = null;
            $btn.prop('disabled', false).text('🚀 规划最优路径');
            $('#path-loading').hide();

            if (resp.code === '0000' && resp.data) {
                var data = resp.data;
                if (data.exists) {
                    _showResult(data);
                    _highlightPath(data);
                    $('#path-legend-bar').show();

                    // 如果检测到数据异常，给出提示
                    if (data.has_cycle) {
                        _showPathErr('⚠ 检测到知识图谱中存在循环依赖，路径可能不完整');
                    }
                } else {
                    _showPathErr(data.error || '路径规划失败');
                }
            } else {
                var err = (resp.data && resp.data.error) || '路径规划失败';
                _showPathErr(err);
            }
        },
        error: function (jqXHR, textStatus) {
            _pendingRequest = null;
            $btn.prop('disabled', false).text('🚀 规划最优路径');
            $('#path-loading').hide();

            if (textStatus === 'abort') return;  // 用户取消的不显示错误

            if (textStatus === 'timeout') {
                _showPathErr('请求超时，请检查网络连接后重试');
            } else {
                _showPathErr('无法连接到后端服务，请确认 Flask 已启动（端口 5000）');
            }
        }
    });
}

// ── 显示规划结果 ─────────────────────────────────────────────────────
function _showResult(data) {
    // 关键路径
    var cp = data.critical_path.join(' <span class="cp-arrow">→</span> ');
    $('#cp-text').html(cp);
    $('#cp-stat').html(
        '共 ' + data.total_semesters + ' 学期 · ' +
        data.critical_path_length + ' 步关键路径 · ' +
        data.total_courses_needed + ' 门课'
    );

    // 学期计划
    var html = '';
    if (data.semester_plan && data.semester_plan.length > 0) {
        data.semester_plan.forEach(function (sem) {
            html += '<div class="sem-item">';
            html += '<span class="sem-num">第' + sem.semester + '学期</span> ';
            html += '<span>(' + sem.count + '门) ' + sem.courses.join('、') + '</span>';
            html += '</div>';
        });
    } else {
        html = '<div class="sem-item"><span>该课程无需先修课，可直接修读</span></div>';
    }
    $('#sem-plan').html(html);

    // 滚动到结果区域顶部
    $('#path-result').slideDown(300);
    var panel = document.getElementById('path-panel');
    if (panel) {
        panel.scrollTop = panel.scrollHeight;
    }
}

// ── D3 图谱高亮 ──────────────────────────────────────────────────────
function _highlightPath(data) {
    _cpNodes = {};
    if (data.critical_path) {
        data.critical_path.forEach(function (name) { _cpNodes[name] = true; });
    }

    // 构建相关节点集合
    var relNodes = {};
    if (data.all_prerequisites) {
        data.all_prerequisites.forEach(function (name) { relNodes[name] = 'pre'; });
    }
    if (data.target) {
        relNodes[data.target] = 'target';
    }

    // 构建关键路径边集合
    // 注意：graph.js 中的 edge 方向是 source=后修课, target=先修课
    var cpEdges = {};
    var cp = data.critical_path;
    for (var i = 0; i < cp.length - 1; i++) {
        var from = cp[i];       // 先修课
        var to = cp[i + 1];     // 后修课
        cpEdges[to + '|||' + from] = true;
        cpEdges[from + '|||' + to] = true;  // 同时也存储反向，兼容不同边方向
    }

    var svg = d3.select('#svg1');

    // 检查 D3 选择集是否有效
    var nodeSelection = svg.select('.nodes').selectAll('circle');
    var textSelection = svg.select('.texts').selectAll('text');
    var linkSelection = svg.select('.links').selectAll('line');

    if (nodeSelection.empty()) {
        console.warn('path_plan: D3 节点未初始化，跳过高亮');
        return;
    }

    // --- 节点高亮 ---
    nodeSelection.attr('class', function (d) {
        if (_cpNodes[d.name]) return 'cp-node';
        if (relNodes[d.name]) return 'pre-node';
        return 'inactive';
    });

    // --- 文本高亮 ---
    textSelection.attr('class', function (d) {
        if (_cpNodes[d.name]) return 'cp-text';
        if (relNodes[d.name]) return 'pre-text';
        return 'inactive';
    });

    // --- 连线高亮 ---
    linkSelection.attr('class', function (d) {
        var key1 = d.source.name + '|||' + d.target.name;
        var key2 = d.target.name + '|||' + d.source.name;
        if (cpEdges[key1] || cpEdges[key2]) return 'cp-edge';
        if (_cpNodes[d.source.name] && _cpNodes[d.target.name]) return 'pre-edge';
        return 'inactive';
    });
}

// ── 清除高亮 ─────────────────────────────────────────────────────────
function clearPath() {
    _cpNodes = {};

    var svg = d3.select('#svg1');
    var nodeSelection = svg.select('.nodes').selectAll('circle');
    var textSelection = svg.select('.texts').selectAll('text');
    var linkSelection = svg.select('.links').selectAll('line');

    if (!nodeSelection.empty()) {
        nodeSelection.attr('class', '');
        textSelection.attr('class', '');
        linkSelection.attr('class', '');
    }

    $('#path-result').slideUp(200);
    $('#path-legend-bar').hide();
}

/**
 * syllabus_upload.js — 多模态教学大纲动态入库
 * 三步流程：上传提取 → LLM解析 → 确认入库
 */

var _sylTextFull = '';     // 完整提取文本
var _sylParsed = null;    // LLM 解析结果

// ===== Step 1: 上传文件 =====
function sylUpload() {
    var fileInput = document.getElementById('syl-file-input');
    var file = fileInput.files[0];
    if (!file) {
        sylShowMsg('请先选择文件', 'warn');
        return;
    }

    // 检查格式
    var ext = file.name.split('.').pop().toLowerCase();
    if (['html', 'htm', 'docx', 'pdf', 'txt'].indexOf(ext) === -1) {
        sylShowMsg('不支持 .' + ext + ' 格式，请上传 html/docx/pdf/txt', 'err');
        return;
    }

    sylSetStep(1, 'loading');
    sylShowMsg('正在上传并提取文本...', 'info');

    var fd = new FormData();
    fd.append('file', file);

    $.ajax({
        url: 'http://127.0.0.1:5000/syllabus/upload',
        type: 'POST',
        data: fd,
        dataType: 'json',
        processData: false,
        contentType: false,
        crossDomain: true,
        success: function(resp) {
            if (resp.code === '0000' && resp.data && resp.data.text_full) {
                _sylTextFull = resp.data.text_full;
                $('#syl-text-preview').text(resp.data.text_preview);
                $('#syl-text-length').text(
                    '共 ' + resp.data.text_length + ' 字符 · 文件: ' + resp.data.filename
                );
                sylSetStep(1, 'done');
                sylShowMsg('文本提取成功', 'ok');
                // 自动展开 Step 2
                $('#syl-step2').slideDown(300);
            } else {
                var err = (resp.data && resp.data.error) || '上传失败';
                sylShowMsg(err, 'err');
                sylSetStep(1, 'error');
            }
        },
        error: function(xhr, status, err) {
            sylShowMsg('上传失败(' + status + ')，请确认 Flask 已启动', 'err');
            sylSetStep(1, 'error');
        }
    });
}

// ===== Step 2: LLM 智能解析 =====
function sylAnalyze() {
    if (!_sylTextFull) {
        sylShowMsg('请先上传文件', 'warn');
        return;
    }

    sylSetStep(2, 'loading');
    sylShowMsg('正在调用 DeepSeek 大模型解析...', 'info');
    $('#syl-courses-preview').html('<p style="color:#999;">⏳ AI 正在分析中，请稍候...</p>');
    $('#syl-step2-result').slideDown(300);

    $.ajax({
        url: 'http://127.0.0.1:5000/syllabus/analyze',
        type: 'POST',
        data: JSON.stringify({ text_content: _sylTextFull }),
        contentType: 'application/json',
        dataType: 'json',
        crossDomain: true,
        success: function(resp) {
            if (resp.code === '0000' && resp.data && resp.data.courses) {
                _sylParsed = resp.data;
                _showParsedResult(resp.data);
                sylSetStep(2, 'done');
                sylShowMsg('AI 解析完成！已识别 ' + resp.data.courses.length + ' 门课程', 'ok');
                $('#syl-step3').slideDown(300);
            } else {
                var err = (resp.data && resp.data.error) || '解析失败';
                sylShowMsg(err, 'err');
                sylSetStep(2, 'error');
            }
        },
        error: function(xhr, status, err) {
            sylShowMsg('LLM 调用失败(' + status + ')，请确认 DeepSeek API Key 已设置', 'err');
            sylSetStep(2, 'error');
        }
    });
}

// 展示 LLM 解析结果
function _showParsedResult(data) {
    var html = '';

    // 课程列表
    html += '<h6 style="color:#5cb85c;">📚 识别课程 (' + data.courses.length + '门)</h6>';
    html += '<table class="syl-table">';
    html += '<tr><th>课程名</th><th>学分</th><th>学时</th><th>学期</th><th>教师</th></tr>';
    data.courses.forEach(function(c) {
        html += '<tr>';
        html += '<td><strong>' + c.name + '</strong></td>';
        html += '<td>' + (c.credit || '-') + '</td>';
        html += '<td>' + (c.credit_hour || '-') + '</td>';
        html += '<td>' + (c.semester || '-') + '</td>';
        html += '<td>' + (c.teacher || '-') + '</td>';
        html += '</tr>';
    });
    html += '</table>';

    // 先修关系
    if (data.relationships && data.relationships.length > 0) {
        html += '<h6 style="color:#5cb85c;margin-top:10px;">🔗 先修关系 (' + data.relationships.length + '条)</h6>';
        html += '<table class="syl-table">';
        html += '<tr><th>后修课程</th><th style="text-align:center;">← 先修</th><th>先修课程</th></tr>';
        data.relationships.forEach(function(r) {
            html += '<tr>';
            html += '<td>' + r.course + '</td>';
            html += '<td style="text-align:center;color:#d9534f;">←</td>';
            html += '<td>' + r.prerequisite + '</td>';
            html += '</tr>';
        });
        html += '</table>';
    }

    $('#syl-courses-preview').html(html);
}

// ===== Step 3: 确认入库 =====
function sylImport() {
    if (!_sylParsed) {
        sylShowMsg('请先完成 AI 解析', 'warn');
        return;
    }

    if (!confirm(
        '确认将 ' + _sylParsed.courses.length + ' 门课程及 ' +
        (_sylParsed.relationships ? _sylParsed.relationships.length : 0) +
        ' 条关系导入 Neo4j 知识图谱？'
    )) {
        return;
    }

    sylSetStep(3, 'loading');
    sylShowMsg('正在导入 Neo4j + 环检测...', 'info');

    $.ajax({
        url: 'http://127.0.0.1:5000/syllabus/import',
        type: 'POST',
        data: JSON.stringify({
            courses: _sylParsed.courses,
            relationships: _sylParsed.relationships || []
        }),
        contentType: 'application/json',
        dataType: 'json',
        crossDomain: true,
        success: function(resp) {
            if (resp.code === '0000' && resp.data) {
                var d = resp.data;
                if (d.status === 'success') {
                    sylShowMsg(
                        '✅ 导入成功！课程:' + d.imported_courses +
                        ' 教师:' + d.imported_teachers +
                        ' 关系:' + d.imported_relationships,
                        'ok'
                    );
                    sylSetStep(3, 'done');
                    // 提示刷新图谱
                    setTimeout(function() {
                        if (confirm('导入完成！是否刷新页面查看新课程？')) {
                            location.reload();
                        }
                    }, 500);
                } else if (d.status === 'warning') {
                    // 有逻辑循环
                    var warnHtml = '⚠️ <b>检测到逻辑循环！</b><br><br>';
                    if (d.cycles) {
                        d.cycles.forEach(function(cycle) {
                            warnHtml += '🔴 环: ' + cycle.join(' → ') + '<br>';
                        });
                    }
                    warnHtml += '<br>✅ 安全可添加: ' + (d.safe_relationships ? d.safe_relationships.length : 0) + ' 条<br>';
                    warnHtml += '❌ 已阻止: ' + (d.blocked_relationships ? d.blocked_relationships.length : 0) + ' 条<br><br>';
                    warnHtml += '是否只导入安全的关系？';

                    if (confirm(warnHtml.replace(/<br>/g, '\n').replace(/<[^>]+>/g, ''))) {
                        // 只导入安全的
                        _sylParsed.relationships = d.safe_relationships;
                        if (_sylParsed.relationships && _sylParsed.relationships.length > 0) {
                            sylImport();  // 递归调用，这次只有安全边
                        } else {
                            sylShowMsg('没有可导入的关系', 'warn');
                        }
                    }
                    sylSetStep(3, 'error');
                }
                if (d.errors && d.errors.length > 0) {
                    sylShowMsg('部分导入失败: ' + d.errors[0], 'warn');
                }
            } else {
                var err = (resp.data && resp.data.error) || '导入失败';
                sylShowMsg(err, 'err');
                sylSetStep(3, 'error');
            }
        },
        error: function(xhr, status, err) {
            sylShowMsg('导入失败(' + status + ')', 'err');
            sylSetStep(3, 'error');
        }
    });
}

// ===== 辅助函数 =====
function sylSetStep(step, state) {
    // state: 'wait', 'loading', 'done', 'error'
    var icons = { wait: '⏳', loading: '⏳', done: '✅', error: '❌' };
    var colors = { wait: '#999', loading: '#f0ad4e', done: '#5cb85c', error: '#d9534f' };
    var el = $('#syl-step' + step + '-icon');
    el.text(icons[state] || icons.wait);
    el.css('color', colors[state] || colors.wait);
}

function sylShowMsg(msg, type) {
    // type: 'info', 'ok', 'warn', 'err'
    var colors = { info: '#31708f', ok: '#3c763d', warn: '#8a6d3b', err: '#a94442' };
    var bgs = { info: '#d9edf7', ok: '#dff0d8', warn: '#fcf8e3', err: '#f2dede' };
    var el = $('#syl-msg');
    el.text(msg)
      .css('color', colors[type] || '#333')
      .css('background', bgs[type] || '#f5f5f5')
      .slideDown(200);
    setTimeout(function() { el.slideUp(2000); }, 5000);
}

// 初始化：展开/折叠面板
$(function() {
    $('#syl-toggle').click(function() {
        $('#syl-body').slideToggle(300);
        $(this).find('i').toggleClass('fa-chevron-down fa-chevron-up');
    });
});

/**
 * search.js — 智能搜索功能
 * 向后端 Flask 发送 AJAX 请求，将查询结果组织成自然语言返回
 */

$(function () {
    var $answer = $("#answer");

    // 将 getAdvCourses 挂到全局，供 onsubmit 调用
    window.getAdvCourses = function () {
        var $question = $('#question');
        var questionVal = $question.val().trim();

        if (questionVal === "" || questionVal === "搜索") {
            $answer.text("请输入您的问题").css("color", "#999");
            return false;
        }

        $answer.text("正在搜索中...").css("color", "#666");

        $.ajax({
            async: true,
            type: "GET",
            dataType: "json",
            url: 'http://127.0.0.1:5000/query',
            data: {
                'question': questionVal
            },
            error: function (XMLHttpRequest, textStatus, errorThrown) {
                console.log(XMLHttpRequest);
                console.log(textStatus);
                console.log(errorThrown);
                $answer.text("搜索失败：无法连接到后端服务，请确认 Flask 服务已启动").css("color", "red");
            },
            success: function (response) {
                // dataType:'json' 已自动解析，response 是对象
                var response_json = response;
                $answer.empty().css("color", "red");

                if (response_json['code'] === "0000") {
                    var data = response_json['data'];
                    var question_type = data['type'];
                    var answer_info = data['result'];
                    console.log(question_type, data);

                    switch (question_type) {
                        case 0:
                            /* 返回的是课程的详细介绍 */
                            $answer.append(answer_info);
                            break;
                        case 1:
                            /* 返回的是先修课程 */
                            var courses = answer_info['courses'];
                            var html_text = '该课程的先修课程有 ';
                            if (courses.length === 1) {
                                $answer.append("该课程没有先修课程");
                                break;
                            }
                            for (var i = 1; i < courses.length; i++) {
                                var course = courses[i];
                                html_text += course + " ";
                            }
                            $answer.append(html_text);
                            break;
                        case 2:
                            /* 开课学期 */
                            $answer.append("该课程的开课学期是第 " + answer_info + " 学期");
                            break;
                        case 3:
                            /* 选修/必修 */
                            if (answer_info === "n") {
                                $answer.append("该门课程是必修");
                            } else {
                                $answer.append("该门课程是选修");
                            }
                            break;
                        case 4:
                            /* 学分 */
                            $answer.append("该门课程是 " + answer_info + " 学分");
                            break;
                        case 5:
                            /* 学时 */
                            $answer.append("该门课程总共 " + answer_info + " 学时");
                            break;
                        case 6:
                            /* 课程编号 */
                            $answer.append("该门课程的课程编号是 " + answer_info);
                            break;
                        case 7:
                            /* 英文名称 */
                            $answer.append("该门课程的英文名称是 " + answer_info);
                            break;
                        case 8:
                            /* 授课老师姓名 */
                            $answer.append("该门课程的老师是 " + answer_info);
                            break;
                    }
                } else {
                    // 修复了原来的 .val() Bug — <p> 元素必须用 .text()
                    $answer.text(response_json['message']).css("color", "red");
                }
            },
            crossDomain: true
        });

        return false;
    };
});

/**
 * graph.js — D3 知识图谱可视化
 * 加载 data.xml 课程数据，渲染力导向图
 */

var nodes = [];
var edges = [];

function getDataXML() {
    if (window.XMLHttpRequest) {
        xmlhttp = new XMLHttpRequest();
    } else {
        xmlhttp = new ActiveXObject("Microsoft.XMLHTTP");
    }
    xmlhttp.open("GET", "../../static/xml/data.xml", false);
    xmlhttp.send();
    xmlDoc = xmlhttp.responseXML;
    return xmlDoc;
}


function drawAllNodes() {
    // 获取 xml 对象
    var xmlDoc = getDataXML();

    // 设置节点
    nodes = [];
    var data = xmlDoc.getElementsByTagName("course");
    for (var i = 0; i < data.length; i++) {
        nodes.push({
            name: data[i].childNodes[1].innerHTML,
            description: data[i].childNodes[15].innerHTML
        });
    }

    // 设置节点之间的连线
    edges = [];
    data = xmlDoc.getElementsByTagName("item");
    for (var i = 0; i < data.length; i++) {
        edges.push({
            source: parseInt(data[i].childNodes[1].childNodes[0].nodeValue),
            target: parseInt(data[i].childNodes[3].childNodes[0].nodeValue)
        });
    }

    // 选中要显示的元素
    var svg = d3.select("#svg1"),
        width = +svg.attr("width"),
        height = +svg.attr("height");

    var simulation = d3.forceSimulation()
        .force("link", d3.forceLink().id(function (d) {
            return d.index;
        }))
        .force('collide', d3.forceCollide().radius(function () { return 10; }))
        .force("charge", d3.forceManyBody().strength(-150))
        .force("center", d3.forceCenter(width / 2, height / 2 - 60));

    var dragging = false;

    function dragstarted(event, d) {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        d.fx = d.x;
        d.fy = d.y;
        dragging = true;
    }

    function dragged(event, d) {
        d.fx = event.x;
        d.fy = event.y;
    }

    function dragended(event, d) {
        if (!event.active) simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
        dragging = false;
    }

    var link = svg.append("g")
        .attr("class", "links")
        .selectAll("line")
        .data(edges)
        .enter().append("line")
        .attr("stroke-width", '1');

    var node = svg.append("g")
        .attr("class", "nodes")
        .selectAll("circle")
        .data(nodes)
        .enter().append("circle")
        .attr("r", 20)
        .attr('name', function (d) {
            return d.name;
        })
        .attr('description', function (d) {
            return d.description;
        })
        .call(d3.drag()
            .on("start", dragstarted)
            .on("drag", dragged)
            .on("end", dragended));

    simulation
        .nodes(nodes)
        .on("tick", ticked);
    simulation.force("link")
        .links(edges);

    // 设置节点上显示的文本
    var text = svg.append("g")
        .attr("class", "texts")
        .selectAll("text")
        .data(nodes)
        .enter().append("text")
        .attr("font-size", function () {
            return "13px";
        })
        .attr("fill", function () {
            return "rgba(0,0,0)";
        })
        .attr('class', 'inactive')
        .text(function (d) {
            return d.name;
        })
        .attr('text-anchor', 'middle')
        .call(d3.drag()
            .on("start", dragstarted)
            .on("drag", dragged)
            .on("end", dragended));

    function ticked() {
        link
            .attr("x1", function (d) { return d.source.x; })
            .attr("y1", function (d) { return d.source.y; })
            .attr("x2", function (d) { return d.target.x; })
            .attr("y2", function (d) { return d.target.y; });
        node.attr("cx", function (d) { return d.x; })
            .attr("cy", function (d) { return d.y; });

        text.attr('transform', function (d) {
            return 'translate(' + d.x + ',' + (d.y) + ')';
        });
    }

    // 处理搜索框，实现搜索功能
    $('#search1 input').keyup(function (event) {
        if ($(this).val() == '') {
            d3.select('#svg1 .texts').selectAll('text').attr('class', '');
            d3.select('#svg1 .nodes').selectAll('circle').attr('class', '');
            d3.select('#svg1 .links').selectAll('line').attr('class', '');
        } else {
            var name = $(this).val();
            d3.select('#svg1 .nodes').selectAll('circle').attr('class', function (d) {
                if (d.name.indexOf(name) >= 0) {
                    return '';
                } else {
                    if (d.name == name) {
                        return '';
                    }
                    for (var i = 0; i < edges.length; i++) {
                        if (edges[i]['source'].name.indexOf(d.name) >= 0 && edges[i]['target'].name.indexOf(name) >= 0) {
                            return '';
                        }
                        if (edges[i]['target'].name.indexOf(d.name) >= 0 && edges[i]['source'].name.indexOf(name) >= 0) {
                            return '';
                        }
                    }
                    return 'inactive';
                }
            });
            d3.select('#svg1 .texts').selectAll('text').attr('class', function (d) {
                if (d.name.indexOf(name) >= 0) {
                    return '';
                } else {
                    for (var i = 0; i < edges.length; i++) {
                        if (edges[i]['source'].name.indexOf(d.name) >= 0 && edges[i]['target'].name.indexOf(name) >= 0) {
                            return '';
                        }
                        if (edges[i]['target'].name.indexOf(d.name) >= 0 && edges[i]['source'].name.indexOf(name) >= 0) {
                            return '';
                        }
                    }
                }
                return 'inactive';
            });
            d3.select("#svg1 .links").selectAll('line').attr('class', function (d) {
                for (var i = 0; i < edges.length; i++) {
                    if (d['source'].name.indexOf(name) >= 0 || d['target'].name.indexOf(name) >= 0) {
                        return '';
                    }
                }
                return 'inactive';
            });
        }
    });

    // 处理鼠标悬浮的情况
    $('#svg1').on('mouseenter', '.nodes circle', function (event) {
        if (!dragging) {
            var name = $(this)[0].attributes.name.nodeValue;
            $('#info h4').text("课程名称: " + name);
            $('#info p').remove();
            $('#info').append("<p style='color:#666;font-size:14px'>课程描述:<span>" + $(this)[0].attributes[2].nodeValue + '</span></p>');
            d3.select('#svg1 .nodes').selectAll('circle')
                .attr("class", function (d) {
                    if (d.name == name) {
                        return "";
                    }
                    for (var i = 0; i < edges.length; i++) {
                        if (edges[i]['source'].name == name && edges[i]['target'].name == d.name) {
                            return '';
                        }
                        if (edges[i]['target'].name == name && edges[i]['source'].name == d.name) {
                            return '';
                        }
                    }
                    return "inactive";
                });

            d3.select('#svg1 .texts').selectAll('text')
                .attr("class", function (d) {
                    if (d.name == name) {
                        return '';
                    } else {
                        for (var i = 0; i < edges.length; i++) {
                            if (edges[i]['source'].name == d.name && edges[i]['target'].name == name) {
                                return '';
                            }
                            if (edges[i]['target'].name == d.name && edges[i]['source'].name == name) {
                                return '';
                            }
                        }
                    }
                    return 'inactive';
                });

            d3.select("#svg1 .links").selectAll('line').attr('class', function (d) {
                for (var i = 0; i < edges.length; i++) {
                    if (d['source'].name == name || d['target'].name == name) {
                        return '';
                    }
                }
                return 'inactive';
            });
        }
    });
}

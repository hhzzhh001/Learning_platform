# -*- coding: utf-8 -*-
"""双击启动 → Flask 后台 → 自动打开 app.html"""
import subprocess, sys, os, time, socket, webbrowser, ctypes

BASE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(BASE, '.venv', 'Scripts', 'python.exe')
BE = os.path.join(BASE, 'BackEnd', 'main.py')
FE = os.path.join(BASE, 'app.html')

def port_open(p):
    try:
        s = socket.socket(); s.settimeout(1)
        r = s.connect_ex(('127.0.0.1', p)) == 0; s.close(); return r
    except: return False

def alert(t, m):
    ctypes.windll.user32.MessageBoxW(0, m, t, 0x30)

if not port_open(7687):
    alert("Neo4j 未启动", "请先启动 Neo4j 数据库！\n启动后重新双击本文件。")
    sys.exit(1)

if port_open(5000):
    webbrowser.open(f'file:///{FE}')
    sys.exit(0)

p = subprocess.Popen([PY, BE], cwd=BASE,
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    creationflags=subprocess.CREATE_NO_WINDOW)

for _ in range(30):
    if port_open(5000): break
    time.sleep(1)
else:
    alert("启动超时", "Flask 启动超时(30s)\n检查 .venv 和端口 5000")
    p.terminate(); sys.exit(1)

webbrowser.open(f'file:///{FE}')
try: p.wait()
except: pass

@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动数据共享平台（本地预览）...
echo 浏览器将自动打开 http://localhost:8501
py -3.11 -m streamlit run app.py
pause
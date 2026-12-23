@echo off
rem Chạy dây chuyền ảnh rồi gửi vào nhóm chat. Task Scheduler gọi file này mỗi ngày.
rem Thứ 2-6 làm theo lịch content Hanzii; cuối tuần và bài tính năng chưa có ảnh app thì bỏ qua.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
if not exist logs mkdir logs
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set TODAY=%%d
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd"') do set YMD=%%d
set LOG=logs\%TODAY%.log
echo ===== %date% %time% ===== >> "%LOG%"
if exist "out\CN-%YMD%_HANZII\S01.png" goto :send
if exist "out\%TODAY%\final\*.png" goto :send
if exist "out\bo_qua\%TODAY%.txt" goto :send
python run.py all >> "%LOG%" 2>&1 || (echo LOI khi tao anh >> "%LOG%" & exit /b 1)
goto :run_send
:send
echo Da co ket qua hom nay, bo qua buoc tao anh >> "%LOG%"
:run_send
python send_chat.py >> "%LOG%" 2>&1 || (echo LOI khi gui anh >> "%LOG%" & exit /b 1)
echo Xong >> "%LOG%"

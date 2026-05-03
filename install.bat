@echo off
chcp 65001 >nul
echo ========================================
echo   网络设备管理器 - 安装依赖
echo ========================================
echo.

echo [1/2] 升级 pip...
python -m pip install --upgrade pip

echo.
echo [2/2] 安装依赖包...
pip install -r requirements.txt

echo.
echo ========================================
echo   安装完成！
echo ========================================
pause
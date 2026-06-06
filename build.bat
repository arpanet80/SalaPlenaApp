@echo off
echo ============================================
echo  Sala Plena App - Script de Build
echo ============================================
echo.

cd /d "C:\Proyectos2024\salaplena_app"

echo [1/5] Activando entorno virtual...
call venv\Scripts\activate.bat

echo [2/5] Instalando dependencias...
pip install -r requirements-dev.txt

echo [3/5] Limpiando build anterior...
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul

echo [4/5] Ejecutando PyInstaller...
python -m PyInstaller SalaPlenaApp.spec --clean

echo.
echo [5/5] Copiando archivos externos...

:: Crear carpetas (no importa si ya existen)
mkdir "dist\SalaPlenaApp\config" 2>nul
mkdir "dist\SalaPlenaApp\assets" 2>nul
mkdir "dist\SalaPlenaApp\data" 2>nul
mkdir "dist\SalaPlenaApp\logs" 2>nul
mkdir "dist\SalaPlenaApp\local" 2>nul

:: Copiar archivos (forzar sobrescritura)
copy /Y "config\config.yaml" "dist\SalaPlenaApp\config\config.yaml" >nul
copy /Y "assets\icon.ico" "dist\SalaPlenaApp\assets\icon.ico" >nul

echo [OK] Archivos copiados a dist\SalaPlenaApp\

echo.
echo ============================================
echo  Build completado!
echo  Ejecutable: dist\SalaPlenaApp\SalaPlenaApp.exe
echo ============================================


echo [6/6] Compilando instalador con Inno Setup...
"C:\Program Files\Inno Setup 7\ISCC.exe" setup.iss


pause


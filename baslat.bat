@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title FisOku

if exist ".venv\kuruldu.txt" goto calistir

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo.
  echo  Python bulunamadi. https://www.python.org/downloads/ adresinden kur,
  echo  kurulumda "Add python.exe to PATH" kutusunu isaretle ve bu dosyayi tekrar ac.
  echo.
  pause
  exit /b 1
)

echo.
echo  Ilk kurulum yapiliyor. Internet hizina gore birkac dakika surebilir...
echo.
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv || goto hata
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto hata
echo tamam> ".venv\kuruldu.txt"

:calistir
".venv\Scripts\python.exe" -X utf8 calistir.py %*
if errorlevel 1 goto hata
exit /b 0

:hata
echo.
echo  Bir sorun cikti. Yukaridaki mesaji kontrol et ve tekrar dene.
echo.
if not defined FISOKU_SESSIZ pause
exit /b 1

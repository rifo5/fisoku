@echo off
chcp 65001 >nul
title FisOku - telefon izni
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0araclar\telefon-izni.ps1" %*
if not defined FISOKU_SESSIZ pause

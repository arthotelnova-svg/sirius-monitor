@echo off
cd /d "C:\Users\User\.claude\Sirius_project"
set PYTHONIOENCODING=utf-8

:: Монитор уже запущен через Планировщик задач (SiriusMonitor).
:: Это окно показывает только консольный дашборд.
title Sirius Dashboard
python sirius_console.py

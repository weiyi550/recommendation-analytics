@echo off
cd /d "%~dp0"
echo [1/3] Fund backtest
python fund\far.py > fund\log.txt || goto fail
set OPENBLAS_NUM_THREADS=1
python fund\compare.py > fund\compare-log.txt || goto fail
echo [2/3] Exposure analysis
python ads\run.py > ads\log.txt || goto fail
echo [3/3] Check and rebuild
python build.py || goto fail
echo PASS - open Demo.html or refresh it.
pause
exit /b
:fail
echo Failed. Use Backup.pdf
pause


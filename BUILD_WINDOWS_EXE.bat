@echo off
setlocal
title Universal Video Downloader V3 - Build

echo ==========================================
echo  Universal Video Downloader V3
echo  Windows EXE Builder
echo ==========================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Open Anaconda Prompt and activate torch-cu124.
    pause
    exit /b 1
)

echo [1/4] Installing build dependencies...
python -m pip install --upgrade pip
if errorlevel 1 goto :error
python -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo.
echo [2/4] Checking FFmpeg...
where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo FFmpeg was not found on PATH.
    echo Add your FFmpeg bin folder to PATH, then reopen this window.
    pause
    exit /b 1
)

echo.
echo [3/4] Building the Windows application...
python -m PyInstaller --noconfirm --clean --windowed --onedir --name "UniversalVideoDownloader" --collect-all yt_dlp --collect-all certifi --collect-all websockets Universal_Video_Downloader_V3.py
if errorlevel 1 goto :error

echo.
echo [4/4] Copying FFmpeg into the application folder...
if not exist "dist\UniversalVideoDownloader\ffmpeg" mkdir "dist\UniversalVideoDownloader\ffmpeg"
for /f "delims=" %%P in ('where ffmpeg') do (
    copy /Y "%%P" "dist\UniversalVideoDownloader\ffmpeg\ffmpeg.exe" >nul
    goto :ffmpeg_done
)
:ffmpeg_done
for /f "delims=" %%P in ('where ffprobe') do (
    copy /Y "%%P" "dist\UniversalVideoDownloader\ffmpeg\ffprobe.exe" >nul
    goto :ffprobe_done
)
:ffprobe_done

echo.
echo ==========================================
echo BUILD COMPLETE
echo ==========================================
echo Your application is here:
echo dist\UniversalVideoDownloader\UniversalVideoDownloader.exe
echo.
echo Keep the complete UniversalVideoDownloader folder together.
echo Create a desktop shortcut to the EXE if you want.
echo Node.js must remain installed and available on PATH for YouTube JS support.
echo.
pause
exit /b 0

:error
echo.
echo BUILD FAILED. Read the error messages above.
pause
exit /b 1

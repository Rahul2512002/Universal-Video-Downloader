# Universal Video Downloader V3

## What is included
- Dark Tkinter desktop interface
- URL preview (title, creator, duration, thumbnail when Pillow is installed)
- Queue-based downloads
- Quality choices up to 2160p when the source provides it
- Download progress, speed and estimated time remaining
- FFmpeg merging and MP3 extraction
- Persistent JSON download history

## Build a Windows app folder
1. Extract this ZIP to a normal folder, for example `D:\\UniversalVideoDownloaderV3`.
2. Open Anaconda Prompt.
3. Run:
   ```cmd
   conda activate torch-cu124
   cd /d D:\\UniversalVideoDownloaderV3
   ```
4. Confirm these commands work:
   ```cmd
   python --version
   node --version
   ffmpeg -version
   ffprobe -version
   ```
5. Run:
   ```cmd
   BUILD_WINDOWS_EXE.bat
   ```
6. When it finishes, launch:
   `dist\\UniversalVideoDownloader\\UniversalVideoDownloader.exe`

Keep the entire `UniversalVideoDownloader` folder together. Create a desktop shortcut to the EXE if desired.

## Notes
- This build script creates a Windows **onedir** application folder, not a single-file installer.
- The EXE is built on your Windows PC; a Windows executable cannot be reliably compiled in this Linux-based file-generation environment.
- Node.js must remain installed and available on PATH for yt-dlp's YouTube JavaScript support.
- FFmpeg and FFprobe are copied into the application folder by the build script.
- Pause/resume and simultaneous parallel downloads are not implemented in this V3 build. The queue runs sequentially and supports cancellation.
- Download only content you own or are authorized to save. Platform access and terms may restrict downloads.

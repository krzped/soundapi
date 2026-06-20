import yt_dlp


class DownloadError(Exception):
    pass


def download_audio(url: str, output_path: str) -> str:
    """
    Downloads audio from URL and converts to WAV via ffmpeg.
    output_path: base path WITHOUT extension — yt-dlp writes <output_path>.wav.
    Returns the track title.
    Raises DownloadError on any yt-dlp failure (private video, geo-block, bad URL, etc.).
    """
    opts = {
        "format": "bestaudio/best",
        "outtmpl": output_path,
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "wav",
        }],
        "quiet": True,
        "no_warnings": True,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            return info.get("title") or "Unknown"
    except yt_dlp.utils.YoutubeDLError as exc:
        raise DownloadError(str(exc)) from exc

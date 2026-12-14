package app.xsave;

import java.util.List;

public final class DownloadPolicy {
    private DownloadPolicy() {}
    // No resolution ceiling or MP4-only filter: neither may lower source quality.
    public static List<String> arguments() {
        return java.util.Arrays.asList("--ignore-config", "--no-cache-dir", "--no-mtime",
            "--yes-playlist", "--no-abort-on-error", "--newline",
            "--format", "bestvideo*+bestaudio/best",
            "--format-sort-force", "--format-sort", "res,fps,br",
            "--merge-output-format", "mp4/mkv",
            "--write-info-json", "--no-write-playlist-metafiles",
            "--socket-timeout", "25", "--retries", "3",
            "--fragment-retries", "3", "--abort-on-unavailable-fragments",
            "--concurrent-fragments", "3", "--restrict-filenames");
    }
}




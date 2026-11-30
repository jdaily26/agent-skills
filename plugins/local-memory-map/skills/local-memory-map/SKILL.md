---
name: local-memory-map
description: Build a searchable local map of selected Markdown notes by topic, relationship or date.
---

# Connect Your Notes

Resolve the folder of notes the user wants to explore and a private HTML output path. Run the included Python 3 script from the plugin root. Supply the requested topic as the initial query.

    python3 scripts/build_map.py --notes ./notes --output ./memory-map.html --query "design"

Open the resulting HTML locally. Search matches headings, excerpts and paths. Choose a date for a time-specific lens. Dated filenames determine note dates where available, followed by file modification dates. Select a result to see its excerpt, source file and line. Dashed edges indicate shared terms across files. Use Overview to reset and rerun the command to refresh after editing notes.

The generated HTML embeds excerpts and relative paths from the chosen folder. Keep it local unless the user explicitly approves sharing it. Select notes intended for indexing. Hidden folders, symbolic links, session and transcript folders and common sensitive filenames are skipped. Review the input folder for personal material stored under ordinary filenames.

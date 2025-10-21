# Sora Video Generator

A simple CLI tool to generate videos using OpenAI's Sora API.

## Setup

1. Install dependencies:
```bash
uv sync
```

2. Set your OpenAI API key:
```bash
export OPENAI_API_KEY="your-api-key-here"
```

Or create a `.env` file:
```
OPENAI_API_KEY=your-api-key-here
```

## Usage

### Generate a video with a custom prompt:
```bash
uv run run_sora.py --prompt "A serene sunset over the ocean with dolphins jumping"
```

Or use the short form:
```bash
uv run run_sora.py -p "A serene sunset over the ocean with dolphins jumping"
```

### Generate a video from a prompt file:
```bash
uv run run_sora.py --prompt-file prompt.txt
```

Or use the short form:
```bash
uv run run_sora.py -f prompt.txt
```

### Generate multiple videos in parallel:
```bash
uv run run_sora.py --prompt "A serene sunset over the ocean" --count 3
```

Or use the short form:
```bash
uv run run_sora.py -p "A serene sunset over the ocean" -n 3
```

### Generate a video from an image:
```bash
uv run run_sora.py --prompt "Bring this image to life" --image path/to/image.jpg
```

Or use the short form:
```bash
uv run run_sora.py -p "Bring this image to life" -i path/to/image.jpg
```

### Create a video continuation (multi-take):
```bash
uv run run_sora.py --prompt "Continue the scene with a dramatic ending" --video path/to/video.mp4
```

### Generate a video with the default prompt:
```bash
uv run run_sora.py
```

### Poll an existing video by ID:
```bash
uv run run_sora.py --video-id video_abc123
```

Or use the short form:
```bash
uv run run_sora.py -v video_abc123
```

## How it works

1. Creates a video generation request using the Sora API
2. Polls the video status every 5 seconds until completion
3. Downloads the completed video as an MP4 file

## Output

Videos are saved with AI-generated filenames based on the prompt (e.g., `serene_ocean_sunset.mp4`). When generating multiple videos, they're numbered (e.g., `serene_ocean_sunset_1.mp4`, `serene_ocean_sunset_2.mp4`).

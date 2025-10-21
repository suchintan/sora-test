import os
import sys
import time
import argparse
import re
import cv2
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from openai import OpenAI

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def generate_filename_from_prompt(prompt):
    """Generate a short filename summary using GPT-4o-mini."""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Generate a short, descriptive filename (2-4 words, snake_case) for this video prompt. Only output the filename without .mp4 extension."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=20
        )
        filename = response.choices[0].message.content.strip()
        # Clean up the filename
        filename = re.sub(r'[^\w\s-]', '', filename)
        filename = re.sub(r'[-\s]+', '_', filename)
        return filename.lower()
    except Exception as e:
        print(f"Error generating filename: {e}")
        # Fallback to sanitized prompt
        filename = re.sub(r'[^\w\s-]', '', prompt)
        filename = re.sub(r'[-\s]+', '_', filename)
        return filename[:50].strip('_').lower()

def download_video(video_id, output_path):
    """Download the completed video."""
    print(f"Downloading video to {output_path}...")
    video_content = client.videos.download_content(video_id)
    with open(output_path, "wb") as f:
        f.write(video_content.read())
    print(f"✓ Video saved to {output_path}")

def poll_video(video_id, prompt=None, index=None, image_path=None, video_path=None):
    """Poll for video completion status."""
    # Ensure only one input type is provided
    if image_path and video_path:
        raise ValueError("Cannot provide both image and video. Please provide only one.")

    video_label = f"Video {index}" if index is not None else f"Video {video_id}"
    print(f"Polling {video_label}: {video_id}")
    while True:
        video = client.videos.retrieve(video_id)
        print(f"[{video_label}] Status: {video.status}, Progress: {video.progress}")

        if video.status == "completed":
            print(f"\n✓ {video_label} completed!")
            if prompt:
                filename = generate_filename_from_prompt(prompt)
                # Add index suffix if multiple videos
                if index is not None:
                    output_path = f"{filename}_{index}.mp4"
                else:
                    output_path = f"{filename}.mp4"
            else:
                output_path = f"{video_id}.mp4"
            download_video(video_id, output_path)

            # If image_path or video_path is provided, create continuation video
            if image_path or video_path:
                if image_path:
                    print(f"\nCreating continuation video using {image_path} as first frame...")
                else:
                    print(f"\nCreating continuation video using last frame from {video_path}...")
                continuation_prompt = prompt if prompt else input("Enter prompt for continuation video: ").strip()
                continuation_video_id = create_video(continuation_prompt, image_path=image_path, video_path=video_path)
                # Recursively poll the continuation video
                return poll_video(continuation_video_id, continuation_prompt, index)

            return True
        elif video.status == "failed":
            print(f"\n✗ {video_label} failed: {video.error}")
            return False

        time.sleep(5)

def resize_image(image_path, width, height):
    """Resize an image to the specified dimensions."""
    print(f"Resizing image {image_path} to {width}x{height}...")
    img = cv2.imread(image_path)
    if img is None:
        raise Exception(f"Failed to read image: {image_path}")

    resized = cv2.resize(img, (width, height))

    # Save to temporary file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.jpg')
    cv2.imwrite(temp_file.name, resized)
    print(f"✓ Image resized and saved to: {temp_file.name}")
    return temp_file.name

def extract_last_frame(video_path):
    """Extract the last frame from a video file."""
    print(f"Extracting last frame from video: {video_path}")
    cap = cv2.VideoCapture(video_path)

    # Get total number of frames
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # Set position to last frame
    cap.set(cv2.CAP_PROP_POS_FRAMES, total_frames - 1)

    # Read the last frame
    ret, frame = cap.read()
    cap.release()

    if not ret:
        raise Exception("Failed to extract last frame from video")

    # Save frame to temporary file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.jpg')
    cv2.imwrite(temp_file.name, frame)
    print(f"✓ Last frame extracted to: {temp_file.name}")
    return temp_file.name

def upload_file(file_path):
    """Upload a file (image or video) to OpenAI."""
    print(f"Uploading file: {file_path}")
    with open(file_path, "rb") as f:
        file_obj = client.files.create(file=f, purpose="vision")
    print(f"File uploaded: {file_obj.id}")
    return file_obj.id

def create_video(prompt, image_path=None, video_path=None):
    """Create a new video with the given prompt and optional image/video input."""
    # Ensure only one input type is provided
    if image_path and video_path:
        raise ValueError("Cannot provide both image and video. Please provide only one.")

    params = {
        "model": "sora-2-pro",
        "prompt": prompt,
        "size": "1280x720",
        "seconds": "8",
    }

    # Parse size from params
    width, height = map(int, params["size"].split("x"))

    temp_frame_path = None
    temp_resized_path = None
    try:
        if image_path:
            print(f"Creating video with prompt: {prompt} (using image: {image_path})")
            # Resize image to match video dimensions
            temp_resized_path = resize_image(image_path, width, height)
            with open(temp_resized_path, "rb") as f:
                params["input_reference"] = f
                response = client.videos.create(**params)
        elif video_path:
            print(f"Creating video continuation with prompt: {prompt} (using video: {video_path})")
            # Extract last frame from video
            temp_frame_path = extract_last_frame(video_path)
            with open(temp_frame_path, "rb") as f:
                params["input_reference"] = f
                response = client.videos.create(**params)
        else:
            print(f"Creating video with prompt: {prompt}")
            response = client.videos.create(**params)
        print(f"Video created: {response.id}")
        print(f"Initial status: {response.status}\n")
        return response.id
    finally:
        # Clean up temporary files
        if temp_frame_path and os.path.exists(temp_frame_path):
            os.unlink(temp_frame_path)
        if temp_resized_path and os.path.exists(temp_resized_path):
            os.unlink(temp_resized_path)

def create_and_poll_video(prompt, index=None, image_path=None, video_path=None):
    """Create a video and poll until completion."""
    video_id = create_video(prompt, image_path, video_path)
    return poll_video(video_id, prompt, index)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate videos using OpenAI Sora")
    parser.add_argument("--prompt", "-p", type=str, help="Prompt for video generation")
    parser.add_argument("--prompt-file", "-f", type=str, help="Path to text file containing the prompt")
    parser.add_argument("--video-id", "-v", type=str, help="Poll existing video by ID")
    parser.add_argument("--count", "-n", type=int, default=1, help="Number of videos to generate in parallel (default: 1)")
    parser.add_argument("--image", "-i", type=str, help="Path to input image file")
    parser.add_argument("--video", type=str, help="Path to input video file for continuation")

    args = parser.parse_args()

    # Load prompt from file if specified
    prompt = args.prompt
    if args.prompt_file:
        with open(args.prompt_file, "r") as f:
            prompt = f.read().strip()
        print(f"Loaded prompt from {args.prompt_file}")

    if args.video_id:
        # Poll existing video
        if args.image and args.video:
            print("Error: Cannot provide both --image and --video. Please provide only one.")
            sys.exit(1)
        poll_video(args.video_id, prompt, image_path=args.image, video_path=args.video)
    elif prompt:
        if args.count > 1:
            # Generate multiple videos in parallel
            print(f"Creating {args.count} videos in parallel...")
            with ThreadPoolExecutor(max_workers=args.count) as executor:
                futures = [executor.submit(create_and_poll_video, prompt, i+1, args.image, args.video) for i in range(args.count)]
                for future in as_completed(futures):
                    try:
                        future.result()
                    except Exception as e:
                        print(f"Error: {e}")
            print(f"\n✓ All {args.count} videos completed!")
        else:
            # Create single video
            video_id = create_video(prompt, args.image, args.video)
            poll_video(video_id, prompt)
    else:
        # Interactive mode - prompt user for input
        print("No arguments provided. Entering interactive mode.\n")

        # Ask if polling existing video or creating new
        choice = input("Do you want to (1) poll existing video or (2) create new video? [1/2]: ").strip()

        if choice == "1":
            video_id = input("Enter video ID: ").strip()

            # Ask for continuation input (image or video)
            continuation_choice = input("Do you want to create a continuation? (1) No, (2) Use image as first frame, (3) Use video last frame [1/2/3]: ").strip()

            if continuation_choice == "2":
                image_path = input("Image path: ").strip()
                prompt_input = input("Prompt (or path to .txt file): ").strip()
                if prompt_input.endswith('.txt') and os.path.exists(prompt_input):
                    with open(prompt_input, "r") as f:
                        prompt = f.read().strip()
                    print(f"Loaded prompt from {prompt_input}")
                else:
                    prompt = prompt_input
                poll_video(video_id, prompt, image_path=image_path)
            elif continuation_choice == "3":
                video_path = input("Video path: ").strip()
                prompt_input = input("Prompt (or path to .txt file): ").strip()
                if prompt_input.endswith('.txt') and os.path.exists(prompt_input):
                    with open(prompt_input, "r") as f:
                        prompt = f.read().strip()
                    print(f"Loaded prompt from {prompt_input}")
                else:
                    prompt = prompt_input
                poll_video(video_id, prompt, video_path=video_path)
            else:
                poll_video(video_id)
        else:
            prompt = input("Enter prompt: ").strip()
            if not prompt:
                print("Error: Prompt cannot be empty")
                sys.exit(1)

            # Save prompt to file with AI-generated filename
            prompt_filename = generate_filename_from_prompt(prompt)
            prompt_file_path = f"{prompt_filename}.txt"
            with open(prompt_file_path, "w") as f:
                f.write(prompt)
            print(f"✓ Prompt saved to: {prompt_file_path}\n")

            image_path = input("Image path (optional, press Enter to skip): ").strip() or None
            video_path = input("Video path for continuation (optional, press Enter to skip): ").strip() or None
            count_str = input("Number of videos to generate [1]: ").strip()
            count = int(count_str) if count_str else 1

            if count > 1:
                print(f"\nCreating {count} videos in parallel...")
                with ThreadPoolExecutor(max_workers=count) as executor:
                    futures = [executor.submit(create_and_poll_video, prompt, i+1, image_path, video_path) for i in range(count)]
                    for future in as_completed(futures):
                        try:
                            future.result()
                        except Exception as e:
                            print(f"Error: {e}")
                print(f"\n✓ All {count} videos completed!")
            else:
                video_id = create_video(prompt, image_path, video_path)
                poll_video(video_id, prompt)

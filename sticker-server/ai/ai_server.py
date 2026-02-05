from fastapi import FastAPI, UploadFile, File
from fastapi.responses import FileResponse
from rembg import remove, new_session
from PIL import Image, ImageFilter
import io
import uuid
import os
import time

app = FastAPI()

# LOAD MODEL ONCE (IMPORTANT 🔥)
session = new_session("u2netp")

def trim_transparent(image):
    """
    Removes empty transparent borders using alpha channel bounding box.
    Returns cropped RGBA image.
    """
    # Ensure image is in RGBA mode
    if image.mode != 'RGBA':
        image = image.convert('RGBA')
    
    # Get the alpha channel
    alpha = image.split()[-1]
    
    # Get bounding box of non-transparent pixels
    bbox = alpha.getbbox()
    
    # If image is completely transparent, return original
    if bbox is None:
        return image
    
    # Crop to bounding box
    return image.crop(bbox)

def center_on_square(image):
    """
    Creates a square transparent canvas and pastes image centered.
    Returns RGBA image.
    """
    # Ensure image is in RGBA mode
    if image.mode != 'RGBA':
        image = image.convert('RGBA')
    
    # Get image dimensions
    width, height = image.size
    
    # Calculate square size (max dimension)
    square_size = max(width, height)
    
    # Create transparent square canvas
    canvas = Image.new('RGBA', (square_size, square_size), (0, 0, 0, 0))
    
    # Calculate position to center image
    x = (square_size - width) // 2
    y = (square_size - height) // 2
    
    # Paste image on canvas
    canvas.paste(image, (x, y), image)
    
    return canvas

def resize_sticker(image, max_size=512):
    """
    Fits image inside max_size x max_size preserving aspect ratio.
    Uses high quality resampling (LANCZOS).
    Returns RGBA image.
    """
    # Ensure image is in RGBA mode
    if image.mode != 'RGBA':
        image = image.convert('RGBA')
    
    width, height = image.size
    
    # If image already fits, return as-is
    if width <= max_size and height <= max_size:
        return image
    
    # Calculate scaling factor to fit within max_size
    scale = min(max_size / width, max_size / height)
    new_width = int(width * scale)
    new_height = int(height * scale)
    
    # Resize with high quality resampling
    return image.resize((new_width, new_height), Image.Resampling.LANCZOS)

def smooth_edges(image, blur_radius=1.5):
    """
    Slightly blurs alpha channel using gaussian blur to soften cutout edges.
    Returns RGBA image with smoothed edges.
    """
    # Ensure image is in RGBA mode
    if image.mode != 'RGBA':
        image = image.convert('RGBA')
    
    # Split channels
    r, g, b, alpha = image.split()
    
    # Apply gaussian blur to alpha channel only
    alpha_blurred = alpha.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    
    # Merge channels back
    return Image.merge('RGBA', (r, g, b, alpha_blurred))

def save_optimized_png(image, path, colors=256):
    """
    Fast PNG save with palette mode for quick response.
    Prioritizes speed over file size.
    """
    # Ensure image is in RGBA mode
    if image.mode != 'RGBA':
        image = image.convert('RGBA')
    
    # Direct conversion to palette mode with alpha
    # Faster than multiple conversions
    palette_img = image.quantize(colors=colors, method=Image.Quantize.FASTOCTREE)
    palette_img = palette_img.convert('RGBA')
    
    # Restore original alpha channel
    palette_img.putalpha(image.split()[3])
    
    # Save with low compression for speed
    palette_img.save(path, 'PNG', compress_level=1)

@app.post("/remove-bg")
async def remove_background(file: UploadFile = File(...)):
    start_total = time.time()
    
    # Step 1: Read and load image
    step_start = time.time()
    input_bytes = await file.read()
    input_image = Image.open(io.BytesIO(input_bytes)).convert("RGBA")
    print(f"✓ Load image: {time.time() - step_start:.3f}s")
    
    # Step 2: Remove background
    step_start = time.time()
    output = remove(input_image, session=session)
    print(f"✓ Remove background: {time.time() - step_start:.3f}s")
    
    # Step 3: Smooth edges
    step_start = time.time()
    output = smooth_edges(output)
    print(f"✓ Smooth edges: {time.time() - step_start:.3f}s")
    
    # Step 4: Trim transparent borders
    step_start = time.time()
    output = trim_transparent(output)
    print(f"✓ Trim transparent: {time.time() - step_start:.3f}s")
    
    # Step 5: Center on square canvas
    step_start = time.time()
    output = center_on_square(output)
    print(f"✓ Center on square: {time.time() - step_start:.3f}s")
    
    # Step 6: Resize to 512x512 max
    step_start = time.time()
    output = resize_sticker(output)
    print(f"✓ Resize sticker: {time.time() - step_start:.3f}s")
    
    # Step 7: Save optimized PNG
    step_start = time.time()
    output_path = f"temp_{uuid.uuid4()}.png"
    save_optimized_png(output, output_path)
    print(f"✓ Save optimized PNG: {time.time() - step_start:.3f}s")
    
    total_time = time.time() - start_total
    print(f"\n🎉 Total processing time: {total_time:.3f}s\n")

    return FileResponse(output_path)

import pygame
import random
import sys
from pathlib import Path
from datetime import datetime
from PIL import Image, ImageOps

# ==========================================
# CONFIGURATION
# ==========================================

TILE_SIZE_PERCENT = 20

MOSAIC_COLOR = (40, 40, 40)
BACKGROUND_COLOR = (15, 15, 15)
TEXT_COLOR = (255, 255, 255)

# Automatic reveal settings
AUTO_REVEAL_DEFAULT = False
AUTO_REVEAL_INTERVAL = 5
AUTO_REVEAL_TILES = 3

MIN_AUTO_TILES = 1
MAX_AUTO_TILES = 100

AUTO_REVEAL_INTERVAL_MS = AUTO_REVEAL_INTERVAL * 1000

# Keyboard controls
REVEAL_KEY = pygame.K_SPACE
REVEAL_ALL_KEY = pygame.K_r
NEXT_KEY = pygame.K_n
TIMER_KEY = pygame.K_t
QUIT_KEY = pygame.K_ESCAPE

SUPPORTED_FORMATS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp"
}

# ==========================================
# APPLICATION DIRECTORY
# ==========================================

if getattr(sys, "frozen", False):
    APPLICATION_FOLDER = Path(sys.executable).parent
else:
    APPLICATION_FOLDER = Path(__file__).parent

IMAGE_FOLDER = APPLICATION_FOLDER / "images"

# ==========================================
# INITIALIZATION
# ==========================================

pygame.init()

display_info = pygame.display.Info()

WINDOW_WIDTH = display_info.current_w
WINDOW_HEIGHT = display_info.current_h

screen = pygame.display.set_mode(
    (WINDOW_WIDTH, WINDOW_HEIGHT),
    pygame.FULLSCREEN
)

pygame.display.set_caption("Mosaic Reveal Game")
pygame.mouse.set_visible(False)

clock = pygame.time.Clock()
font = pygame.font.Font(None, 30)

# ==========================================
# LOAD IMAGE LIST
# ==========================================

if IMAGE_FOLDER.exists():
    images = [
        file for file in IMAGE_FOLDER.iterdir()
        if file.is_file()
        and file.suffix.lower() in SUPPORTED_FORMATS
    ]
else:
    images = []

random.shuffle(images)

total_images = len(images)

current_image = None
image_rect = None
remaining_tiles = []

image_number = 0
fully_revealed = False

# Date of current photograph
current_photo_date = "Date unknown"

# Timer settings
auto_reveal_enabled = AUTO_REVEAL_DEFAULT
auto_reveal_tiles = AUTO_REVEAL_TILES

last_reveal_time = pygame.time.get_ticks()


# ==========================================
# READ PHOTO CAPTURE DATE
# ==========================================

def get_photo_date(image):

    try:
        exif = image.getexif()

        # DateTimeOriginal (EXIF tag 36867)
        # Usually stored inside the EXIF subdirectory
        exif_details = exif.get_ifd(34665)

        date_string = (
            exif_details.get(36867)
            or exif.get(36867)
        )

        if not date_string:
            return "Date unknown"

        if isinstance(date_string, bytes):
            date_string = date_string.decode(
                "utf-8", errors="ignore"
            )

        # Standard EXIF format:
        # YYYY:MM:DD HH:MM:SS
        date = datetime.strptime(
            date_string.strip(),
            "%Y:%m:%d %H:%M:%S"
        )

        return date.strftime("%d.%m.%Y")

    except (ValueError, TypeError, AttributeError, OSError):
        return "Date unknown"


# ==========================================
# RESET TIMER
# ==========================================

def reset_timer():
    global last_reveal_time
    last_reveal_time = pygame.time.get_ticks()


# ==========================================
# LOAD NEXT IMAGE
# ==========================================

def load_next_image():

    global current_image
    global image_rect
    global remaining_tiles
    global image_number
    global fully_revealed
    global current_photo_date

    fully_revealed = False
    reset_timer()

    while images:

        image_path = images.pop()

        try:
            # Open using Pillow for EXIF support
            with Image.open(image_path) as pil_image:

                # Read date BEFORE image transformations
                photo_date = get_photo_date(pil_image)

                # Correct EXIF orientation
                corrected_image = ImageOps.exif_transpose(
                    pil_image
                )

                corrected_image = corrected_image.convert("RGB")

                # Convert Pillow image to Pygame surface
                image = pygame.image.fromstring(
                    corrected_image.tobytes(),
                    corrected_image.size,
                    "RGB"
                ).convert()

        except (OSError, ValueError, pygame.error):
            print(f"Could not load: {image_path}")
            continue

        current_photo_date = photo_date
        image_number += 1

        # ==================================
        # RESIZE WITHOUT CROPPING
        # ==================================

        original_width, original_height = image.get_size()

        scale = min(
            WINDOW_WIDTH / original_width,
            WINDOW_HEIGHT / original_height
        )

        new_width = max(
            1,
            round(original_width * scale)
        )

        new_height = max(
            1,
            round(original_height * scale)
        )

        current_image = pygame.transform.smoothscale(
            image,
            (new_width, new_height)
        )

        image_rect = current_image.get_rect(
            center=(
                WINDOW_WIDTH // 2,
                WINDOW_HEIGHT // 2
            )
        )

        # ==================================
        # CALCULATE TILE DIMENSIONS
        # ==================================

        tile_width = max(
            1,
            round(new_width * TILE_SIZE_PERCENT / 100)
        )

        tile_height = max(
            1,
            round(new_height * TILE_SIZE_PERCENT / 100)
        )

        # ==================================
        # CREATE MOSAIC
        # ==================================

        remaining_tiles = []

        for y in range(0, new_height, tile_height):

            for x in range(0, new_width, tile_width):

                actual_width = min(
                    tile_width,
                    new_width - x
                )

                actual_height = min(
                    tile_height,
                    new_height - y
                )

                tile = pygame.Rect(
                    image_rect.x + x,
                    image_rect.y + y,
                    actual_width,
                    actual_height
                )

                remaining_tiles.append(tile)

        random.shuffle(remaining_tiles)

        print(
            f"Image {image_number}/{total_images}: "
            f"{image_path.name}"
        )

        print(f"Date taken: {current_photo_date}")

        return True

    current_image = None
    image_rect = None
    remaining_tiles = []

    return False


# ==========================================
# REVEAL ONE TILE MANUALLY
# ==========================================

def reveal_tile():

    if current_image is None:
        return

    # SPACE after full reveal opens next image
    if fully_revealed:
        load_next_image()
        return

    if remaining_tiles:

        remaining_tiles.pop()
        reset_timer()

        # Keep existing manual reveal behavior
        if not remaining_tiles:
            load_next_image()


# ==========================================
# REVEAL ENTIRE IMAGE
# ==========================================

def reveal_entire_image():

    global fully_revealed

    if current_image is None:
        return

    remaining_tiles.clear()
    fully_revealed = True

    reset_timer()


# ==========================================
# TOGGLE AUTOMATIC REVEAL
# ==========================================

def toggle_auto_reveal():

    global auto_reveal_enabled

    auto_reveal_enabled = not auto_reveal_enabled
    reset_timer()


# ==========================================
# ADJUST AUTOMATIC TILE COUNT
# ==========================================

def adjust_auto_tiles(amount):

    global auto_reveal_tiles

    auto_reveal_tiles = max(
        MIN_AUTO_TILES,
        min(
            MAX_AUTO_TILES,
            auto_reveal_tiles + amount
        )
    )


# ==========================================
# UPDATE AUTOMATIC REVEAL
# ==========================================

def update_auto_reveal():

    global fully_revealed

    if not auto_reveal_enabled:
        return

    if current_image is None:
        return

    if fully_revealed:
        return

    current_time = pygame.time.get_ticks()

    elapsed = current_time - last_reveal_time

    if elapsed >= AUTO_REVEAL_INTERVAL_MS:

        tiles_to_remove = min(
            auto_reveal_tiles,
            len(remaining_tiles)
        )

        for _ in range(tiles_to_remove):
            remaining_tiles.pop()

        reset_timer()

        # Auto reveal stops at the complete image.
        # It does NOT automatically skip.
        if not remaining_tiles:
            fully_revealed = True


# ==========================================
# GET TIMER COUNTDOWN
# ==========================================

def get_timer_countdown():

    if not auto_reveal_enabled:
        return "OFF"

    if fully_revealed:
        return "PAUSED"

    if current_image is None:
        return "OFF"

    current_time = pygame.time.get_ticks()

    elapsed = current_time - last_reveal_time

    remaining_ms = max(
        0,
        AUTO_REVEAL_INTERVAL_MS - elapsed
    )

    remaining_seconds = (
        remaining_ms + 999
    ) // 1000

    return f"{remaining_seconds}s"


# ==========================================
# DRAW SCREEN
# ==========================================

def draw():

    screen.fill(BACKGROUND_COLOR)

    if current_image is None:

        if total_images == 0:
            message = "No images found in the images folder!"
        else:
            message = "All images have been shown!"

        text = font.render(
            message,
            True,
            TEXT_COLOR
        )

        screen.blit(
            text,
            text.get_rect(
                center=(
                    WINDOW_WIDTH // 2,
                    WINDOW_HEIGHT // 2
                )
            )
        )

    else:

        # Draw original image
        screen.blit(
            current_image,
            image_rect
        )

        # Draw remaining mosaic tiles
        if not fully_revealed:
            for tile in remaining_tiles:
                pygame.draw.rect(
                    screen,
                    MOSAIC_COLOR,
                    tile
                )

        # ==================================
        # INFORMATION BAR
        # ==================================

        pygame.draw.rect(
            screen,
            (20, 20, 20),
            (0, 0, WINDOW_WIDTH, 70)
        )

        if fully_revealed:
            tile_info = "FULLY REVEALED"
        else:
            tile_info = f"Remaining: {len(remaining_tiles)}"

        # Show the date only after the image is fully revealed
        if fully_revealed:
            date_info = f" | Taken: {current_photo_date}"
        else:
            date_info = ""

        info_line1 = (
            f"Image {image_number}/{total_images} | "
            f"{tile_info}"
            f"{date_info} | "
            f"Timer: {get_timer_countdown()} | "
            f"Auto Tiles: {auto_reveal_tiles} (+/-)"
        )

        # Second line: Controls
        info_line2 = (
            "SPACE: Reveal/Next | "
            "R: Reveal All | "
            "N: Next | "
            "T: Timer | "
            "ESC: Quit"
        )

        text1 = font.render(
            info_line1,
            True,
            TEXT_COLOR
        )

        text2 = font.render(
            info_line2,
            True,
            TEXT_COLOR
        )

        screen.blit(text1, (15, 7))
        screen.blit(text2, (15, 37))

    pygame.display.flip()


# ==========================================
# MAIN GAME LOOP
# ==========================================

load_next_image()

running = True

while running:

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.KEYDOWN:

            if event.key == QUIT_KEY:
                running = False

            elif event.key == REVEAL_KEY:
                if current_image is not None:
                    reveal_tile()

            elif event.key == REVEAL_ALL_KEY:
                if current_image is not None:
                    reveal_entire_image()

            elif event.key == NEXT_KEY:
                if current_image is not None:
                    load_next_image()

            elif event.key == TIMER_KEY:
                toggle_auto_reveal()

            elif event.key in (
                pygame.K_PLUS,
                pygame.K_EQUALS,
                pygame.K_KP_PLUS
            ):
                adjust_auto_tiles(1)

            elif event.key in (
                pygame.K_MINUS,
                pygame.K_KP_MINUS
            ):
                adjust_auto_tiles(-1)

    update_auto_reveal()

    draw()

    clock.tick(60)

# ==========================================
# CLEANUP
# ==========================================

pygame.quit()
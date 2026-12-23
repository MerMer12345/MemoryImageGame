import pygame
import random
import sys
import math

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
BAR_COLOR = (20, 20, 20)

# Window settings
START_FULLSCREEN = False

WINDOW_WIDTH = 1100
WINDOW_HEIGHT = 750

MIN_WINDOW_WIDTH = 320
MIN_WINDOW_HEIGHT = 240

INFO_BAR_HEIGHT = 65

# Automatic reveal settings
AUTO_REVEAL_DEFAULT = False
AUTO_REVEAL_INTERVAL = 5
AUTO_REVEAL_TILES = 3

MIN_AUTO_TILES = 1
MAX_AUTO_TILES = 100

AUTO_REVEAL_INTERVAL_MS = AUTO_REVEAL_INTERVAL * 1000

# Supported formats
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

desktop_width, desktop_height = (
    pygame.display.get_desktop_sizes()[0]
)

windowed_size = (
    min(WINDOW_WIDTH, desktop_width),
    min(WINDOW_HEIGHT, desktop_height)
)

fullscreen = START_FULLSCREEN

if fullscreen:
    screen = pygame.display.set_mode(
        (desktop_width, desktop_height),
        pygame.FULLSCREEN
    )
else:
    screen = pygame.display.set_mode(
        windowed_size,
        pygame.RESIZABLE
    )

pygame.display.set_caption("Mosaic Reveal Game")

pygame.mouse.set_visible(not fullscreen)

clock = pygame.time.Clock()

font = pygame.font.Font(None, 26)

# ==========================================
# IMAGE LIST
# ==========================================

if IMAGE_FOLDER.exists():

    images = [
        file
        for file in IMAGE_FOLDER.iterdir()
        if file.is_file()
        and file.suffix.lower() in SUPPORTED_FORMATS
    ]

else:
    images = []

random.shuffle(images)

total_images = len(images)

image_number = 0

# Original image at its original resolution
original_image = None

# Resized image for current window
current_image = None
image_rect = None

# Mosaic grid
grid_columns = max(
    1,
    math.ceil(100 / TILE_SIZE_PERCENT)
)

grid_rows = grid_columns

# Tiles are stored using grid coordinates.
# This preserves their state during resizing.
remaining_tiles = []

fully_revealed = False

current_photo_date = "Date unknown"

# ==========================================
# TIMER VARIABLES
# ==========================================

auto_reveal_enabled = AUTO_REVEAL_DEFAULT
auto_reveal_tiles = AUTO_REVEAL_TILES

last_reveal_time = pygame.time.get_ticks()


# ==========================================
# READ PHOTO DATE
# ==========================================

def get_photo_date(image):

    try:

        exif = image.getexif()

        exif_details = exif.get_ifd(34665)

        date_string = (
            exif_details.get(36867)
            or exif.get(36867)
        )

        if not date_string:
            return "Date unknown"

        if isinstance(date_string, bytes):
            date_string = date_string.decode(
                "utf-8",
                errors="ignore"
            )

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
# RESIZE CURRENT IMAGE
# ==========================================

def resize_current_image():

    global current_image
    global image_rect

    if original_image is None:
        return

    window_width, window_height = screen.get_size()

    available_width = max(1, window_width)
    available_height = max(
        1,
        window_height - INFO_BAR_HEIGHT
    )

    original_width, original_height = (
        original_image.get_size()
    )

    # Preserve original aspect ratio
    scale = min(
        available_width / original_width,
        available_height / original_height
    )

    new_width = max(
        1,
        round(original_width * scale)
    )

    new_height = max(
        1,
        round(original_height * scale)
    )

    # Always resize from the original image.
    # This avoids accumulating quality loss.
    current_image = pygame.transform.smoothscale(
        original_image,
        (new_width, new_height)
    )

    # Center in the available area below the bar
    image_rect = current_image.get_rect(
        center=(
            window_width // 2,
            INFO_BAR_HEIGHT + available_height // 2
        )
    )


# ==========================================
# GENERATE MOSAIC GRID
# ==========================================

def generate_mosaic():

    global remaining_tiles

    remaining_tiles = []

    for row in range(grid_rows):

        for column in range(grid_columns):

            remaining_tiles.append(
                (column, row)
            )

    random.shuffle(remaining_tiles)


# ==========================================
# GET TILE RECTANGLE
# ==========================================

def get_tile_rect(column, row):

    if image_rect is None:
        return pygame.Rect(0, 0, 0, 0)

    width = image_rect.width
    height = image_rect.height

    # Calculate boundaries proportionally.
    # This keeps the grid aligned when resizing.
    x1 = round(column * width / grid_columns)
    x2 = round((column + 1) * width / grid_columns)

    y1 = round(row * height / grid_rows)
    y2 = round((row + 1) * height / grid_rows)

    return pygame.Rect(
        image_rect.x + x1,
        image_rect.y + y1,
        x2 - x1,
        y2 - y1
    )


# ==========================================
# LOAD NEXT IMAGE
# ==========================================

def load_next_image():

    global original_image
    global current_image
    global image_rect
    global image_number
    global current_photo_date
    global fully_revealed
    global remaining_tiles

    fully_revealed = False

    reset_timer()

    while images:

        image_path = images.pop()

        try:

            with Image.open(image_path) as pil_image:

                photo_date = get_photo_date(pil_image)

                corrected_image = ImageOps.exif_transpose(
                    pil_image
                ).convert("RGB")

                image = pygame.image.fromstring(
                    corrected_image.tobytes(),
                    corrected_image.size,
                    "RGB"
                ).convert()

        except (OSError, ValueError, pygame.error):

            print(
                f"Could not load: {image_path}"
            )

            continue

        original_image = image
        current_photo_date = photo_date

        image_number += 1

        # Resize for the current window
        resize_current_image()

        # Create a fresh mosaic
        generate_mosaic()

        print(
            f"Image {image_number}/{total_images}: "
            f"{image_path.name}"
        )

        return True

    original_image = None
    current_image = None
    image_rect = None
    remaining_tiles = []

    return False


# ==========================================
# REVEAL MANUALLY
# ==========================================

def reveal_tile():

    if current_image is None:
        return

    # Space after complete reveal:
    # load next image
    if fully_revealed:
        load_next_image()
        return

    if remaining_tiles:

        remaining_tiles.pop()

        reset_timer()

        # Keep fully revealed image visible
        if not remaining_tiles:
            set_fully_revealed()


# ==========================================
# COMPLETE IMAGE REVEAL
# ==========================================

def set_fully_revealed():

    global fully_revealed

    remaining_tiles.clear()

    fully_revealed = True

    reset_timer()


def reveal_entire_image():

    if current_image is None:
        return

    set_fully_revealed()


# ==========================================
# TIMER CONTROLS
# ==========================================

def toggle_auto_reveal():

    global auto_reveal_enabled

    auto_reveal_enabled = not auto_reveal_enabled

    reset_timer()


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
# AUTOMATIC REVEAL
# ==========================================

def update_auto_reveal():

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

        # Do not automatically skip the image
        if not remaining_tiles:
            set_fully_revealed()


# ==========================================
# TIMER COUNTDOWN
# ==========================================

def get_timer_countdown():

    if not auto_reveal_enabled:
        return "OFF"

    if fully_revealed:
        return "PAUSED"

    if current_image is None:
        return "OFF"

    elapsed = (
        pygame.time.get_ticks()
        - last_reveal_time
    )

    remaining_ms = max(
        0,
        AUTO_REVEAL_INTERVAL_MS - elapsed
    )

    remaining_seconds = (
        remaining_ms + 999
    ) // 1000

    return f"{remaining_seconds}s"


# ==========================================
# FULLSCREEN TOGGLE
# ==========================================

def toggle_fullscreen():

    global screen
    global fullscreen
    global windowed_size

    if fullscreen:

        fullscreen = False

        screen = pygame.display.set_mode(
            windowed_size,
            pygame.RESIZABLE
        )

        pygame.mouse.set_visible(True)

    else:

        # Remember the current window dimensions
        windowed_size = screen.get_size()

        fullscreen = True

        screen = pygame.display.set_mode(
            (desktop_width, desktop_height),
            pygame.FULLSCREEN
        )

        pygame.mouse.set_visible(False)

    # Resize image but preserve revealed tiles
    resize_current_image()


# ==========================================
# FIT TEXT TO WINDOW
# ==========================================

def draw_fitted_text(text, x, y, max_width):

    if max_width <= 0:
        return

    displayed_text = text

    # Shorten text when the window is narrow
    while (
        displayed_text
        and font.size(displayed_text)[0] > max_width
    ):
        displayed_text = displayed_text[:-1]

    if displayed_text != text and len(displayed_text) > 3:
        displayed_text = displayed_text[:-3] + "..."

    rendered = font.render(
        displayed_text,
        True,
        TEXT_COLOR
    )

    screen.blit(rendered, (x, y))


# ==========================================
# DRAW APPLICATION
# ==========================================

def draw():

    window_width, window_height = screen.get_size()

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
                    window_width // 2,
                    window_height // 2
                )
            )
        )

    else:

        # ----------------------------------
        # DRAW IMAGE
        # ----------------------------------

        screen.blit(
            current_image,
            image_rect
        )

        # ----------------------------------
        # DRAW MOSAIC
        # ----------------------------------

        if not fully_revealed:

            for column, row in remaining_tiles:

                tile_rect = get_tile_rect(
                    column,
                    row
                )

                pygame.draw.rect(
                    screen,
                    MOSAIC_COLOR,
                    tile_rect
                )

        # ----------------------------------
        # INFORMATION BAR
        # ----------------------------------

        pygame.draw.rect(
            screen,
            BAR_COLOR,
            (
                0,
                0,
                window_width,
                INFO_BAR_HEIGHT
            )
        )

        if fully_revealed:

            tile_info = "FULLY REVEALED"
            date_info = f" | Taken: {current_photo_date}"

        else:

            tile_info = (
                f"Remaining: {len(remaining_tiles)}"
            )

            # Hide capture date until fully revealed
            date_info = ""

        info_line1 = (
            f"Image {image_number}/{total_images} | "
            f"{tile_info}"
            f"{date_info} | "
            f"Timer: {get_timer_countdown()} | "
            f"Auto Tiles: {auto_reveal_tiles}"
        )

        info_line2 = (
            "SPACE: Reveal/Next | "
            "R: Reveal All | "
            "N: Next | "
            "T: Timer | "
            "+/-: Auto Tiles | "
            "F11: Fullscreen | "
            "ESC: Quit"
        )

        draw_fitted_text(
            info_line1,
            10,
            7,
            window_width - 20
        )

        draw_fitted_text(
            info_line2,
            10,
            35,
            window_width - 20
        )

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

        # ----------------------------------
        # HANDLE WINDOW RESIZING
        # ----------------------------------

        elif event.type == pygame.VIDEORESIZE:

            if not fullscreen:

                resize_current_image()

        # ----------------------------------
        # KEYBOARD INPUT
        # ----------------------------------

        elif event.type == pygame.KEYDOWN:

            if event.key == pygame.K_ESCAPE:

                running = False

            elif event.key == pygame.K_F11:

                toggle_fullscreen()

            elif event.key == pygame.K_SPACE:

                reveal_tile()

            elif event.key == pygame.K_r:

                reveal_entire_image()

            elif event.key == pygame.K_n:

                if current_image is not None:
                    load_next_image()

            elif event.key == pygame.K_t:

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

    # Keep the active display dimensions in sync,
    # including window-manager resize adjustments.
    if (
        current_image is not None
        and image_rect is not None
    ):
        available_size = screen.get_size()

        if available_size != getattr(
            draw,
            "_last_window_size",
            None
        ):
            resize_current_image()
            draw._last_window_size = available_size

    update_auto_reveal()

    draw()

    clock.tick(60)

pygame.quit()
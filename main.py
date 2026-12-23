import pygame
import random
import sys
from pathlib import Path

# ==========================================
# CONFIGURATION
# ==========================================

# Mosaic tile size as a percentage
# 5  = approximately 400 tiles
# 10 = approximately 100 tiles
# 20 = approximately 25 tiles
TILE_SIZE_PERCENT = 10

MOSAIC_COLOR = (40, 40, 40)
BACKGROUND_COLOR = (15, 15, 15)
TEXT_COLOR = (255, 255, 255)

# Keyboard controls
REVEAL_KEY = pygame.K_SPACE
REVEAL_ALL_KEY = pygame.K_r
NEXT_KEY = pygame.K_n
QUIT_KEY = pygame.K_ESCAPE

SUPPORTED_FORMATS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp"
}

# ==========================================
# APPLICATION DIRECTORY
# ==========================================

# Works with Python and compiled EXE
if getattr(sys, "frozen", False):
    APPLICATION_FOLDER = Path(sys.executable).parent
else:
    APPLICATION_FOLDER = Path(__file__).parent

IMAGE_FOLDER = APPLICATION_FOLDER / "images"

# ==========================================
# INITIALIZATION - FULLSCREEN
# ==========================================

pygame.init()

# Detect monitor resolution
display_info = pygame.display.Info()

WINDOW_WIDTH = display_info.current_w
WINDOW_HEIGHT = display_info.current_h

# Start fullscreen
screen = pygame.display.set_mode(
    (WINDOW_WIDTH, WINDOW_HEIGHT),
    pygame.FULLSCREEN
)

pygame.display.set_caption("Mosaic Reveal Game")

# Hide mouse cursor
pygame.mouse.set_visible(False)

clock = pygame.time.Clock()
font = pygame.font.Font(None, 32)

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

# Shuffle all images once
# Each image is only used once per session
random.shuffle(images)

total_images = len(images)

current_image = None
image_rect = None
remaining_tiles = []

image_number = 0
fully_revealed = False

# ==========================================
# LOAD NEXT IMAGE
# ==========================================

def load_next_image():

    global current_image
    global image_rect
    global remaining_tiles
    global image_number
    global fully_revealed

    fully_revealed = False

    while images:

        image_path = images.pop()

        try:
            image = pygame.image.load(
                str(image_path)
            ).convert()

        except (pygame.error, OSError):
            print(f"Could not load: {image_path}")
            continue

        image_number += 1

        # ==================================
        # RESIZE WITHOUT CROPPING
        # ==================================

        original_width, original_height = image.get_size()

        # Maintain the original aspect ratio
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

        # High-quality scaling
        current_image = pygame.transform.smoothscale(
            image,
            (new_width, new_height)
        )

        # Center the image on screen
        image_rect = current_image.get_rect(
            center=(
                WINDOW_WIDTH // 2,
                WINDOW_HEIGHT // 2
            )
        )

        # ==================================
        # CALCULATE MOSAIC TILE SIZE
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
        # GENERATE MOSAIC TILES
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

        # Shuffle tile revealing order
        random.shuffle(remaining_tiles)

        print(
            f"Image {image_number}/{total_images}: "
            f"{image_path.name}"
        )

        print(
            f"Image resolution: "
            f"{new_width}x{new_height}"
        )

        print(
            f"Tile dimensions: "
            f"{tile_width}x{tile_height}"
        )

        print(
            f"Total mosaic tiles: "
            f"{len(remaining_tiles)}"
        )

        return True

    # ======================================
    # ALL IMAGES HAVE BEEN USED
    # ======================================

    current_image = None
    image_rect = None
    remaining_tiles = []

    return False


# ==========================================
# REVEAL ONE RANDOM TILE
# ==========================================

def reveal_tile():

    if current_image is None:
        return

    # If entire image is already visible,
    # SPACE advances to the next image
    if fully_revealed:
        load_next_image()
        return

    # Remove one random tile
    if remaining_tiles:

        remaining_tiles.pop()

        # Automatically advance when all tiles disappear
        if not remaining_tiles:
            load_next_image()


# ==========================================
# REVEAL ENTIRE IMAGE
# ==========================================

def reveal_entire_image():

    global fully_revealed

    if current_image is None:
        return

    # Remove all tiles immediately
    remaining_tiles.clear()

    # Keep image visible until SPACE or N
    fully_revealed = True


# ==========================================
# DRAW SCREEN
# ==========================================

def draw():

    screen.fill(BACKGROUND_COLOR)

    # ======================================
    # NO MORE IMAGES
    # ======================================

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

        # ==================================
        # DRAW IMAGE
        # ==================================

        screen.blit(
            current_image,
            image_rect
        )

        # ==================================
        # DRAW REMAINING MOSAIC TILES
        # ==================================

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
            (0, 0, WINDOW_WIDTH, 40)
        )

        if fully_revealed:
            tile_info = "FULLY REVEALED"
        else:
            tile_info = f"Tiles: {len(remaining_tiles)}"

        info = (
            f"Image {image_number}/{total_images} | "
            f"{tile_info} | "
            f"SPACE: Reveal / Next | "
            f"R: Reveal All | "
            f"N: Next | "
            f"ESC: Quit"
        )

        text = font.render(
            info,
            True,
            TEXT_COLOR
        )

        screen.blit(text, (15, 8))

    pygame.display.flip()


# ==========================================
# MAIN GAME LOOP
# ==========================================

load_next_image()

running = True

while running:

    for event in pygame.event.get():

        # Quit application
        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.KEYDOWN:

            # ESC - Quit
            if event.key == QUIT_KEY:
                running = False

            # SPACE - Reveal tile or next image
            elif event.key == REVEAL_KEY:

                if current_image is not None:
                    reveal_tile()

            # R - Reveal entire image
            elif event.key == REVEAL_ALL_KEY:

                if current_image is not None:
                    reveal_entire_image()

            # N - Skip to next image
            elif event.key == NEXT_KEY:

                if current_image is not None:
                    load_next_image()

    # Update display
    draw()

    # Limit FPS
    clock.tick(60)

# ==========================================
# CLEANUP
# ==========================================

pygame.quit()
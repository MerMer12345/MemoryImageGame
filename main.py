import pygame
import random
from pathlib import Path

# ==========================================
# CONFIGURATION
# ==========================================

WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 800

# Tile size as a percentage of image dimensions
# 5 = approximately 20x20 tiles
# 10 = approximately 10x10 tiles
# 20 = approximately 5x5 tiles
TILE_SIZE_PERCENT = 20

MOSAIC_COLOR = (40, 40, 40)
BACKGROUND_COLOR = (15, 15, 15)
TEXT_COLOR = (255, 255, 255)

import sys
from pathlib import Path

# Determine application location
if getattr(sys, "frozen", False):
    APPLICATION_FOLDER = Path(sys.executable).parent
else:
    APPLICATION_FOLDER = Path(__file__).parent

IMAGE_FOLDER = APPLICATION_FOLDER / "images"

REVEAL_KEY = pygame.K_SPACE
NEXT_KEY = pygame.K_n
QUIT_KEY = pygame.K_ESCAPE

SUPPORTED_FORMATS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp"
}

# ==========================================
# INITIALIZATION
# ==========================================

pygame.init()

screen = pygame.display.set_mode(
    (WINDOW_WIDTH, WINDOW_HEIGHT)
)

pygame.display.set_caption("Mosaic Reveal Game")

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

# Shuffle images to create a random order
# Each image is removed from the list when used
random.shuffle(images)

total_images = len(images)

current_image = None
image_rect = None
remaining_tiles = []
image_number = 0

# ==========================================
# LOAD NEXT IMAGE
# ==========================================

def load_next_image():

    global current_image
    global image_rect
    global remaining_tiles
    global image_number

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

        # ----------------------------------
        # RESIZE IMAGE
        # ----------------------------------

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

        # Center image in window
        image_rect = current_image.get_rect(
            center=(
                WINDOW_WIDTH // 2,
                WINDOW_HEIGHT // 2
            )
        )

        # ----------------------------------
        # CALCULATE MOSAIC TILE SIZE
        # ----------------------------------

        tile_width = max(
            1,
            round(new_width * TILE_SIZE_PERCENT / 100)
        )

        tile_height = max(
            1,
            round(new_height * TILE_SIZE_PERCENT / 100)
        )

        # ----------------------------------
        # GENERATE MOSAIC TILES
        # ----------------------------------

        remaining_tiles = []

        for y in range(0, new_height, tile_height):

            for x in range(0, new_width, tile_width):

                # Ensure tiles don't exceed image boundaries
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

        # Shuffle tiles once for random revealing
        random.shuffle(remaining_tiles)

        print(
            f"Image {image_number}/{total_images}: "
            f"{image_path.name}"
        )

        print(
            f"Image size: {new_width}x{new_height}"
        )

        print(
            f"Tile size: {tile_width}x{tile_height}"
        )

        print(
            f"Total tiles: {len(remaining_tiles)}"
        )

        return True

    # No more images available
    current_image = None
    image_rect = None
    remaining_tiles = []

    return False


# ==========================================
# REVEAL RANDOM TILE
# ==========================================

def reveal_tile():

    if not remaining_tiles:
        return

    # Remove one random tile
    # The list has already been shuffled
    remaining_tiles.pop()

    # Automatically advance when fully revealed
    if not remaining_tiles:
        load_next_image()


# ==========================================
# DRAW SCREEN
# ==========================================

def draw():

    screen.fill(BACKGROUND_COLOR)

    # --------------------------------------
    # NO MORE IMAGES
    # --------------------------------------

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

        # ----------------------------------
        # DRAW ORIGINAL IMAGE
        # ----------------------------------

        screen.blit(
            current_image,
            image_rect
        )

        # ----------------------------------
        # DRAW REMAINING MOSAIC TILES
        # ----------------------------------

        for tile in remaining_tiles:

            pygame.draw.rect(
                screen,
                MOSAIC_COLOR,
                tile
            )

        # ----------------------------------
        # INFORMATION BAR
        # ----------------------------------

        pygame.draw.rect(
            screen,
            (20, 20, 20),
            (0, 0, WINDOW_WIDTH, 40)
        )

        info = (
            f"Image {image_number}/{total_images} | "
            f"Tiles: {len(remaining_tiles)} | "
            f"SPACE: Reveal | "
            f"N: Next | ESC: Quit"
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

        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.KEYDOWN:

            # Quit application
            if event.key == QUIT_KEY:
                running = False

            # Reveal one random tile
            elif event.key == REVEAL_KEY:

                if current_image is not None:
                    reveal_tile()

            # Skip to next image
            elif event.key == NEXT_KEY:

                if current_image is not None:
                    load_next_image()

    draw()

    clock.tick(60)

pygame.quit()
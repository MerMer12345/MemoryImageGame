import pygame
import random
import sys
import math
import subprocess

from pathlib import Path
from datetime import datetime
from PIL import Image, ImageOps

# ==========================================
# CONFIGURATION
# ==========================================

APP_VERSION = "Version 3.0"
APP_NAME = "MemoryImageGame"
DEVELOPER_NAME = "MMGames"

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
ZOOM_FACTOR = 2.0
PAN_STEP = 30

# Automatic reveal settings
AUTO_REVEAL_DEFAULT = False
AUTO_REVEAL_INTERVAL =3
AUTO_REVEAL_TILES = 3

AUTO_NEXT_DEFAULT = True
AUTO_NEXT_DELAY_SECONDS = 5

MIN_AUTO_TILES = 1
MAX_AUTO_TILES = 100

AUTO_REVEAL_INTERVAL_MS = AUTO_REVEAL_INTERVAL * 1000
AUTO_NEXT_DELAY_MS = AUTO_NEXT_DELAY_SECONDS * 1000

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

DEFAULT_IMAGE_FOLDER = APPLICATION_FOLDER / "images"


def choose_image_folder():
    if sys.platform == "darwin":
        script = (
            'try\n'
            'set selectedFolder to choose folder '
            'with prompt "Bitte waehlen Sie den Ordner mit den Bildern"\n'
            'return POSIX path of selectedFolder\n'
            'on error number -128\n'
            'return ""\n'
            'end try'
        )

        try:
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=300
            )
            selected_folder = result.stdout.strip()
            if selected_folder:
                return Path(selected_folder)
        except (OSError, subprocess.TimeoutExpired):
            pass

    else:
        try:
            import tkinter as tk
            from tkinter import filedialog
        except ImportError:
            pass
        else:
            try:
                root = tk.Tk()
                root.withdraw()
                root.attributes("-topmost", True)

                selected_folder = filedialog.askdirectory(
                    title="Bitte waehlen Sie den Ordner mit den Bildern",
                    initialdir=str(DEFAULT_IMAGE_FOLDER)
                )

                root.destroy()

                if selected_folder:
                    return Path(selected_folder)
            except (RuntimeError, tk.TclError):
                pass

    return DEFAULT_IMAGE_FOLDER


IMAGE_FOLDER = choose_image_folder()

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
pygame.key.set_repeat(150, 50)

info_overlay_visible = False
info_scroll_offset = 0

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
image_history = []
history_index = -1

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
current_image_path = None
current_image_details = []
zoom_enabled = False
zoom_offset_x = 0
zoom_offset_y = 0

# ==========================================
# TIMER VARIABLES
# ==========================================

auto_reveal_enabled = AUTO_REVEAL_DEFAULT
auto_reveal_tiles = AUTO_REVEAL_TILES
auto_next_enabled = AUTO_NEXT_DEFAULT
fully_revealed_time = None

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


def get_image_details(image_path, pil_image, photo_date):

    exif = pil_image.getexif()

    try:
        exif_ifd = exif.get_ifd(34665)
    except (KeyError, OSError, TypeError, ValueError):
        exif_ifd = {}

    def exif_value(tag_id):
        value = exif.get(tag_id)
        if value in (None, ""):
            value = exif_ifd.get(tag_id)
        return value

    def exif_text(tag_id, suffix=""):
        value = exif_value(tag_id)
        if value in (None, ""):
            return ""
        if isinstance(value, bytes):
            value = value.decode("utf-8", errors="ignore").strip("\x00 ")
        else:
            value = str(value).strip()
        return f"{value}{suffix}" if value else ""

    def rational_text(tag_id, suffix):
        value = exif_value(tag_id)
        if value is None:
            return ""
        try:
            numerator = getattr(value, "numerator", None)
            denominator = getattr(value, "denominator", None)
            if numerator is not None and denominator:
                result = numerator / denominator
            else:
                result = float(value)
            return f"{result:.1f}{suffix}"
        except (TypeError, ValueError, ZeroDivisionError):
            return exif_text(tag_id, suffix)

    exif_make = exif_text(271)
    exif_model = exif_text(272)
    camera_software = exif_text(305)
    orientation = exif_text(274)
    original_datetime = exif_text(36867)
    digitized_datetime = exif_text(36868)
    exposure_time = rational_text(33434, " s")
    aperture = rational_text(33437, "")
    iso = exif_text(34855)
    focal_length = rational_text(37386, " mm")
    focal_length_35mm = exif_text(41989, " mm")
    lens_make = exif_text(42035)
    lens_model = exif_text(42036)
    exposure_program = exif_text(34850)
    metering_mode = exif_text(37383)
    flash = exif_text(37385)
    white_balance = exif_text(41987)

    gps_text = ""
    try:
        gps = exif.get_ifd(34853)

        latitude = gps.get(2)
        latitude_ref = gps.get(1)
        longitude = gps.get(4)
        longitude_ref = gps.get(3)

        def to_decimal(parts, reference):
            if not parts or len(parts) < 3:
                return None
            degrees = float(parts[0])
            minutes = float(parts[1])
            seconds = float(parts[2])
            result = degrees + minutes / 60 + seconds / 3600
            if reference in ("S", "W"):
                result = -result
            return result

        latitude_value = to_decimal(latitude, latitude_ref)
        longitude_value = to_decimal(longitude, longitude_ref)
        if latitude_value is not None and longitude_value is not None:
            gps_text = (
                f"{latitude_value:.6f}, {longitude_value:.6f}"
            )
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        gps_text = ""

    try:
        file_size = image_path.stat().st_size
        if file_size >= 1024 * 1024:
            size_text = f"{file_size / (1024 * 1024):.1f} MB"
        else:
            size_text = f"{file_size / 1024:.1f} KB"
    except OSError:
        size_text = "Unbekannt"

    camera = " / ".join(
        value for value in (exif_make, exif_model) if value
    )
    lens = " / ".join(
        value for value in (lens_make, lens_model) if value
    )

    details = [
        ("Dateiname", image_path.name),
        ("Pfad", str(image_path)),
        ("Format", pil_image.format or "Unbekannt"),
        ("Aufloesung", f"{pil_image.width} x {pil_image.height} Pixel"),
        ("Dateigroesse", size_text),
        ("Aufnahmedatum", photo_date),
        ("Kamera", camera or "Unbekannt"),
        ("Gefundene EXIF-Tags", str(len(exif))),
    ]

    optional_details = [
        ("Originaldatum", original_datetime),
        ("Digitalisiert", digitized_datetime),
        ("Software", camera_software),
        ("Ausrichtung", orientation),
        ("Belichtungszeit", exposure_time),
        ("Blende", f"f/{aperture}" if aperture else ""),
        ("ISO", iso),
        ("Brennweite", focal_length),
        ("Brennweite 35 mm", focal_length_35mm),
        ("Objektiv", lens),
        ("Belichtungsprogramm", exposure_program),
        ("Messverfahren", metering_mode),
        ("Blitz", flash),
        ("Weissabgleich", white_balance),
        ("GPS-Koordinaten", gps_text),
    ]

    details.extend(
        (label, value)
        for label, value in optional_details
        if value
    )

    return details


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
    global zoom_offset_x
    global zoom_offset_y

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

    if zoom_enabled:
        scale *= ZOOM_FACTOR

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

    image_rect.x += zoom_offset_x
    image_rect.y += zoom_offset_y

    if image_rect.width > available_width:
        image_rect.x = max(
            window_width - image_rect.width,
            min(0, image_rect.x)
        )
    else:
        image_rect.x = (
            window_width - image_rect.width
        ) // 2

    if image_rect.height > available_height:
        image_rect.y = max(
            window_height - image_rect.height,
            min(INFO_BAR_HEIGHT, image_rect.y)
        )
    else:
        image_rect.y = (
            INFO_BAR_HEIGHT
            + (available_height - image_rect.height) // 2
        )

    zoom_offset_x = (
        image_rect.x
        - (window_width - image_rect.width) // 2
    )
    zoom_offset_y = (
        image_rect.y
        - (
            INFO_BAR_HEIGHT
            + (available_height - image_rect.height) // 2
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

def load_image_path(image_path):

    global original_image
    global current_image
    global image_rect
    global current_photo_date
    global fully_revealed
    global remaining_tiles
    global current_image_path
    global current_image_details
    global zoom_enabled
    global zoom_offset_x
    global zoom_offset_y
    global fully_revealed_time

    fully_revealed = False
    fully_revealed_time = None
    zoom_enabled = False
    zoom_offset_x = 0
    zoom_offset_y = 0

    reset_timer()

    try:

        with Image.open(image_path) as pil_image:

            photo_date = get_photo_date(pil_image)
            image_details = get_image_details(
                image_path,
                pil_image,
                photo_date
            )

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

        return False

    original_image = image
    current_photo_date = photo_date
    current_image_path = image_path
    current_image_details = image_details

    resize_current_image()
    generate_mosaic()

    return True


def load_next_image():

    global image_number
    global history_index
    global original_image
    global current_image
    global image_rect
    global remaining_tiles

    if history_index + 1 < len(image_history):
        history_index += 1
        image_number = history_index + 1
        if load_image_path(image_history[history_index]):
            print(
                f"Image {image_number}/{total_images}: "
                f"{image_history[history_index].name}"
            )
            return True
        return False

    while images:
        image_path = images.pop()

        if load_image_path(image_path):
            image_history.append(image_path)
            history_index = len(image_history) - 1
            image_number = history_index + 1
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


def load_previous_image():

    global history_index
    global image_number

    if history_index <= 0:
        return False

    history_index -= 1
    image_number = history_index + 1
    if load_image_path(image_history[history_index]):
        print(
            f"Image {image_number}/{total_images}: "
            f"{image_history[history_index].name}"
        )
        return True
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
    global fully_revealed_time

    remaining_tiles.clear()

    fully_revealed = True
    fully_revealed_time = pygame.time.get_ticks()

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


def toggle_auto_next():

    global auto_next_enabled
    global fully_revealed_time

    auto_next_enabled = not auto_next_enabled

    if auto_next_enabled and fully_revealed:
        fully_revealed_time = pygame.time.get_ticks()


def adjust_auto_tiles(amount):

    global auto_reveal_tiles

    auto_reveal_tiles = max(
        MIN_AUTO_TILES,
        min(
            MAX_AUTO_TILES,
            auto_reveal_tiles + amount
        )
    )


def toggle_zoom():

    global zoom_enabled
    global zoom_offset_x
    global zoom_offset_y

    zoom_offset_x = 0
    zoom_offset_y = 0
    zoom_enabled = not zoom_enabled
    resize_current_image()


def pan_zoom(delta_x, delta_y):

    global zoom_offset_x
    global zoom_offset_y

    if not zoom_enabled or current_image is None:
        return

    zoom_offset_x += delta_x
    zoom_offset_y += delta_y
    resize_current_image()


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


def update_auto_next():

    if not auto_next_enabled or not fully_revealed:
        return

    if current_image is None or fully_revealed_time is None:
        return

    elapsed = pygame.time.get_ticks() - fully_revealed_time

    if elapsed >= AUTO_NEXT_DELAY_MS:
        load_next_image()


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


def get_auto_next_countdown():

    if not auto_next_enabled:
        return "OFF"

    if not fully_revealed or fully_revealed_time is None:
        return "--"

    remaining_ms = max(
        0,
        AUTO_NEXT_DELAY_MS
        - (pygame.time.get_ticks() - fully_revealed_time)
    )
    remaining_seconds = (remaining_ms + 999) // 1000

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
            message = f"No supported images found in: {IMAGE_FOLDER}"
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
            f"Auto Tiles: {auto_reveal_tiles} | "
            f"Auto Next: {get_auto_next_countdown()}"
        )

        info_line2 = (
            "SPACE: Reveal/Next | "
            "R: Reveal All | "
            "N: Next | "
            f"Z: Zoom ({'ON' if zoom_enabled else 'OFF'}) | "
            "Links: Vorheriges Bild | "
            "Oben/Unten/Rechts: Ausschnitt | "
            "I: Bildinfos | "
            "T: Timer | "
            "C: Auto Next | "
            "+/-: Auto Tiles | "
            "F11: Fullscreen | "
            "ESC: Quit"
        )

        draw_fitted_text(
            info_line1,
            10,
            7,
            max(
                1,
                window_width - 260
            )
        )

        draw_fitted_text(
            info_line2,
            10,
            35,
            max(
                1,
                window_width - 260
            )
        )

    app_name_text = font.render(
        APP_NAME,
        True,
        TEXT_COLOR
    )
    app_name_rect = app_name_text.get_rect(
        top=7,
        right=window_width - 10
    )
    screen.blit(
        app_name_text,
        app_name_rect
    )

    developer_text = font.render(
        f"{DEVELOPER_NAME} | {APP_VERSION}",
        True,
        TEXT_COLOR
    )
    developer_rect = developer_text.get_rect(
        top=35,
        right=window_width - 10
    )
    screen.blit(
        developer_text,
        developer_rect
    )

    draw_info_overlay()
    pygame.display.flip()


# ==========================================
# DRAW INFORMATION OVERLAY
# ==========================================

def draw_info_overlay():

    if not info_overlay_visible:
        return

    window_width, window_height = screen.get_size()
    panel_width = max(1, min(980, window_width - 40))
    panel_height = max(1, min(700, window_height - 40))
    info_surface = pygame.Surface((panel_width, panel_height))

    info_surface.fill(BAR_COLOR)

    title = font.render(
        "Weitere Bildinformationen",
        True,
        TEXT_COLOR
    )
    info_surface.blit(title, title.get_rect(topleft=(20, 15)))

    y = 55 - info_scroll_offset

    if current_image is None:
        lines = [("Status", "Kein Bild geladen")]
    else:
        lines = current_image_details

    for label, value in lines:
        label_text = font.render(
            f"{label}:",
            True,
            TEXT_COLOR
        )
        info_surface.blit(
            label_text,
            label_text.get_rect(topleft=(20, y))
        )

        value = str(value)
        max_value_width = max(1, info_surface.get_width() - 230)
        remaining = value
        while remaining:
            cut_at = len(remaining)
            while (
                cut_at > 1
                and font.size(remaining[:cut_at])[0] > max_value_width
            ):
                cut_at -= 1

            if cut_at < len(remaining):
                break_at = remaining.rfind(" ", 0, cut_at)
                if break_at > 0:
                    cut_at = break_at

            value_text = font.render(
                remaining[:cut_at].strip(),
                True,
                TEXT_COLOR
            )
            info_surface.blit(
                value_text,
                value_text.get_rect(topleft=(210, y))
            )
            y += 34
            remaining = remaining[cut_at:].strip()

        y += 4

    y += 12
    hint = font.render(
        "Taste I: Zurueck zum Bild",
        True,
        TEXT_COLOR
    )
    info_surface.blit(hint, hint.get_rect(topleft=(20, y)))
    panel_rect = info_surface.get_rect(
        center=(window_width // 2, window_height // 2)
    )
    screen.blit(info_surface, panel_rect)


def toggle_info_overlay():

    global info_overlay_visible
    global info_scroll_offset

    if not info_overlay_visible:
        info_scroll_offset = 0
    info_overlay_visible = not info_overlay_visible


# ==========================================
# MAIN GAME LOOP
# ==========================================

load_next_image()

running = True

while running:

    for event in pygame.event.get():

        if event.type == pygame.QUIT:

            running = False

        elif event.type == pygame.MOUSEWHEEL:

            if info_overlay_visible:
                info_scroll_offset = max(
                    0,
                    min(
                        700,
                        info_scroll_offset - event.y * 40
                    )
                )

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

            elif event.key == pygame.K_z:

                toggle_zoom()

            elif event.key == pygame.K_i:

                toggle_info_overlay()

            elif event.key == pygame.K_LEFT:

                load_previous_image()

            elif event.key == pygame.K_RIGHT:

                pan_zoom(-PAN_STEP, 0)

            elif event.key == pygame.K_UP:

                pan_zoom(0, PAN_STEP)

            elif event.key == pygame.K_DOWN:

                pan_zoom(0, -PAN_STEP)

            elif event.key == pygame.K_t:

                toggle_auto_reveal()

            elif event.key == pygame.K_c:

                toggle_auto_next()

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
    update_auto_next()

    draw()

    clock.tick(60)

pygame.quit()
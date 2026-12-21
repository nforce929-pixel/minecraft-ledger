"""
Minecraft Item Ledger
A small desktop program for keeping track of the items you own.

Needs only Python 3.8+ (tkinter ships with the standard installer).
Your list is saved automatically in "minecraft_items.json", which lives in the
same folder as this program, so you can carry both together on a USB stick.
The built-in pixel-art icons are drawn by the program itself. If an "icons" folder
next to the program holds pictures named after items (diamond.png, iron_ingot.png ...),
those are used instead. The Icons button fills that folder from your own game file.
"""

import json
import math
import os
import random
import re
import sys
import uuid
import zipfile
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog


def app_dir():
    # Works both as a plain script and when packaged into an .exe / app.
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DATA_FILE = os.path.join(app_dir(), "minecraft_items.json")
ICON_DIR = os.path.join(app_dir(), "icons")
MAX_QTY = 20_000_000_000_000_000  # 20 quadrillion
ALL = "All locations"
NONE = "No location"

COMMON_ITEMS = [
    "Oak Log", "Oak Planks", "Cobblestone", "Stone", "Dirt", "Sand", "Gravel", "Glass",
    "Stick", "Coal", "Copper Ingot", "Iron Ingot", "Gold Ingot", "Diamond", "Emerald",
    "Netherite Ingot", "Redstone Dust", "Lapis Lazuli", "Amethyst Shard", "Quartz",
    "Obsidian", "Ender Pearl", "Blaze Rod", "Gunpowder", "Glowstone Dust", "Arrow",
    "Bone", "Slime Ball", "Apple", "Golden Apple", "Enchanted Golden Apple",
    "Shulker Box", "Chest",
]


# ----------------------------------------------------------------------------
# Pixel art: every icon is a 16x16 grid of "#rrggbb" strings (or None), drawn here.
# ----------------------------------------------------------------------------
SIZE = 16
OUT = "#101010"


def blank():
    return [[None] * SIZE for _ in range(SIZE)]


def shade(hexcolor, factor):
    r, g, b = (int(hexcolor[i:i + 2], 16) for i in (1, 3, 5))
    r, g, b = (max(0, min(255, int(v * factor))) for v in (r, g, b))
    return "#%02x%02x%02x" % (r, g, b)


def outline(grid, color=OUT):
    out = [row[:] for row in grid]
    for y in range(SIZE):
        for x in range(SIZE):
            if grid[y][x] is None:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < SIZE and 0 <= ny < SIZE) or grid[ny][nx] is None:
                    out[y][x] = color
                    break
    return out


def gem(light, mid, dark):
    g = blank()
    for y in range(2, 14):
        if y <= 6:
            left, right = 4 - (y - 2), 11 + (y - 2)
        else:
            left, right = y - 6, 15 - (y - 6)
        for x in range(left, right + 1):
            if y <= 6:
                g[y][x] = light if x < 6 else (mid if x < 10 else dark)
            else:
                g[y][x] = mid if x < 8 else dark
    for x in range(1, 15):
        if g[6][x]:
            g[6][x] = shade(mid, 0.8)
    for x, y in ((4, 4), (5, 4), (4, 5), (3, 5)):
        g[y][x] = shade(light, 1.3)
    return outline(g, shade(dark, 0.4))


def ingot(light, mid, dark):
    g = blank()
    ox, oy = 1, 2
    for y in range(4, 8):                      # top face
        left = 4 - (y - 4)
        for x in range(left, left + 10):
            g[y + oy][x + ox] = light
    for y in range(8, 12):                     # front face
        for x in range(1, 11):
            g[y + oy][x + ox] = shade(mid, 1.12) if y == 8 else mid
    for dx in range(1, 4):                     # right end
        for y in range(8 - dx, 12 - dx):
            g[y + oy][10 + dx + ox] = dark
    return outline(g, shade(dark, 0.4))


def dust(base, light, dark, seed):
    rng = random.Random(seed)
    g = blank()
    for i, half in enumerate([1, 2, 3, 5, 6, 7, 7, 6]):
        y = 5 + i
        for x in range(8 - half, 8 + half):
            g[y][x] = rng.choice([base, base, light if i < 4 else base, dark])
    return outline(g, shade(dark, 0.4))


def orb(light, mid, dark):
    g = blank()
    for y in range(SIZE):
        for x in range(SIZE):
            if math.hypot(x - 7.5, y - 7.5) <= 6:
                t = math.hypot(x - 5, y - 5) / 12
                g[y][x] = light if t < 0.35 else (mid if t < 0.75 else dark)
    for x, y in ((5, 5), (6, 5), (5, 6)):
        g[y][x] = "#ffffff"
    return outline(g, shade(dark, 0.4))


def lump(base, light, dark, seed):
    rng = random.Random(seed)
    g = blank()
    for y in range(SIZE):
        for x in range(SIZE):
            d = math.hypot(x - 7.5, (y - 7.5) * 1.1) + rng.uniform(-0.8, 0.8)
            if d <= 5.8:
                roll = rng.random()
                g[y][x] = light if roll < 0.18 else (dark if roll > 0.78 else base)
    return outline(g, OUT)


def chest(light, mid, dark, metal):
    g = blank()
    for y in range(3, 15):
        for x in range(1, 15):
            if y == 3:
                g[y][x] = light
            elif y == 7:
                g[y][x] = dark
            elif y == 14:
                g[y][x] = dark
            else:
                g[y][x] = mid
    for y in range(6, 10):
        for x in (7, 8):
            g[y][x] = metal
    return outline(g, shade(dark, 0.4))


def apple(body, dark, light):
    g = blank()
    for y in range(SIZE):
        for x in range(SIZE):
            if math.hypot(x - 7.5, y - 8.5) <= 5.6:
                g[y][x] = dark if x + y > 18 else body
    for x, y in ((5, 6), (5, 7), (6, 6)):
        g[y][x] = light
    for x, y in ((8, 1), (8, 2), (8, 3)):
        g[y][x] = "#6b4a2a"
    for x, y in ((9, 2), (10, 1), (10, 2), (11, 1)):
        g[y][x] = "#4f9a2f"
    return outline(g, OUT)


def rod(base, light, dark, start=0, end=11):
    g = blank()
    for i in range(start, end):
        x, y = 3 + i, 12 - i
        g[y][x] = light
        g[y][x + 1] = base
        if y + 1 < SIZE:
            g[y + 1][x + 1] = dark
    return outline(g, shade(dark, 0.4))


def arrow():
    g = rod("#9b7a46", "#b8955a", "#6f5230", 1, 9)
    for x, y in ((12, 2), (13, 2), (13, 3), (13, 1), (14, 1), (14, 2), (12, 3)):
        g[y][x] = "#9a9a9a"
    for x, y in ((14, 0), (13, 2)):
        g[y][x] = "#bdbdbd"
    for x, y in ((2, 12), (3, 13), (2, 13), (4, 14), (3, 14), (1, 14)):
        g[y][x] = "#e6e6e6" if (x + y) % 2 else "#b4b4b4"
    return outline(g, OUT)


def bevel(g):
    out = [row[:] for row in g]
    for i in range(SIZE):
        if out[SIZE - 1][i]:
            out[SIZE - 1][i] = shade(out[SIZE - 1][i], 0.72)
        if out[i][SIZE - 1]:
            out[i][SIZE - 1] = shade(out[i][SIZE - 1], 0.72)
        if out[0][i]:
            out[0][i] = shade(out[0][i], 1.15)
        if out[i][0]:
            out[i][0] = shade(out[i][0], 1.15)
    return out


def noise_block(palette, seed):
    rng = random.Random(seed)
    g = blank()
    for y in range(SIZE):
        for x in range(SIZE):
            g[y][x] = rng.choice(palette)
    return bevel(g)


def cobble():
    rng = random.Random("cobble")
    g = blank()
    tones = ["#7a7a7a", "#8a8a8a", "#6c6c6c", "#959595"]
    cell_color = {}
    for y in range(SIZE):
        for x in range(SIZE):
            row = y // 5
            off = (row % 2) * 3
            cx = (x + off) // 6
            if y % 5 == 0 or (x + off) % 6 == 0:
                g[y][x] = "#4a4a4a"
            else:
                g[y][x] = cell_color.setdefault((row, cx), rng.choice(tones))
    return bevel(g)


def log_block():
    rng = random.Random("log")
    bark = ["#6b5230", "#5a4425", "#7a5e38"]
    cols = [rng.choice(bark) for _ in range(SIZE)]
    g = blank()
    for y in range(SIZE):
        for x in range(SIZE):
            g[y][x] = shade(cols[x], 0.8) if rng.random() < 0.15 else cols[x]
    return bevel(g)


def planks():
    rng = random.Random("planks")
    g = blank()
    for y in range(SIZE):
        for x in range(SIZE):
            g[y][x] = "#7a5f33" if y % 4 == 3 else rng.choice(["#a2824a", "#9a7a44", "#aa8a52"])
    return bevel(g)


def glass_block():
    g = blank()
    for i in range(SIZE):
        for x, y in ((i, 0), (i, SIZE - 1), (0, i), (SIZE - 1, i)):
            g[y][x] = "#d6f0f5"
    for x, y in ((3, 3), (4, 4), (5, 5), (3, 5), (4, 6), (11, 10), (12, 11), (10, 12)):
        g[y][x] = "#ffffff" if (x + y) % 2 else "#bfe3ec"
    return g


def grass_block():
    rng = random.Random("grass")
    g = blank()
    dirt = ["#866043", "#79553a", "#6d4a2f", "#9b7150"]
    green = ["#5d9b3a", "#6bad45", "#4f8a31"]
    drip = [rng.choice([3, 4, 5]) for _ in range(SIZE)]
    for y in range(SIZE):
        for x in range(SIZE):
            g[y][x] = rng.choice(green) if y < drip[x] else rng.choice(dirt)
    return bevel(g)


def _chest_wood():
    return chest("#c69a5b", "#a67a3c", "#6e4d24", "#d8d8d8")


def _chest_shulker():
    return chest("#b98ad0", "#966bb0", "#62407a", "#e6d3f0")


# keywords (checked in this order, first match wins) -> icon builder
ICON_RULES = [
    (("enchanted golden apple", "golden apple"), lambda: apple("#e8c33a", "#c79a1f", "#fff1a0")),
    (("apple",), lambda: apple("#c8261f", "#8f1713", "#ff8a80")),
    (("netherite",), lambda: ingot("#6b5a57", "#4b3d3b", "#32282a")),
    (("iron ingot",), lambda: ingot("#f0f0f0", "#d0d0d0", "#a0a0a0")),
    (("gold ingot",), lambda: ingot("#fff08a", "#f6d13a", "#c79b1b")),
    (("copper ingot",), lambda: ingot("#f0a37a", "#d2753f", "#a14e27")),
    (("ingot",), lambda: ingot("#f0f0f0", "#d0d0d0", "#a0a0a0")),
    (("diamond",), lambda: gem("#a8f6f2", "#43d9cf", "#1d9a99")),
    (("emerald",), lambda: gem("#8cf29c", "#2bc24b", "#13852f")),
    (("lapis",), lambda: gem("#6f8ff0", "#2f55c9", "#1e3a8c")),
    (("amethyst",), lambda: gem("#e0b4ff", "#b57bee", "#7e4bb5")),
    (("quartz",), lambda: gem("#ffffff", "#e8e2da", "#b9b1a6")),
    (("redstone",), lambda: dust("#d82a1b", "#ff5a45", "#8e1209", "redstone")),
    (("gunpowder",), lambda: dust("#6e6e6e", "#9a9a9a", "#4a4a4a", "gunpowder")),
    (("glowstone",), lambda: dust("#f2c04a", "#ffe896", "#b88a24", "glowstone")),
    (("coal", "charcoal"), lambda: lump("#2b2b2b", "#555555", "#111111", "coal")),
    (("ender pearl", "pearl"), lambda: orb("#6fe0c0", "#1f9f86", "#0f5a56")),
    (("slime",), lambda: orb("#9be07a", "#5aa83c", "#356d22")),
    (("blaze rod",), lambda: rod("#f5a623", "#ffd45e", "#c26a0a")),
    (("stick",), lambda: rod("#a07a45", "#c09a62", "#6f5230")),
    (("bone",), lambda: rod("#f1efe4", "#ffffff", "#c9c6b4")),
    (("arrow",), arrow),
    (("shulker",), _chest_shulker),
    (("obsidian",), lambda: noise_block(["#14111f", "#1d1530", "#0e0b17", "#2c1c4a"], "obsidian")),
    (("glass",), glass_block),
    (("gravel",), lambda: noise_block(["#837f7e", "#6e6a69", "#9a9594", "#5f5b5a"], "gravel")),
    (("sand",), lambda: noise_block(["#dbd3a0", "#d3cb96", "#e3dcb0", "#cfc78c"], "sand")),
    (("dirt",), lambda: noise_block(["#866043", "#79553a", "#6d4a2f", "#9b7150"], "dirt")),
    (("cobble",), cobble),
    (("stone",), lambda: noise_block(["#7d7d7d", "#858585", "#767676", "#8d8d8d"], "stone")),
    (("log", "wood"), log_block),
    (("plank",), planks),
    (("chest", "barrel"), _chest_wood),
]
DEFAULT_RULE = len(ICON_RULES)  # unknown items get a chest


def rule_for(name):
    low = name.lower()
    for idx, (words, _) in enumerate(ICON_RULES):
        if any(w in low for w in words):
            return idx
    return DEFAULT_RULE


def grid_for(rule):
    return _chest_wood() if rule == DEFAULT_RULE else ICON_RULES[rule][1]()


# ----------------------------------------------------------------------------
# Optional picture files from your own copy of the game
# ----------------------------------------------------------------------------
ICON_ALIASES = {"redstone_dust": "redstone", "lapis": "lapis_lazuli", "gold": "gold_ingot",
                "iron": "iron_ingot", "copper": "copper_ingot", "netherite": "netherite_ingot",
                "wood": "oak_log", "log": "oak_log", "planks": "oak_planks", "plank": "oak_planks"}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower().replace("'", "")).strip("_")


def icon_candidates(name):
    base = slug(name)
    names = [ICON_ALIASES[base]] if base in ICON_ALIASES else []
    names.append(base)
    if base.endswith("s"):
        names.append(base[:-1])
    out = []
    for n in names:
        out += [n, n + "_side", n + "_front"]
    return out


def scan_icon_files():
    found = {}
    try:
        for entry in os.listdir(ICON_DIR):
            stem, ext = os.path.splitext(entry)
            if ext.lower() == ".png":
                found[stem.lower()] = os.path.join(ICON_DIR, entry)
    except OSError:
        pass
    return found


def minecraft_versions_dir():
    candidates = []
    if os.environ.get("APPDATA"):
        candidates.append(os.path.join(os.environ["APPDATA"], ".minecraft", "versions"))
    candidates += [os.path.expanduser("~/Library/Application Support/minecraft/versions"),
                   os.path.expanduser("~/.minecraft/versions")]
    return next((c for c in candidates if os.path.isdir(c)), None)


def extract_icons(jar_path, dest):
    """Copy the item and block pictures out of a game .jar (a zip file) into dest. Returns the count."""
    os.makedirs(dest, exist_ok=True)
    count = 0
    with zipfile.ZipFile(jar_path) as jar:
        names = jar.namelist()
        # blocks first, then items, so an item picture wins if both share a name
        for folder in ("assets/minecraft/textures/block/", "assets/minecraft/textures/item/"):
            for entry in names:
                if entry.startswith(folder) and entry.endswith(".png") and "/" not in entry[len(folder):]:
                    with jar.open(entry) as src, open(os.path.join(dest, os.path.basename(entry)), "wb") as out:
                        out.write(src.read())
                    count += 1
    return count


# ----------------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------------
def fmt(n):
    return f"{n:,}"


def stack_text(qty):
    if qty < 64:
        return ""
    stacks, rest = divmod(qty, 64)
    text = f"{stacks:,} stack{'s' if stacks != 1 else ''}"
    return f"{text} + {rest}" if rest else text


def clamp(value):
    try:
        return min(MAX_QTY, max(0, int(value)))
    except (TypeError, ValueError):
        return 0


class Ledger:
    """The data and the saving, kept apart from the window."""

    def __init__(self, path):
        self.path = path
        self.items = []
        self.load_warning = None
        self.load()

    def load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                self.items = self.clean(json.load(f))
        except (OSError, ValueError):
            backup = self.path + ".broken"
            try:
                os.replace(self.path, backup)
                self.load_warning = (
                    "The save file could not be read, so it was set aside as:\n"
                    f"{backup}\n\nStarting with an empty list.")
            except OSError:
                self.load_warning = "The save file could not be read. Starting with an empty list."
            self.items = []

    @staticmethod
    def clean(data):
        if not isinstance(data, list):
            raise ValueError("not a list")
        out = []
        for entry in data:
            if isinstance(entry, dict) and str(entry.get("name", "")).strip():
                out.append({
                    "id": uuid.uuid4().hex[:10],
                    "name": str(entry["name"]).strip(),
                    "qty": clamp(entry.get("qty", 0)),
                    "loc": str(entry.get("loc", "") or "").strip(),
                })
        return out

    def payload(self):
        return [{"name": i["name"], "qty": i["qty"], "loc": i["loc"]} for i in self.items]

    def save(self):
        # Write to a temp file first so a crash can never leave half a save.
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.payload(), f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    def find(self, item_id):
        return next((i for i in self.items if i["id"] == item_id), None)

    def add(self, name, qty, loc):
        for i in self.items:
            if i["name"].lower() == name.lower() and i["loc"].lower() == loc.lower():
                i["qty"] = min(MAX_QTY, i["qty"] + qty)
                return i
        item = {"id": uuid.uuid4().hex[:10], "name": name, "qty": min(MAX_QTY, qty), "loc": loc}
        self.items.append(item)
        return item

    def remove(self, item_id):
        self.items = [i for i in self.items if i["id"] != item_id]

    def locations(self):
        return sorted({i["loc"] for i in self.items if i["loc"]}, key=str.lower)


# ----------------------------------------------------------------------------
# Look and feel
# ----------------------------------------------------------------------------
PANEL = "#c6c6c6"
TEXT_DARK = "#3f3f3f"
BTN = "#707070"
BTN_HOVER = "#7a84c8"
BTN_DANGER = "#9a3b30"
BTN_DANGER_HOVER = "#c04a3c"
HOVER_TEXT = "#ffffa0"


class MCButton(tk.Label):
    """A stone-grey Minecraft style button (a Label, so colours work on every system)."""

    def __init__(self, parent, text, command, font, danger=False, width=None):
        self.base = BTN_DANGER if danger else BTN
        self.hover = BTN_DANGER_HOVER if danger else BTN_HOVER
        opts = dict(text=text, font=font, fg="#ffffff", bg=self.base, relief="raised",
                    bd=3, padx=12, pady=4, cursor="hand2")
        if width:
            opts["width"] = width
        super().__init__(parent, **opts)
        self.command = command
        self.bind("<Enter>", lambda e: self.config(bg=self.hover, fg=HOVER_TEXT))
        self.bind("<Leave>", lambda e: self.config(bg=self.base, fg="#ffffff", relief="raised"))
        self.bind("<ButtonPress-1>", lambda e: self.config(relief="sunken"))
        self.bind("<ButtonRelease-1>", self._release)

    def _release(self, event):
        self.config(relief="raised")
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.command()


class Dialog(tk.Toplevel):
    """Themed replacement for message boxes. result = (button text or None, entry text or None)."""

    def __init__(self, app, title, text, buttons=("OK",), entry=None, danger=()):
        super().__init__(app.root)
        self.title(title)
        self.configure(bg=app.dirt_color)
        self.transient(app.root)
        self.resizable(False, False)
        self.result = (None, None)
        self.var = None
        self.buttons = buttons

        body = tk.Frame(self, bg=PANEL, relief="raised", bd=4)
        body.pack(padx=8, pady=8)
        tk.Label(body, text=text, bg=PANEL, fg=TEXT_DARK, font=app.font,
                 wraplength=420, justify="left").pack(padx=20, pady=(18, 10))
        if entry is not None:
            self.var = tk.StringVar(value=entry)
            field = app.make_entry(body, self.var, numeric=True)
            field.pack(fill="x", padx=20, pady=(0, 8))
            field.focus_set()
            field.select_range(0, "end")
            field.bind("<Return>", lambda e: self.finish(buttons[0]))
        row = tk.Frame(body, bg=PANEL)
        row.pack(pady=(6, 16))
        for label in buttons:
            MCButton(row, label, lambda b=label: self.finish(b), app.font,
                     danger=label in danger).pack(side="left", padx=6)
        self.bind("<Escape>", lambda e: self.finish(None))
        self.protocol("WM_DELETE_WINDOW", lambda: self.finish(None))

        self.update_idletasks()
        root = app.root
        x = root.winfo_rootx() + (root.winfo_width() - self.winfo_width()) // 2
        y = root.winfo_rooty() + (root.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()
        self.wait_window()

    def finish(self, button):
        self.result = (button, self.var.get() if self.var is not None else None)
        self.destroy()


class App:
    def __init__(self, root):
        self.root = root
        self.ledger = Ledger(DATA_FILE)
        self.icons = {}
        self.icon_files = scan_icon_files()
        root.title("Minecraft Item Ledger")
        root.geometry("940x640")
        root.minsize(760, 480)

        fams = set(tkfont.families())
        family = next((n for n in ("Minecraft", "Minecraftia", "Press Start 2P", "Consolas",
                                   "Menlo", "DejaVu Sans Mono", "Courier New") if n in fams), "Courier")
        self.font = (family, 11, "bold")
        self.font_big = (family, 28, "bold")
        self.font_small = (family, 10, "bold")

        self.dirt_tile = self.make_image(self.dirt_grid(), 4)
        self.dirt_color = "#4a3524"
        self.header_icon = self.make_image(grass_block(), 3)
        root.iconphoto(True, self.make_image(grass_block(), 2))
        root.configure(bg=self.dirt_color)

        self.setup_styles()
        self.bg = tk.Canvas(root, highlightthickness=0, bg=self.dirt_color)
        self.bg.place(x=0, y=0, relwidth=1, relheight=1)
        self.bg.bind("<Configure>", self.draw_bg)

        self.outer = tk.Frame(root, bg=PANEL, relief="raised", bd=4)
        self.outer.place(x=14, y=76, relwidth=1, width=-28, relheight=1, height=-90)

        self.build_add_row()
        self.build_tools_row()
        self.build_table()
        self.build_buttons()

        self.status = tk.StringVar()
        tk.Label(self.outer, textvariable=self.status, anchor="w", bg=PANEL, fg=TEXT_DARK,
                 font=self.font_small).pack(fill="x", padx=12, pady=(0, 8))

        self.refresh_locations()
        self.render()
        if self.ledger.load_warning:
            root.after(300, lambda: self.say("Save file problem", self.ledger.load_warning))

    # ---------- images ----------
    @staticmethod
    def dirt_grid():
        rng = random.Random("tile")
        pal = ["#866043", "#79553a", "#6d4a2f", "#9b7150"]
        return [[shade(rng.choice(pal), 0.5) for _ in range(SIZE)] for _ in range(SIZE)]

    def make_image(self, grid, zoom):
        img = tk.PhotoImage(width=SIZE, height=SIZE)
        for y, row in enumerate(grid):
            for x, color in enumerate(row):
                if color:
                    img.put(color, (x, y))
        return img.zoom(zoom, zoom)

    def load_picture(self, path):
        try:
            img = tk.PhotoImage(file=path)
        except tk.TclError:
            return None
        w, h = img.width(), img.height()
        if h > w:                                   # animated texture: keep the first frame
            first = tk.PhotoImage()
            first.tk.call(first.name, "copy", img.name, "-from", 0, 0, w, w)
            img, h = first, w
        if w < 32:
            factor = max(1, round(32 / w))
            img = img.zoom(factor, factor)
        elif w > 32:
            factor = max(1, round(w / 32))
            img = img.subsample(factor, factor)
        return img

    def icon(self, name):
        for cand in icon_candidates(name):
            path = self.icon_files.get(cand)
            if path:
                key = ("file", path)
                if key not in self.icons:
                    self.icons[key] = self.load_picture(path)
                if self.icons[key] is not None:
                    return self.icons[key]
                break
        rule = rule_for(name)
        key = ("rule", rule)
        if key not in self.icons:
            self.icons[key] = self.make_image(grid_for(rule), 2)
        return self.icons[key]

    def import_game_icons(self):
        start = minecraft_versions_dir()
        opts = dict(title="Pick your game file (for example 1.21.jar)",
                    filetypes=[("Game file", "*.jar"), ("All files", "*.*")])
        if start:
            opts["initialdir"] = start
        path = filedialog.askopenfilename(**opts)
        if not path:
            return
        try:
            count = extract_icons(path, ICON_DIR)
        except (OSError, zipfile.BadZipFile) as err:
            self.say("Could not read the file", f"That file could not be opened as a game file.\n\n{err}")
            return
        if not count:
            self.say("No pictures found", "That file has no item pictures in it. "
                     "Pick the game's version file, a .jar inside .minecraft/versions.")
            return
        self.icon_files = scan_icon_files()
        self.icons.clear()
        self.render()
        self.say("Icons loaded", f"Copied {count} pictures into the icons folder next to this program. "
                 "Items now use them where the names match.")

    def draw_bg(self, event=None):
        w, h = self.bg.winfo_width(), self.bg.winfo_height()
        self.bg.delete("all")
        tw = self.dirt_tile.width()
        for ty in range(0, h, tw):
            for tx in range(0, w, tw):
                self.bg.create_image(tx, ty, image=self.dirt_tile, anchor="nw")
        self.bg.create_image(16, 12, image=self.header_icon, anchor="nw")
        self.bg.create_text(78, 30, text="Item Ledger", font=self.font_big, fill="#2a2a2a", anchor="w")
        self.bg.create_text(76, 28, text="Item Ledger", font=self.font_big, fill="#ffffff", anchor="w")
        self.bg.create_text(79, 58, text="Everything you own, and where you keep it",
                            font=self.font_small, fill="#bdbdbd", anchor="w")

    # ---------- styles and widgets ----------
    def setup_styles(self):
        st = ttk.Style()
        st.theme_use("clam")
        st.configure("MC.TCombobox", fieldbackground="#000000", background="#8b8b8b",
                     foreground="#ffffff", arrowcolor="#ffffff", bordercolor="#a0a0a0",
                     lightcolor="#a0a0a0", darkcolor="#a0a0a0", insertcolor="#ffffff", padding=4)
        st.map("MC.TCombobox",
               fieldbackground=[("readonly", "#000000")], foreground=[("readonly", "#ffffff")],
               selectbackground=[("readonly", "#000000")], selectforeground=[("readonly", "#ffffff")])
        self.root.option_add("*TCombobox*Listbox.background", "#1b1b1b")
        self.root.option_add("*TCombobox*Listbox.foreground", "#ffffff")
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#3c8527")
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        self.root.option_add("*TCombobox*Listbox.font", self.font)

        st.configure("MC.Treeview", background="#1b1b1b", fieldbackground="#1b1b1b",
                     foreground="#ffffff", rowheight=40, font=self.font, borderwidth=0)
        st.map("MC.Treeview", background=[("selected", "#3c8527")],
               foreground=[("selected", "#ffffff")])
        st.configure("MC.Treeview.Heading", background="#6f6f6f", foreground="#ffffff",
                     font=self.font, relief="raised", borderwidth=3, padding=4)
        st.map("MC.Treeview.Heading", background=[("active", "#8b8b8b")])
        st.configure("MC.Vertical.TScrollbar", background="#8b8b8b", troughcolor="#1b1b1b",
                     arrowcolor="#ffffff", bordercolor="#373737", lightcolor="#a0a0a0", darkcolor="#555555")

    def make_entry(self, parent, var, width=None, numeric=False):
        opts = dict(textvariable=var, font=self.font, bg="#000000", fg="#ffffff",
                    insertbackground="#ffffff", relief="flat", highlightthickness=2,
                    highlightbackground="#a0a0a0", highlightcolor="#ffffff")
        if width:
            opts["width"] = width
        entry = tk.Entry(parent, **opts)
        if numeric:
            ok = self.root.register(lambda s: s == "" or (s.isascii() and s.isdigit() and len(s) <= 17))
            entry.config(validate="key", validatecommand=(ok, "%P"))
        return entry

    def caption(self, parent, text):
        return tk.Label(parent, text=text, bg=PANEL, fg=TEXT_DARK, font=self.font_small, anchor="w")

    def say(self, title, text):
        Dialog(self, title, text)

    # ---------- layout ----------
    def build_add_row(self):
        frame = tk.Frame(self.outer, bg=PANEL)
        frame.pack(fill="x", padx=12, pady=(12, 6))
        for col, weight in ((0, 3), (1, 2), (2, 2)):
            frame.columnconfigure(col, weight=weight)
        self.caption(frame, "Item name").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.caption(frame, "Quantity").grid(row=0, column=1, sticky="w", padx=(0, 8))
        self.caption(frame, "Stored in").grid(row=0, column=2, sticky="w", padx=(0, 8))

        self.name_var, self.qty_var, self.loc_var = tk.StringVar(), tk.StringVar(value="1"), tk.StringVar()
        self.name_box = ttk.Combobox(frame, textvariable=self.name_var, values=COMMON_ITEMS,
                                     style="MC.TCombobox", font=self.font)
        self.name_box.grid(row=1, column=0, sticky="ew", padx=(0, 8), ipady=2)
        self.qty_entry = self.make_entry(frame, self.qty_var, numeric=True)
        self.qty_entry.grid(row=1, column=1, sticky="ew", padx=(0, 8), ipady=4)
        self.loc_box = ttk.Combobox(frame, textvariable=self.loc_var, style="MC.TCombobox", font=self.font)
        self.loc_box.grid(row=1, column=2, sticky="ew", padx=(0, 8), ipady=2)
        MCButton(frame, "Add item", self.add_item, self.font).grid(row=1, column=3)
        for widget in (self.name_box, self.loc_box, self.qty_entry):
            widget.bind("<Return>", lambda e: self.add_item())

    def build_tools_row(self):
        frame = tk.Frame(self.outer, bg=PANEL)
        frame.pack(fill="x", padx=12, pady=6)
        frame.columnconfigure(1, weight=1)
        self.caption(frame, "Search").grid(row=0, column=0, padx=(0, 8))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.render())
        self.make_entry(frame, self.search_var).grid(row=0, column=1, sticky="ew", ipady=4)
        self.filter_var = tk.StringVar(value=ALL)
        self.filter_box = ttk.Combobox(frame, textvariable=self.filter_var, state="readonly",
                                       width=18, style="MC.TCombobox", font=self.font)
        self.filter_box.grid(row=0, column=2, padx=8, ipady=2)
        self.filter_box.bind("<<ComboboxSelected>>", lambda e: self.render())
        MCButton(frame, "Export", self.export_backup, self.font).grid(row=0, column=3, padx=(0, 6))
        MCButton(frame, "Import", self.import_backup, self.font).grid(row=0, column=4, padx=(0, 6))
        MCButton(frame, "Icons", self.import_game_icons, self.font).grid(row=0, column=5)

    def build_table(self):
        frame = tk.Frame(self.outer, bg="#373737", relief="sunken", bd=3)
        frame.pack(fill="both", expand=True, padx=12, pady=6)
        self.tree = ttk.Treeview(frame, columns=("qty", "stacks", "loc"),
                                 show=("tree", "headings"), selectmode="extended", style="MC.Treeview")
        self.tree.heading("#0", text="Item", anchor="w")
        self.tree.column("#0", width=300, anchor="w")
        for col, text, width, anchor in (("qty", "Quantity", 230, "e"),
                                         ("stacks", "Stacks", 190, "w"),
                                         ("loc", "Stored in", 160, "w")):
            self.tree.heading(col, text=text, anchor=anchor)
            self.tree.column(col, width=width, anchor=anchor)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview,
                               style="MC.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.set_quantity())
        self.tree.bind("<Delete>", lambda e: self.remove_selected())
        for key, delta in (("<plus>", 1), ("<KP_Add>", 1), ("<minus>", -1), ("<KP_Subtract>", -1)):
            self.tree.bind(key, lambda e, d=delta: self.adjust(d))

    def build_buttons(self):
        frame = tk.Frame(self.outer, bg=PANEL)
        frame.pack(fill="x", padx=12, pady=(4, 8))
        for text, delta in (("-64", -64), ("-1", -1), ("+1", 1), ("+64", 64)):
            MCButton(frame, text, lambda d=delta: self.adjust(d), self.font, width=5).pack(side="left", padx=(0, 6))
        MCButton(frame, "Set quantity", self.set_quantity, self.font).pack(side="left", padx=(12, 0))
        MCButton(frame, "Remove", self.remove_selected, self.font, danger=True).pack(side="right")

    # ---------- behaviour ----------
    def commit(self):
        try:
            self.ledger.save()
        except OSError as err:
            self.say("Could not save",
                     f"Your change is on screen but could not be written to:\n{DATA_FILE}\n\n{err}")

    def refresh_locations(self):
        locs = self.ledger.locations()
        self.loc_box["values"] = locs
        current = self.filter_var.get()
        self.filter_box["values"] = [ALL, NONE] + locs
        if current not in [ALL, NONE] + locs:
            self.filter_var.set(ALL)

    def selected_ids(self):
        return list(self.tree.selection())

    def render(self, keep=None):
        keep = set(keep if keep is not None else self.selected_ids())
        query = self.search_var.get().strip().lower()
        flt = self.filter_var.get()
        shown = []
        for item in self.ledger.items:
            if query and query not in item["name"].lower():
                continue
            if flt == NONE and item["loc"]:
                continue
            if flt not in (ALL, NONE) and item["loc"] != flt:
                continue
            shown.append(item)
        shown.sort(key=lambda i: i["name"].lower())

        self.tree.delete(*self.tree.get_children())
        for item in shown:
            self.tree.insert("", "end", iid=item["id"], text="  " + item["name"],
                             image=self.icon(item["name"]),
                             values=(fmt(item["qty"]), stack_text(item["qty"]), item["loc"] or NONE))
        still = [i for i in keep if self.tree.exists(i)]
        if still:
            self.tree.selection_set(still)

        total = sum(i["qty"] for i in shown)
        if self.ledger.items:
            self.status.set(f"{len(shown)} of {len(self.ledger.items)} items shown, "
                            f"{fmt(total)} in total. Saved in {DATA_FILE}")
        else:
            self.status.set(f"Your ledger is empty. Add your first item above. Saves to {DATA_FILE}")

    def add_item(self):
        name = self.name_var.get().strip()
        if not name:
            self.name_box.focus_set()
            return
        text = self.qty_var.get().strip()
        if not text:
            self.say("Quantity", "Enter a whole number for the quantity.")
            return
        qty = int(text)
        if qty > MAX_QTY:
            self.say("Too many", f"The largest amount is {fmt(MAX_QTY)} (20 quadrillion).")
            return
        item = self.ledger.add(name, qty, self.loc_var.get().strip())
        self.commit()
        self.name_var.set("")
        self.qty_var.set("1")
        self.refresh_locations()
        self.render(keep=[item["id"]])
        self.name_box.focus_set()

    def adjust(self, delta):
        ids = self.selected_ids()
        if not ids:
            self.status.set("Select an item first, then use the + and - buttons.")
            return
        for item_id in ids:
            item = self.ledger.find(item_id)
            if item:
                item["qty"] = min(MAX_QTY, max(0, item["qty"] + delta))
        self.commit()
        self.render(keep=ids)

    def set_quantity(self):
        ids = self.selected_ids()
        if len(ids) != 1:
            self.status.set("Select one item to set its quantity.")
            return
        item = self.ledger.find(ids[0])
        button, value = Dialog(self, "Set quantity", f"New quantity for {item['name']}:",
                               buttons=("Save", "Cancel"), entry=str(item["qty"])).result
        if button != "Save":
            return
        if not value:
            return
        number = int(value)
        if number > MAX_QTY:
            self.say("Too many", f"The largest amount is {fmt(MAX_QTY)} (20 quadrillion).")
            return
        item["qty"] = number
        self.commit()
        self.render(keep=ids)

    def remove_selected(self):
        ids = self.selected_ids()
        if not ids:
            return
        names = ", ".join(self.ledger.find(i)["name"] for i in ids[:3])
        if len(ids) > 3:
            names += f" and {len(ids) - 3} more"
        button, _ = Dialog(self, "Remove items", f"Remove {names} from your ledger?",
                           buttons=("Remove", "Cancel"), danger=("Remove",)).result
        if button == "Remove":
            for item_id in ids:
                self.ledger.remove(item_id)
            self.commit()
            self.refresh_locations()
            self.render(keep=[])

    def export_backup(self):
        path = filedialog.asksaveasfilename(
            title="Export backup", defaultextension=".json", initialfile="minecraft_items_backup.json",
            filetypes=[("JSON file", "*.json")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.ledger.payload(), f, indent=2, ensure_ascii=False)
            self.status.set(f"Backup written to {path}")
        except OSError as err:
            self.say("Export failed", str(err))

    def import_backup(self):
        path = filedialog.askopenfilename(title="Import backup", filetypes=[("JSON file", "*.json")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                new_items = Ledger.clean(json.load(f))
        except (OSError, ValueError):
            self.say("Import failed", "That file is not a valid ledger backup.")
            return
        button, _ = Dialog(
            self, "Import backup",
            f"Replace your current list ({len(self.ledger.items)} items) "
            f"with the {len(new_items)} items in this backup?",
            buttons=("Replace", "Cancel"), danger=("Replace",)).result
        if button != "Replace":
            return
        self.ledger.items = new_items
        self.commit()
        self.refresh_locations()
        self.render(keep=[])


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()

import json
import math
import re
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Tuple

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
PDF_PATH = Path("/Users/gautamp/Downloads/Arlau New catalog 2022. 7 (1).pdf")
STATIC_DIR = ROOT / "local_ad_agent" / "static"
IMAGE_DIR = STATIC_DIR / "arlau_product_images"
PRODUCTS_PATH = STATIC_DIR / "arlau_products.json"
FULFILLMENT_PATH = ROOT / "data" / "arlau_fulfillment_mapping.json"

CATEGORY_BY_PREFIX = {
    "TB": ("Picnic Tables", "PT", "picnic table"),
    "FS": ("Outdoor Benches", "BN", "bench"),
    "FW": ("Outdoor Benches", "BN", "bench"),
    "BS": ("Trash Bins", "WN", "waste bin"),
    "BW": ("Trash Bins", "WN", "waste bin"),
    "FB": ("Planters", "PL", "planter"),
    "BR": ("Bike Racks", "BR", "bike rack"),
    "RB": ("Bollards", "BD", "bollard"),
    "TG": ("Tree Grates", "TG", "tree grate"),
}

USE_CASES = {
    "Picnic Tables": ["parks", "campuses", "courtyards", "outdoor dining"],
    "Outdoor Benches": ["parks", "streetscapes", "transit stops", "public plazas"],
    "Trash Bins": ["sidewalks", "parks", "schools", "commercial properties"],
    "Planters": ["plazas", "building entrances", "pedestrian zones", "patios"],
    "Bike Racks": ["bike parking", "campuses", "retail centers", "transit areas"],
    "Bollards": ["traffic calming", "perimeter protection", "walkways", "storefronts"],
    "Tree Grates": ["urban trees", "streetscapes", "sidewalk protection", "public plazas"],
}

USE_CASE_LABELS = {
    "Picnic Tables": "Great for parks, school courtyards, campuses, and outdoor dining areas.",
    "Outdoor Benches": "Ideal for parks, trails, school grounds, transit stops, and public plazas.",
    "Trash Bins": "Useful for sidewalks, schools, parks, campuses, and commercial properties.",
    "Planters": "Works well at entrances, patios, plazas, pedestrian zones, and outdoor seating areas.",
    "Bike Racks": "Best for schools, offices, retail centers, campuses, and transit stops.",
    "Bollards": "Suited for storefronts, walkways, parking edges, plazas, and pedestrian zones.",
    "Tree Grates": "Designed for sidewalks, plazas, streetscapes, and urban tree wells.",
}

DESCRIPTION_BY_CATEGORY = {
    "Picnic Tables": (
        "Outdoor table set for school courtyards, parks, and shared dining areas. "
        "A practical choice for group seating and everyday public use."
    ),
    "Outdoor Benches": (
        "Public seating for campuses, trails, parks, and transit areas. "
        "Built for high-traffic outdoor spaces where comfort and durability matter."
    ),
    "Trash Bins": (
        "Waste station for schools, parks, sidewalks, and commercial properties. "
        "Helps keep busy outdoor areas organized and easy to maintain."
    ),
    "Planters": (
        "Outdoor planter for entrances, plazas, patios, and pedestrian zones. "
        "Adds greenery while helping define walkways and gathering spaces."
    ),
    "Bike Racks": (
        "Bike parking for schools, offices, retail centers, and transit stops. "
        "Gives riders a clear, reliable place to secure bicycles."
    ),
    "Bollards": (
        "Bollard for storefronts, walkways, parking edges, and public plazas. "
        "Useful for guiding traffic and protecting pedestrian zones."
    ),
    "Tree Grates": (
        "Tree grate for sidewalks, plazas, and streetscape projects. "
        "Protects tree wells while keeping pedestrian surfaces neat and accessible."
    ),
}

NAME_PLACES = [
    "Parkside",
    "Courtyard",
    "Campus",
    "Meadow",
    "Harbor",
    "Cedar",
    "Maple",
    "Linden",
    "Willow",
    "Ridge",
    "Riverwalk",
    "Terrace",
    "Commons",
    "Gateway",
    "Trailhead",
    "Plaza",
    "Arbor",
    "Summit",
    "Vista",
    "Oak",
    "Grove",
    "Orchard",
    "Quad",
    "Promenade",
    "Foundry",
]

NAME_STYLES = {
    "Picnic Tables": ["Gathering", "Pavilion", "Commons", "Round", "Family", "Courtyard", "Park", "Table"],
    "Outdoor Benches": ["Rest", "Pathway", "Garden", "Classic", "Shade", "Vista", "Bench", "Seat"],
    "Trash Bins": ["Station", "Sidewalk", "Park", "School", "Plaza", "Round", "Square", "Bin"],
    "Planters": ["Bloom", "Entry", "Box", "Bowl", "Garden", "Terrace", "Planter", "Green"],
    "Bike Racks": ["Cycle", "Loop", "Ride", "Rack", "Anchor", "Pedal", "Parking", "Rail"],
    "Bollards": ["Post", "Guard", "Marker", "Guide", "Path", "Street", "Bollard", "Pillar"],
    "Tree Grates": ["Canopy", "Root", "Shade", "Treewell", "Grate", "Square", "Street", "Frame"],
}

CATEGORY_HEADINGS = [
    "PICNIC TABLES",
    "OUTDOOR BENCHES",
    "TRASH BINS",
    "PLANTERS",
    "BIKE RACKS",
    "BOLLARD",
    "BOLLARDS",
    "TREE GRATES",
]

MANUAL_PRODUCTS = {
    25: [
        ("FB11", "1500*600*600mm", (104, 186)),
        ("FB12", "1000*1000*780mm", (666, 600)),
        ("FB13", "Φ1000*800*1180mm; Φ800*600*800mm; Φ600*400*780mm", (846, 600)),
        ("FB14", "Φ1200*700mm; Φ1000*600mm; Φ800*500mm", (1023, 600)),
        ("FB15", "Φ800*800mm", (666, 344)),
        ("FB16", "1500*600*600mm", (846, 344)),
        ("FB17", "1200*500*800mm; 1200*500*500mm; 700*500*500mm", (1023, 344)),
        ("FB18", "800*800*980mm; 800*800*780mm; 800*800*580mm", (666, 111)),
        ("FB19", "1200*800*1200mm", (846, 111)),
        ("FB20", "1200*1200*1000mm", (1023, 111)),
    ]
}


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("：", ":")).strip()


def normalize_size_value(value: str) -> str:
    value = clean_text(value)
    value = value.replace("×", "*")
    value = re.sub(r"\s*\*\s*", " x ", value)
    value = value.replace("φ", "Dia. ").replace("Φ", "Dia. ")
    value = value.replace("~", " to ")
    value = re.sub(r"\bH\s*(\d+)", r"H \1", value)
    value = re.sub(r"\s+mm", " mm", value)
    value = re.sub(r"(?<=\d)mm\b", " mm", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def formatted_dimensions(raw_dimensions: str) -> List[Dict[str, str]]:
    dimensions = clean_text(raw_dimensions)
    dimensions = dimensions.replace("；", ";")
    label_pattern = re.compile(
        r"(7 persons|Single|Table|Bench|Chair|Umbrella|Seat|Backrest)\s*:",
        re.I,
    )
    matches = list(label_pattern.finditer(dimensions))
    rows: List[Dict[str, str]] = []

    if matches and matches[0].start() > 0:
        prefix = dimensions[: matches[0].start()].strip(" ;,")
        if prefix and not prefix.lower().startswith("custom"):
            rows.append({"label": "Overall size", "value": normalize_size_value(prefix)})

    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(dimensions)
        label = match.group(1).title()
        value = dimensions[match.end():end].strip(" ;,")
        if value:
            rows.append({"label": label, "value": normalize_size_value(value)})

    if not rows:
        values = [part.strip() for part in re.split(r";| {2,}", dimensions) if part.strip()]
        for index, value in enumerate(values[:4]):
            rows.append(
                {
                    "label": "Overall size" if index == 0 else f"Option {index + 1}",
                    "value": normalize_size_value(value),
                }
            )

    return rows or [{"label": "Size", "value": "Custom sizing available"}]


def product_family(model: str) -> Tuple[str, str, str]:
    prefix = re.match(r"[A-Z]+", model).group(0)
    return CATEGORY_BY_PREFIX[prefix]


def parse_products_from_text(page_text: str, page_number: int) -> List[Dict[str, Any]]:
    models = list(re.finditer(r"Model:\s*([A-Z]+\d+)", page_text))
    products = []
    for index, match in enumerate(models):
        model = match.group(1)
        end = models[index + 1].start() if index + 1 < len(models) else len(page_text)
        block = clean_text(page_text[match.end():end])
        block = re.sub(r"\bArlau-\d+\b", "", block)
        for heading in CATEGORY_HEADINGS:
            block = block.replace(heading, "")
        block = re.sub(r"^Size\s*:?\s*", "", block, flags=re.I)
        block = re.sub(r"\s+\d{2}$", "", block).strip()
        if not block:
            block = "Custom sizing available"
        products.append(
            {
                "supplier_model": model,
                "dimensions": block,
                "page": page_number,
                "text_point": None,
            }
        )
    return products


def product_text_points(page: Any) -> Dict[str, Tuple[float, float]]:
    points: Dict[str, Tuple[float, float]] = {}

    def visitor(text: str, cm: List[float], tm: List[float], font_dict: Any, font_size: float) -> None:
        match = re.search(r"Model:\s*([A-Z]+\d+)", text.strip())
        if match:
            points[match.group(1)] = (float(tm[4]), float(tm[5]))

    page.extract_text(visitor_text=visitor)
    return points


def page_image_placements(page: Any) -> List[Dict[str, Any]]:
    placements = []
    width = float(page.mediabox.width)
    height = float(page.mediabox.height)

    def visitor(op: bytes, args: List[Any], cm: List[float], tm: List[float]) -> None:
        if op != b"Do":
            return
        name = args[0]
        xobject = page["/Resources"]["/XObject"][name].get_object()
        if xobject.get("/Subtype") != "/Image":
            return
        a, _b, _c, d, e, f = [float(v) for v in cm]
        x0, x1 = sorted((e, e + a))
        y0, y1 = sorted((f, f + d))
        if x1 < 0 or x0 > width or y1 < 0 or y0 > height:
            return
        area = abs(a * d)
        if area < 2500:
            return
        placements.append(
            {
                "ref": str(name).replace("/", ""),
                "bbox": (x0, y0, x1, y1),
                "center": ((x0 + x1) / 2, (y0 + y1) / 2),
                "area": area,
            }
        )

    page.extract_text(visitor_operand_before=visitor)
    return placements


def save_page_images(page: Any, page_number: int) -> Dict[str, Path]:
    saved: Dict[str, Path] = {}
    by_ref = {image.name.split(".")[0]: image for image in page.images}
    for image in page_image_placements(page):
        ref = image["ref"]
        source = by_ref.get(ref)
        if not source:
            continue
        output = IMAGE_DIR / f"source-p{page_number:02d}-{ref}.png"
        pil_image = source.image
        if pil_image.mode in ("RGBA", "LA"):
            base = Image.new("RGBA", pil_image.size, (255, 255, 255, 255))
            base.alpha_composite(pil_image.convert("RGBA"))
            pil_image = base.convert("RGB")
        else:
            pil_image = pil_image.convert("RGB")
        pil_image.thumbnail((1200, 900), Image.Resampling.LANCZOS)
        pil_image.save(output, "PNG", optimize=True)
        saved[ref] = output
    return saved


def trim_product_image(image: Image.Image) -> Image.Image:
    rgb = image.convert("RGB")
    background = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, background).convert("L")
    mask = diff.point(lambda pixel: 255 if pixel > 12 else 0)
    bbox = mask.getbbox()
    if not bbox:
        return rgb
    left, top, right, bottom = bbox
    width = right - left
    height = bottom - top
    if width < rgb.width * 0.16 or height < rgb.height * 0.16:
        return rgb
    pad_x = max(10, int(width * 0.08))
    pad_y = max(10, int(height * 0.08))
    left = max(0, left - pad_x)
    top = max(0, top - pad_y)
    right = min(rgb.width, right + pad_x)
    bottom = min(rgb.height, bottom + pad_y)
    return rgb.crop((left, top, right, bottom))


def remove_edge_white_background(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    width, height = rgba.size
    pixels = rgba.load()
    seen = set()
    queue = deque()

    def is_background(x: int, y: int) -> bool:
        r, g, b, _a = pixels[x, y]
        return r > 242 and g > 242 and b > 242 and max(r, g, b) - min(r, g, b) < 18

    for x in range(width):
        if is_background(x, 0):
            queue.append((x, 0))
        if is_background(x, height - 1):
            queue.append((x, height - 1))
    for y in range(height):
        if is_background(0, y):
            queue.append((0, y))
        if is_background(width - 1, y):
            queue.append((width - 1, y))

    while queue:
        x, y = queue.popleft()
        if (x, y) in seen or not is_background(x, y):
            continue
        seen.add((x, y))
        r, g, b, _a = pixels[x, y]
        pixels[x, y] = (r, g, b, 0)
        if x > 0:
            queue.append((x - 1, y))
        if x < width - 1:
            queue.append((x + 1, y))
        if y > 0:
            queue.append((x, y - 1))
        if y < height - 1:
            queue.append((x, y + 1))

    return rgba


def polish_product_image(source: Path, output: Path) -> None:
    product = trim_product_image(Image.open(source))
    canvas_width, canvas_height = 1200, 900
    canvas = Image.new("RGB", (canvas_width, canvas_height), (248, 250, 246))

    draw = ImageDraw.Draw(canvas)
    for y in range(canvas_height):
        blend = y / canvas_height
        shade = int(248 - blend * 12)
        draw.line((0, y, canvas_width, y), fill=(shade, min(250, shade + 2), max(238, shade - 1)))

    product.thumbnail((980, 690), Image.Resampling.LANCZOS)
    product = remove_edge_white_background(product)
    shadow = Image.new("RGBA", (canvas_width, canvas_height), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_width = int(product.width * 0.76)
    shadow_height = max(26, int(product.height * 0.08))
    shadow_x0 = (canvas_width - shadow_width) // 2
    shadow_y0 = min(canvas_height - 120, (canvas_height + product.height) // 2 - 24)
    shadow_draw.ellipse(
        (shadow_x0, shadow_y0, shadow_x0 + shadow_width, shadow_y0 + shadow_height),
        fill=(24, 34, 29, 44),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), shadow).convert("RGB")

    x = (canvas_width - product.width) // 2
    y = max(70, (canvas_height - product.height) // 2 - 26)
    canvas.paste(product, (x, y), product)
    canvas.save(output, "PNG", optimize=True)


def nearest_image_ref(point: Tuple[float, float], placements: List[Dict[str, Any]], used: set) -> str:
    if not placements:
        return ""
    x, y = point
    candidates = [placement for placement in placements if placement["ref"] not in used] or placements
    ranked = sorted(
        candidates,
        key=lambda placement: (
            math.hypot(placement["center"][0] - x, placement["center"][1] - (y + 80)),
            -placement["area"],
        ),
    )
    ref = ranked[0]["ref"]
    used.add(ref)
    return ref


def name_for_product(category: str, family: str, category_index: int) -> str:
    place = NAME_PLACES[(category_index - 1) % len(NAME_PLACES)]
    style = NAME_STYLES[category][((category_index - 1) // len(NAME_PLACES)) % len(NAME_STYLES[category])]
    family_name = family.title()
    if style.lower() in family.lower():
        return f"{place} {family_name}"
    return f"{place} {style} {family_name}"


def description_for_product(category: str) -> str:
    return DESCRIPTION_BY_CATEGORY[category]


def main() -> None:
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    FULFILLMENT_PATH.parent.mkdir(parents=True, exist_ok=True)
    for image in IMAGE_DIR.glob("*.png"):
        image.unlink()
    reader = PdfReader(PDF_PATH)

    parsed: List[Dict[str, Any]] = []
    for page_number in range(7, 34):
        if page_number in MANUAL_PRODUCTS:
            for model, dimensions, point in MANUAL_PRODUCTS[page_number]:
                parsed.append(
                    {
                        "supplier_model": model,
                        "dimensions": dimensions,
                        "page": page_number,
                        "text_point": point,
                    }
                )
            continue
        text = reader.pages[page_number - 1].extract_text() or ""
        page_products = parse_products_from_text(text, page_number)
        points = product_text_points(reader.pages[page_number - 1])
        for product in page_products:
            product["text_point"] = points.get(product["supplier_model"])
        parsed.extend(page_products)

    counters: Dict[str, int] = {}
    products = []
    fulfillment = []

    page_assets: Dict[int, Dict[str, Any]] = {}
    for page_number in sorted({item["page"] for item in parsed}):
        page = reader.pages[page_number - 1]
        page_assets[page_number] = {
            "placements": page_image_placements(page),
            "saved": save_page_images(page, page_number),
            "used_refs": set(),
        }

    for item in parsed:
        page_number = item["page"]
        assets = page_assets[page_number]
        ref = nearest_image_ref(
            item.get("text_point") or (0, 0),
            assets["placements"],
            assets["used_refs"],
        )

        category, code, family = product_family(item["supplier_model"])
        counters[code] = counters.get(code, 0) + 1
        public_model = f"URB-{code}-{counters[code]:03d}"
        source_image = assets["saved"].get(ref)
        final_image = IMAGE_DIR / f"{public_model}.png"
        if source_image and source_image.exists():
            polish_product_image(source_image, final_image)

        dimensions = item["dimensions"]
        product = {
            "public_model": public_model,
            "name": name_for_product(category, family, counters[code]),
            "category": category,
            "description": description_for_product(category),
            "dimensions": dimensions,
            "size_details": formatted_dimensions(dimensions),
            "use_cases": USE_CASES[category],
            "use_case_summary": USE_CASE_LABELS[category],
            "tags": [family, "schools", "parks"],
            "image": f"/static/arlau_product_images/{public_model}.png",
        }
        products.append(product)
        fulfillment.append(
            {
                "public_model": public_model,
                "supplier": "Chongqing Arlau Civic Equipment Manufacturing Co., Ltd",
                "supplier_model": item["supplier_model"],
                "catalog_page": page_number,
                "source_pdf": str(PDF_PATH),
                "dimensions": dimensions,
                "image_ref": ref,
                "category": category,
            }
        )

    PRODUCTS_PATH.write_text(json.dumps({"products": products}, indent=2), encoding="utf-8")
    FULFILLMENT_PATH.write_text(json.dumps({"fulfillment_mapping": fulfillment}, indent=2), encoding="utf-8")
    for image in IMAGE_DIR.glob("source-p*.png"):
        image.unlink()
    print(f"Wrote {len(products)} products to {PRODUCTS_PATH}")
    print(f"Wrote fulfillment mapping to {FULFILLMENT_PATH}")


if __name__ == "__main__":
    main()

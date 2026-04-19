import json
import mimetypes
import uuid
import zipfile
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Tuple
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from .creative import generate_creative
from .config import HOST, PORT
from .storage import Storage, utc_now_iso


storage = Storage()
STATIC_DIR = Path(__file__).resolve().parent / "static"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
QUOTE_DIR = DATA_DIR / "quote_requests"
PRODUCTS_PATH = STATIC_DIR / "arlau_products.json"
FULFILLMENT_PATH = DATA_DIR / "arlau_fulfillment_mapping.json"


def parse_json(handler: BaseHTTPRequestHandler) -> Dict[str, Any]:
    length = int(handler.headers.get("Content-Length", "0"))
    if length == 0:
        return {}
    raw = handler.rfile.read(length)
    return json.loads(raw.decode("utf-8"))


def send_json(handler: BaseHTTPRequestHandler, status: int, payload: Dict[str, Any]) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def send_file(handler: BaseHTTPRequestHandler, status: int, path: Path, content_type: str) -> None:
    body = path.read_bytes()
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def send_download(handler: BaseHTTPRequestHandler, path: Path, filename: str) -> None:
    body = path.read_bytes()
    handler.send_response(HTTPStatus.OK)
    handler.send_header(
        "Content-Type",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    handler.send_header("Content-Disposition", f'attachment; filename="{filename}"')
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def load_store_products() -> Dict[str, Dict[str, Any]]:
    products = json.loads(PRODUCTS_PATH.read_text(encoding="utf-8")).get("products", [])
    return {product["public_model"]: product for product in products}


def load_fulfillment_mapping() -> Dict[str, Dict[str, Any]]:
    mapping = json.loads(FULFILLMENT_PATH.read_text(encoding="utf-8")).get("fulfillment_mapping", [])
    return {item["public_model"]: item for item in mapping}


def xlsx_col(index: int) -> str:
    value = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        value = chr(65 + remainder) + value
    return value


def xlsx_cell(row_index: int, col_index: int, value: Any) -> str:
    ref = f"{xlsx_col(col_index)}{row_index}"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}"><v>{value}</v></c>'
    text = escape("" if value is None else str(value))
    return f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>'


def create_quote_xlsx(path: Path, rows: List[List[Any]]) -> None:
    worksheet_rows = []
    for row_index, row in enumerate(rows, start=1):
        cells = "".join(xlsx_cell(row_index, col_index, value) for col_index, value in enumerate(row, start=1))
        worksheet_rows.append(f'<row r="{row_index}">{cells}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<cols><col min="1" max="12" width="24" customWidth="1"/></cols>'
        f'<sheetData>{"".join(worksheet_rows)}</sheetData>'
        '</worksheet>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Quote Request" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("xl/workbook.xml", workbook_xml)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def create_quote_request(payload: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
    raw_items = payload.get("items", [])
    if not isinstance(raw_items, list) or not raw_items:
        return False, {"error": "quote must include at least one item"}

    products = load_store_products()
    fulfillment = load_fulfillment_mapping()
    quote_id = f"Q-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    created_at = utc_now_iso()
    contact = payload.get("contact", {}) if isinstance(payload.get("contact"), dict) else {}
    required_contact = {
        "name": str(contact.get("name", "")).strip(),
        "email": str(contact.get("email", "")).strip(),
        "phone": str(contact.get("phone", "")).strip(),
    }
    missing_contact = [label for label, value in required_contact.items() if not value]
    if missing_contact:
        return False, {"error": f"required buyer fields missing: {', '.join(missing_contact)}"}
    if "@" not in required_contact["email"] or "." not in required_contact["email"].split("@")[-1]:
        return False, {"error": "email must be a valid email address"}

    quote_name = str(payload.get("quote_name", "")).strip() or "Civora Quote"
    notes = str(payload.get("notes", "")).strip()

    items = []
    for raw_item in raw_items:
        model = str(raw_item.get("public_model", "")).strip()
        quantity = int(raw_item.get("quantity", 1) or 1)
        if model not in products or quantity <= 0:
            continue
        product = products[model]
        supplier = fulfillment.get(model, {})
        items.append(
            {
                "quantity": quantity,
                "public_model": model,
                "name": product.get("name", ""),
                "category": product.get("category", ""),
                "size": "; ".join(
                    f"{row.get('label')}: {row.get('value')}"
                    for row in product.get("size_details", [])
                ),
                "supplier_model": supplier.get("supplier_model", ""),
                "catalog_page": supplier.get("catalog_page", ""),
                "supplier": supplier.get("supplier", ""),
            }
        )

    if not items:
        return False, {"error": "quote items did not match active catalog products"}

    QUOTE_DIR.mkdir(parents=True, exist_ok=True)
    quote_payload = {
        "quote_id": quote_id,
        "quote_name": quote_name,
        "created_at": created_at,
        "status": "sent_to_fulfillment",
        "contact": {
            "name": required_contact["name"],
            "organization": str(contact.get("organization", "")).strip(),
            "email": required_contact["email"],
            "phone": required_contact["phone"],
            "project_location": str(contact.get("project_location", "")).strip(),
        },
        "notes": notes,
        "items": items,
    }

    quote_json_path = QUOTE_DIR / f"{quote_id}.json"
    quote_xlsx_path = QUOTE_DIR / f"{quote_id}.xlsx"
    quote_json_path.write_text(json.dumps(quote_payload, indent=2), encoding="utf-8")

    rows = [
        ["Quote Name", quote_name],
        ["Quote ID", quote_id],
        ["Created At", created_at],
        ["Status", "Sent to fulfillment"],
        ["Customer Name", quote_payload["contact"]["name"]],
        ["Organization", quote_payload["contact"]["organization"]],
        ["Email", quote_payload["contact"]["email"]],
        ["Phone", quote_payload["contact"]["phone"]],
        ["Project Location", quote_payload["contact"]["project_location"]],
        ["Notes", notes],
        [],
        [
            "Quantity",
            "Store Model",
            "Product Name",
            "Category",
            "Customer Size",
            "Supplier Model",
            "Catalog Page",
            "Supplier",
        ],
    ]
    rows.extend(
        [
            item["quantity"],
            item["public_model"],
            item["name"],
            item["category"],
            item["size"],
            item["supplier_model"],
            item["catalog_page"],
            item["supplier"],
        ]
        for item in items
    )
    create_quote_xlsx(quote_xlsx_path, rows)

    return True, {
        "quote_id": quote_id,
        "status": "sent_to_fulfillment",
        "items": items,
        "excel_url": f"/quotes/{quote_id}/excel",
    }


def validate_ad_payload(payload: Dict[str, Any]) -> Tuple[bool, str]:
    required = ["name", "media_url", "duration_sec", "start_at", "end_at"]
    for key in required:
        if key not in payload:
            return False, f"missing required field: {key}"

    try:
        datetime.fromisoformat(payload["start_at"])
        datetime.fromisoformat(payload["end_at"])
    except ValueError:
        return False, "start_at and end_at must be valid ISO datetime strings"

    if payload["duration_sec"] <= 0:
        return False, "duration_sec must be > 0"

    return True, ""


class AdAgentHandler(BaseHTTPRequestHandler):
    def _route(self) -> str:
        return urlparse(self.path).path

    def do_GET(self) -> None:
        route = self._route()
        if route == "/":
            self._serve_store()
            return

        if route == "/dashboard":
            self._serve_dashboard()
            return

        if route == "/creative-studio":
            self._serve_creative_studio()
            return

        if route == "/store":
            self._serve_store()
            return

        if route == "/quote-review":
            self._serve_quote_review()
            return

        if route.startswith("/quotes/") and route.endswith("/excel"):
            self._serve_quote_excel(route)
            return

        if route.startswith("/static/"):
            self._serve_static(route)
            return

        if route == "/health":
            send_json(self, HTTPStatus.OK, {"status": "ok", "ts": utc_now_iso()})
            return

        if route == "/ads":
            send_json(self, HTTPStatus.OK, {"ads": storage.list_ads()})
            return

        if route == "/devices":
            send_json(self, HTTPStatus.OK, {"devices": storage.list_devices()})
            return

        if route.startswith("/devices/") and route.endswith("/next"):
            parts = route.split("/")
            if len(parts) != 4:
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": "invalid route"})
                return
            device_id = parts[2]
            ad = storage.next_ad_for_device(device_id)
            if not ad:
                send_json(self, HTTPStatus.OK, {"ad": None, "reason": "no eligible active ad"})
                return
            send_json(self, HTTPStatus.OK, {"ad": ad})
            return

        if route == "/metrics/summary":
            send_json(self, HTTPStatus.OK, storage.metrics_summary())
            return

        send_json(self, HTTPStatus.NOT_FOUND, {"error": "route not found"})

    def _serve_dashboard(self) -> None:
        html = STATIC_DIR / "dashboard.html"
        if not html.exists():
            send_json(self, HTTPStatus.NOT_FOUND, {"error": "dashboard not found"})
            return
        send_file(self, HTTPStatus.OK, html, "text/html; charset=utf-8")

    def _serve_creative_studio(self) -> None:
        html = STATIC_DIR / "creative_studio.html"
        if not html.exists():
            send_json(self, HTTPStatus.NOT_FOUND, {"error": "creative studio not found"})
            return
        send_file(self, HTTPStatus.OK, html, "text/html; charset=utf-8")

    def _serve_store(self) -> None:
        html = STATIC_DIR / "store.html"
        if not html.exists():
            send_json(self, HTTPStatus.NOT_FOUND, {"error": "store not found"})
            return
        send_file(self, HTTPStatus.OK, html, "text/html; charset=utf-8")

    def _serve_quote_review(self) -> None:
        html = STATIC_DIR / "quote_review.html"
        if not html.exists():
            send_json(self, HTTPStatus.NOT_FOUND, {"error": "quote review not found"})
            return
        send_file(self, HTTPStatus.OK, html, "text/html; charset=utf-8")

    def _serve_quote_excel(self, route: str) -> None:
        parts = route.strip("/").split("/")
        if len(parts) != 3:
            send_json(self, HTTPStatus.BAD_REQUEST, {"error": "invalid quote download route"})
            return
        quote_id = parts[1]
        if not re_quote_id(quote_id):
            send_json(self, HTTPStatus.BAD_REQUEST, {"error": "invalid quote id"})
            return
        path = QUOTE_DIR / f"{quote_id}.xlsx"
        if not path.exists():
            send_json(self, HTTPStatus.NOT_FOUND, {"error": "quote excel not found"})
            return
        send_download(self, path, f"{quote_id}.xlsx")

    def _serve_static(self, route: str) -> None:
        name = route.replace("/static/", "", 1)
        if name.startswith(".") or "/." in name:
            send_json(self, HTTPStatus.BAD_REQUEST, {"error": "invalid static path"})
            return

        path = (STATIC_DIR / name).resolve()
        static_root = STATIC_DIR.resolve()
        if static_root not in path.parents and path != static_root:
            send_json(self, HTTPStatus.BAD_REQUEST, {"error": "invalid static path"})
            return

        if not path.exists() or not path.is_file():
            send_json(self, HTTPStatus.NOT_FOUND, {"error": "static file not found"})
            return

        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {
            "application/javascript",
            "application/json",
        }:
            content_type = f"{content_type}; charset=utf-8"
        send_file(self, HTTPStatus.OK, path, content_type)

    def do_POST(self) -> None:
        route = self._route()

        try:
            payload = parse_json(self)
        except json.JSONDecodeError:
            send_json(self, HTTPStatus.BAD_REQUEST, {"error": "invalid json"})
            return

        if route == "/devices/register":
            required = ["device_id", "name", "location"]
            missing = [k for k in required if k not in payload]
            if missing:
                send_json(
                    self,
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"missing required fields: {', '.join(missing)}"},
                )
                return
            payload.setdefault("tags", [])
            device = storage.register_device(payload)
            send_json(self, HTTPStatus.CREATED, {"device": device})
            return

        if route == "/devices/heartbeat":
            device_id = payload.get("device_id")
            if not device_id:
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": "device_id is required"})
                return
            device = storage.heartbeat(device_id)
            if not device:
                send_json(self, HTTPStatus.NOT_FOUND, {"error": "device not found"})
                return
            send_json(self, HTTPStatus.OK, {"device": device})
            return

        if route == "/ads":
            ok, message = validate_ad_payload(payload)
            if not ok:
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": message})
                return
            payload.setdefault("target_tags", [])
            ad = storage.create_ad(payload)
            send_json(self, HTTPStatus.CREATED, {"ad": ad})
            return

        if route == "/events/impression":
            required = ["ad_id", "device_id", "displayed_at"]
            missing = [k for k in required if k not in payload]
            if missing:
                send_json(
                    self,
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"missing required fields: {', '.join(missing)}"},
                )
                return
            try:
                datetime.fromisoformat(payload["displayed_at"])
            except ValueError:
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": "displayed_at must be ISO datetime"})
                return

            storage.track_impression(
                ad_id=int(payload["ad_id"]),
                device_id=str(payload["device_id"]),
                displayed_at=payload["displayed_at"],
            )
            send_json(self, HTTPStatus.CREATED, {"status": "recorded"})
            return

        if route == "/creative/generate":
            result = generate_creative(payload)
            if not result.get("ok"):
                send_json(self, HTTPStatus.BAD_REQUEST, {"error": result.get("error", "invalid input")})
                return
            send_json(
                self,
                HTTPStatus.OK,
                {
                    "mode": result["mode"],
                    "creative": result["creative"],
                    "warning": result.get("warning"),
                },
            )
            return

        if route == "/quotes":
            ok, result = create_quote_request(payload)
            if not ok:
                send_json(self, HTTPStatus.BAD_REQUEST, result)
                return
            send_json(self, HTTPStatus.CREATED, result)
            return

        send_json(self, HTTPStatus.NOT_FOUND, {"error": "route not found"})

    def log_message(self, format: str, *args: Any) -> None:
        return


def re_quote_id(value: str) -> bool:
    return len(value) <= 32 and all(char.isalnum() or char in {"-", "_"} for char in value)


def run() -> None:
    server = ThreadingHTTPServer((HOST, PORT), AdAgentHandler)
    print(f"Ad agent listening on http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    run()

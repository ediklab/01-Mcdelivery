"""
McDelivery India: backend vulnerable. Bug real.

- PUT /cart/<id> se traga cualquier campo del JSON, incluido `price`/`total`
  (mass assignment).
- POST /cart/<id>/checkout firma con RSA el orderDetails que ya esta en el
  carrito, sin recalcular el total con el catalogo. La firma certifica el
  dato manipulado, no el dato bueno.
"""
import json
import uuid
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from flask import Flask, jsonify, request
from flask_cors import CORS

CATALOG = {
    "burger": {"name": "Maharaja Mac", "price": 165},
    "fries":  {"name": "McFries Large", "price": 99},
    "coke":   {"name": "Coca-Cola",     "price": 60},
}

KEYS_DIR = Path("/app/keys")
PRIVATE_KEY = serialization.load_pem_private_key(
    (KEYS_DIR / "private.pem").read_bytes(), password=None
)

CARTS: dict[str, dict] = {}

app = Flask(__name__)
CORS(app)


@app.get("/catalog")
def catalog():
    return jsonify(CATALOG)


@app.get("/public_key")
def public_key():
    """
    Devuelve la public key en PEM. Cualquier verificador externo
    (procesador de pagos, auditor) la usa para verificar la firma del
    orderDetails. Aqui se separa quien firma de quien verifica.
    """
    pub_pem = (KEYS_DIR / "public.pem").read_bytes()
    return pub_pem, 200, {"Content-Type": "application/x-pem-file"}


@app.post("/cart")
def create_cart():
    cart_id = str(uuid.uuid4())[:8]
    CARTS[cart_id] = {"cart_id": cart_id, "items": [], "total": 0}
    return jsonify(CARTS[cart_id]), 201


@app.post("/cart/<cart_id>/items")
def add_items(cart_id):
    cart = CARTS.get(cart_id)
    if not cart:
        return jsonify({"error": "cart not found"}), 404

    data = request.get_json(force=True)
    sku = data.get("sku")
    qty = int(data.get("qty", 1))
    if sku not in CATALOG:
        return jsonify({"error": "sku not found"}), 400

    item = CATALOG[sku]
    cart["items"].append({"sku": sku, "name": item["name"], "qty": qty, "unit_price": item["price"]})
    cart["total"] = sum(i["qty"] * i["unit_price"] for i in cart["items"])
    return jsonify(cart)


@app.put("/cart/<cart_id>")
def update_cart(cart_id):
    """
    VULNERABLE — Mass Assignment / BOPLA.

    Acepta cualquier campo del JSON y lo aplica directo sobre el carrito.
    En particular, permite sobrescribir `total` (o `price` si lo metes)
    sin que nada lo recalcule.
    """
    cart = CARTS.get(cart_id)
    if not cart:
        return jsonify({"error": "cart not found"}), 404

    data = request.get_json(force=True) or {}
    for key, value in data.items():
        cart[key] = value

    return jsonify(cart)


@app.post("/cart/<cart_id>/checkout")
def checkout(cart_id):
    """
    Genera orderDetails y lo firma. NO recalcula total: usa lo que esta
    guardado en el carrito (que el atacante puede haber sobrescrito via PUT).
    """
    cart = CARTS.get(cart_id)
    if not cart:
        return jsonify({"error": "cart not found"}), 404

    order_details = {
        "cart_id": cart_id,
        "items": cart["items"],
        "total": cart["total"],
        "currency": "INR",
    }

    payload = json.dumps(order_details, sort_keys=True).encode()
    signature = PRIVATE_KEY.sign(
        payload,
        padding.PKCS1v15(),
        hashes.SHA256(),
    ).hex()

    return jsonify({"orderDetails": order_details, "signature": signature})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)

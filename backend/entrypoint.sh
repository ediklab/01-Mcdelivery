#!/bin/sh
set -e

KEYS_DIR="/app/keys"
mkdir -p "$KEYS_DIR"

if [ ! -f "$KEYS_DIR/private.pem" ]; then
  echo "[backend] generando keypair RSA en $KEYS_DIR"
  python -c "
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
with open('$KEYS_DIR/private.pem','wb') as f:
    f.write(priv.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
with open('$KEYS_DIR/public.pem','wb') as f:
    f.write(priv.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
"
fi

exec python app.py

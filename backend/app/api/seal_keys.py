"""Prints a new key pair for sealed requests: python -m app.api.seal_keys
SEAL_PRIVATE_KEY goes to the server .env (secret); VITE_SEAL_PUBLIC_KEY goes to the web app's build env (public)."""
import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

if __name__ == "__main__":
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    spki = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    print(f"SEAL_PRIVATE_KEY={base64.b64encode(pem).decode()}")
    print(f"VITE_SEAL_PUBLIC_KEY={base64.b64encode(spki).decode()}")

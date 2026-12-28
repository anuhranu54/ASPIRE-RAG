"""Adaptive Cryptographic Secret-Splitting & Controlled Reconstruction.

Implements Shamir's Secret Sharing over GF(256) (irreducible polynomial 0x11B)
combined with Fernet (AES-128-CBC + HMAC-SHA256) envelope encryption for CRITICAL chunks.
"""

from __future__ import annotations

import base64
import secrets
from cryptography.fernet import Fernet

from .config import CRITICAL_THRESHOLD, SENSITIVE_THRESHOLD
from .models import SecretShareRecord, SensitivityLevel

VAULT_NAMES = (
    "vault_alpha",
    "vault_beta",
    "vault_gamma",
    "vault_delta",
    "vault_epsilon",
)


def _gf_mul(a: int, b: int) -> int:
    """Multiply two bytes in GF(256) modulo x^8 + x^4 + x^3 + x + 1 (0x11B)."""
    result = 0
    for _ in range(8):
        if b & 1:
            result ^= a
        high_bit = a & 0x80
        a = (a << 1) & 0xFF
        if high_bit:
            a ^= 0x1B
        b >>= 1
    return result


def _gf_pow(a: int, power: int) -> int:
    result = 1
    base = a
    while power > 0:
        if power & 1:
            result = _gf_mul(result, base)
        base = _gf_mul(base, base)
        power >>= 1
    return result


_GF_INV = [0] + [_gf_pow(x, 254) for x in range(1, 256)]


def _gf_div(a: int, b: int) -> int:
    if b == 0:
        raise ZeroDivisionError("Division by zero in GF(256)")
    if a == 0:
        return 0
    return _gf_mul(a, _GF_INV[b])


def shamir_split_bytes(secret_bytes: bytes, k: int, n: int) -> list[tuple[int, bytes]]:
    """Split raw bytes into n Shamir shares requiring k shares to reconstruct."""
    if not (1 <= k <= n <= 255):
        raise ValueError("Thresholds must satisfy 1 <= k <= n <= 255")

    shares_buffers = [bytearray(len(secret_bytes)) for _ in range(n)]

    for byte_idx, secret_byte in enumerate(secret_bytes):
        # Random polynomial f(x) = secret_byte + a1*x + ... + a_{k-1}*x^{k-1}
        coeffs = [secret_byte] + list(secrets.token_bytes(k - 1))
        for share_pos in range(n):
            x = share_pos + 1
            # Horner's evaluation in GF(256)
            y = 0
            for coeff in reversed(coeffs):
                y = _gf_mul(y, x) ^ coeff
            shares_buffers[share_pos][byte_idx] = y

    return [(i + 1, bytes(buf)) for i, buf in enumerate(shares_buffers)]


def shamir_reconstruct_bytes(shares: list[tuple[int, bytes]]) -> bytes:
    """Reconstruct secret bytes from k or more (x, share_bytes) pairs using Lagrange interpolation."""
    if not shares:
        raise ValueError("At least one share is required for reconstruction")

    length = len(shares[0][1])
    if any(len(data) != length for _, data in shares):
        raise ValueError("All shares must have identical byte lengths")

    xs = [x for x, _ in shares]
    if len(set(xs)) != len(xs):
        raise ValueError("Share x-coordinates must be distinct")

    # Precompute Lagrange basis coefficients evaluated at x = 0:
    # lambda_i(0) = prod_{j != i} (x_j / (x_j ^ x_i))
    lambdas: list[int] = []
    for i, xi in enumerate(xs):
        num = 1
        den = 1
        for j, xj in enumerate(xs):
            if i == j:
                continue
            num = _gf_mul(num, xj)
            den = _gf_mul(den, xj ^ xi)
        lambdas.append(_gf_div(num, den))

    output = bytearray(length)
    for byte_idx in range(length):
        acc = 0
        for i, (_, data) in enumerate(shares):
            acc ^= _gf_mul(data[byte_idx], lambdas[i])
        output[byte_idx] = acc

    return bytes(output)


def split_chunk_adaptively(
    chunk_id: str,
    text: str,
    sensitivity: SensitivityLevel,
) -> tuple[int, int, str | None, str | None, list[SecretShareRecord]]:
    """Apply adaptive protection according to sensitivity level.

    Returns (threshold_k, total_n, public_text, encryption_key_b64, shares).
    """
    if sensitivity == SensitivityLevel.PUBLIC:
        return 1, 1, text, None, []

    raw_bytes = text.encode("utf-8")
    encryption_key_b64: str | None = None
    encrypted = False

    if sensitivity == SensitivityLevel.SENSITIVE:
        k, n = SENSITIVE_THRESHOLD
        payload = raw_bytes
    else:
        # CRITICAL: Encrypt with Fernet (AES + HMAC) first, then apply stronger (3-of-5) Shamir splitting
        k, n = CRITICAL_THRESHOLD
        key = Fernet.generate_key()
        encryption_key_b64 = key.decode("ascii")
        payload = Fernet(key).encrypt(raw_bytes)
        encrypted = True

    raw_shares = shamir_split_bytes(payload, k=k, n=n)
    share_records: list[SecretShareRecord] = []

    for idx, (x_coord, share_bytes) in enumerate(raw_shares):
        vault_name = VAULT_NAMES[idx % len(VAULT_NAMES)]
        payload_b64 = base64.b64encode(share_bytes).decode("ascii")
        preview_hex = share_bytes[:12].hex()
        share_records.append(
            SecretShareRecord(
                share_id=f"{chunk_id}_s{x_coord}",
                share_index=x_coord,
                vault_name=vault_name,
                threshold_k=k,
                total_n=n,
                encrypted=encrypted,
                share_payload_b64=payload_b64,
                preview_hex=preview_hex,
            )
        )

    return k, n, None, encryption_key_b64, share_records


def reconstruct_chunk_text(
    sensitivity: SensitivityLevel,
    public_text: str | None,
    shares: list[SecretShareRecord],
    threshold_k: int,
    encryption_key_b64: str | None = None,
) -> tuple[str, int]:
    """Reconstruct chunk plaintext using only the minimum required threshold k shares.

    Returns (reconstructed_text, shares_used).
    """
    if sensitivity == SensitivityLevel.PUBLIC:
        return public_text or "", 0

    if len(shares) < threshold_k:
        raise ValueError(
            f"Insufficient shares to reconstruct ({len(shares)} available, {threshold_k} required)"
        )

    selected = shares[:threshold_k]
    share_tuples = [
        (share.share_index, base64.b64decode(share.share_payload_b64))
        for share in selected
    ]
    reconstructed_payload = shamir_reconstruct_bytes(share_tuples)

    if sensitivity == SensitivityLevel.CRITICAL:
        if not encryption_key_b64:
            raise ValueError("Missing encryption key envelope for CRITICAL chunk reconstruction")
        decrypted = Fernet(encryption_key_b64.encode("ascii")).decrypt(reconstructed_payload)
        return decrypted.decode("utf-8"), len(selected)

    return reconstructed_payload.decode("utf-8"), len(selected)

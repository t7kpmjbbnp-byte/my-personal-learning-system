"""Synthetic trust snapshot manager with a pinned bootstrap root."""
from __future__ import annotations
import base64, hashlib, json, re, sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

_B64 = re.compile(r"^[A-Za-z0-9_-]+$")
_ROOT_TYP = "sach-troi-trust-snapshot+jws"
_PURPOSES = {"registry-signing", "policy-signing", "approval-signing"}
_STATUSES = {"active", "verify-only", "revoked"}

def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")

def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_bytes(value)).hexdigest()

def _b64decode(value: str) -> bytes:
    if not isinstance(value, str) or not _B64.fullmatch(value):
        raise ValueError("invalid base64url")
    raw = base64.b64decode(value + "=" * ((4-len(value)%4)%4), altchars=b"-_", validate=True)
    if base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != value:
        raise ValueError("non-canonical base64url")
    return raw

def _json(segment: str) -> dict:
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result: raise ValueError("duplicate JSON member")
            result[key] = value
        return result
    raw = _b64decode(segment)
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)
    if not isinstance(value, dict) or canonical_bytes(value) != raw:
        raise ValueError("non-canonical JSON")
    return value

def _time(value: Any) -> datetime:
    if not isinstance(value, str): raise ValueError("timestamp must be string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None: raise ValueError("timezone required")
    return parsed.astimezone(timezone.utc)

def _deny(code: str) -> dict:
    return {"accepted": False, "reasonCode": code}

def verify_root_signed_snapshot(token: str, now: str, *, pinned_root_key_id: str,
                                pinned_root_public_key: str, expected_issuer: str,
                                expected_audience: str) -> dict:
    try:
        if not isinstance(token, str) or len(token) > 65536: return _deny("INVALID_TOKEN")
        parts = token.split(".")
        if len(parts) != 3: return _deny("INVALID_JWS_SHAPE")
        header, claims, signature = _json(parts[0]), _json(parts[1]), _b64decode(parts[2])
        if header != {"alg":"EdDSA","kid":pinned_root_key_id,"typ":_ROOT_TYP,"v":1}:
            return _deny("ROOT_HEADER_MISMATCH")
        public = _b64decode(pinned_root_public_key)
        if len(public) != 32: return _deny("INVALID_PINNED_ROOT_KEY")
        Ed25519PublicKey.from_public_bytes(public).verify(
            signature, (parts[0]+"."+parts[1]).encode("ascii"))
        required = {"schemaVersion","issuer","audience","snapshotId","sequence",
                    "issuedAt","notBefore","expiresAt","payload","payloadDigest"}
        if set(claims) != required or claims["schemaVersion"] != 1:
            return _deny("INVALID_SNAPSHOT_CLAIMS")
        if claims["issuer"] != expected_issuer: return _deny("SNAPSHOT_ISSUER_MISMATCH")
        if claims["audience"] != expected_audience: return _deny("SNAPSHOT_AUDIENCE_MISMATCH")
        if not isinstance(claims["snapshotId"],str) or not claims["snapshotId"]:
            return _deny("INVALID_SNAPSHOT_ID")
        seq=claims["sequence"]
        if not isinstance(seq,int) or isinstance(seq,bool) or seq < 1:
            return _deny("INVALID_SNAPSHOT_SEQUENCE")
        payload=claims["payload"]
        if not isinstance(payload,dict) or claims["payloadDigest"] != digest(payload):
            return _deny("SNAPSHOT_DIGEST_MISMATCH")
        issued, nbf, expiry, current = tuple(_time(claims[k]) for k in
            ("issuedAt","notBefore","expiresAt")) + (_time(now),)
        if not issued <= nbf < expiry or issued > current or nbf > current:
            return _deny("SNAPSHOT_NOT_CURRENT")
        if current >= expiry: return _deny("SNAPSHOT_EXPIRED")
        return {"accepted":True,"claims":claims}
    except InvalidSignature: return _deny("ROOT_SIGNATURE_INVALID")
    except Exception: return _deny("MALFORMED_TRUST_SNAPSHOT")

def validate_snapshot_payload(payload: Any) -> dict:
    if not isinstance(payload,dict) or set(payload) != {
        "trustVersion","keys","revokedKeyIds","revokedArtifactIds"}:
        return _deny("INVALID_TRUST_PAYLOAD")
    if not isinstance(payload["trustVersion"],str) or not payload["trustVersion"]:
        return _deny("INVALID_TRUST_VERSION")
    if not isinstance(payload["keys"],list): return _deny("INVALID_TRUST_KEYS")
    seen=set()
    seen_public_keys=set()
    for item in payload["keys"]:
        if not isinstance(item,dict) or set(item) != {
            "keyId","purpose","status","publicKey","notBefore","signingNotAfter","notAfter"}:
            return _deny("INVALID_TRUST_KEY_RECORD")
        kid=item["keyId"]
        if not isinstance(kid,str) or not kid or kid in seen:
            return _deny("DUPLICATE_OR_INVALID_TRUST_KEY_ID")
        seen.add(kid)
        if (not isinstance(item["purpose"], str) or item["purpose"] not in _PURPOSES
                or not isinstance(item["status"], str) or item["status"] not in _STATUSES):
            return _deny("INVALID_TRUST_KEY_ROLE_OR_STATUS")
        try:
            public_key=_b64decode(item["publicKey"])
            if len(public_key) != 32:
                return _deny("INVALID_TRUST_PUBLIC_KEY")
            if public_key in seen_public_keys:
                return _deny("DUPLICATE_TRUST_PUBLIC_KEY")
            seen_public_keys.add(public_key)
            start, signing_end, end = tuple(_time(item[k]) for k in
                ("notBefore","signingNotAfter","notAfter"))
            if not start < signing_end <= end: return _deny("INVALID_TRUST_KEY_LIFETIME")
        except Exception: return _deny("INVALID_TRUST_KEY_MATERIAL_OR_LIFETIME")
    for field in ("revokedKeyIds","revokedArtifactIds"):
        values=payload[field]
        if not isinstance(values,list) or not all(isinstance(x,str) and x for x in values) or len(values)!=len(set(values)):
            return _deny("INVALID_REVOCATION_LIST")
    return {"accepted":True}

class TrustSnapshotManager:
    """Install/read root-authenticated snapshots with a local SQLite sequence floor."""
    def __init__(self,database: str|Path,*,pinned_root_key_id: str,
                 pinned_root_public_key: str,expected_issuer: str,
                 expected_audience: str,busy_timeout_ms: int=5000):
        self.database=str(database); self.pinned_root_key_id=pinned_root_key_id
        self.pinned_root_public_key=pinned_root_public_key
        self.expected_issuer=expected_issuer; self.expected_audience=expected_audience
        self.busy_timeout_ms=busy_timeout_ms
        self._initialize()
    def _connect(self):
        db=sqlite3.connect(self.database,timeout=self.busy_timeout_ms/1000)
        db.execute(f"PRAGMA busy_timeout={int(self.busy_timeout_ms)}")
        db.execute("PRAGMA synchronous=FULL")
        return db
    def _initialize(self):
        Path(self.database).parent.mkdir(parents=True,exist_ok=True)
        with closing(self._connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS trust_snapshot_state (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), sequence INTEGER NOT NULL,
                snapshot_id TEXT NOT NULL, snapshot_digest TEXT NOT NULL,
                payload_json TEXT NOT NULL, expires_at TEXT NOT NULL, installed_at TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS trust_snapshot_history (
                sequence INTEGER PRIMARY KEY, snapshot_id TEXT NOT NULL UNIQUE,
                snapshot_digest TEXT NOT NULL, installed_at TEXT NOT NULL)""")
    def install(self,token: str,now: str) -> dict:
        verified=verify_root_signed_snapshot(token,now,pinned_root_key_id=self.pinned_root_key_id,
            pinned_root_public_key=self.pinned_root_public_key,expected_issuer=self.expected_issuer,
            expected_audience=self.expected_audience)
        if not verified["accepted"]: return verified
        claims=verified["claims"]; payload=claims["payload"]
        valid=validate_snapshot_payload(payload)
        if not valid["accepted"]: return valid
        seq=claims["sequence"]; snap_digest=digest(payload)
        encoded=canonical_bytes(payload).decode("utf-8"); installed_at=_time(now).isoformat()
        try:
            with closing(self._connect()) as db:
                db.execute("BEGIN IMMEDIATE")
                current=db.execute("SELECT sequence,snapshot_digest FROM trust_snapshot_state WHERE singleton=1").fetchone()
                if current:
                    if seq < current[0]:
                        db.rollback(); return _deny("TRUST_SNAPSHOT_ROLLBACK")
                    if seq == current[0]:
                        db.rollback()
                        if snap_digest == current[1]:
                            return {"accepted":True,"reasonCode":"ALREADY_INSTALLED","sequence":seq,"snapshotDigest":snap_digest}
                        return _deny("TRUST_SEQUENCE_CONFLICT")
                db.execute("""INSERT INTO trust_snapshot_state
                    (singleton,sequence,snapshot_id,snapshot_digest,payload_json,expires_at,installed_at)
                    VALUES (1,?,?,?,?,?,?) ON CONFLICT(singleton) DO UPDATE SET
                    sequence=excluded.sequence,snapshot_id=excluded.snapshot_id,
                    snapshot_digest=excluded.snapshot_digest,payload_json=excluded.payload_json,
                    expires_at=excluded.expires_at,installed_at=excluded.installed_at""",
                    (seq,claims["snapshotId"],snap_digest,encoded,claims["expiresAt"],installed_at))
                db.execute("INSERT INTO trust_snapshot_history VALUES (?,?,?,?)",
                    (seq,claims["snapshotId"],snap_digest,installed_at))
                db.commit()
            return {"accepted":True,"reasonCode":"TRUST_SNAPSHOT_INSTALLED",
                    "sequence":seq,"snapshotId":claims["snapshotId"],"snapshotDigest":snap_digest}
        except sqlite3.IntegrityError: return _deny("TRUST_SNAPSHOT_SEQUENCE_CONFLICT")
        except sqlite3.Error: return _deny("TRUST_SNAPSHOT_STORE_FAILURE")
    def current(self,now: str) -> dict:
        try:
            with closing(self._connect()) as db:
                row=db.execute("""SELECT sequence,snapshot_id,snapshot_digest,payload_json,expires_at
                    FROM trust_snapshot_state WHERE singleton=1""").fetchone()
            if not row: return _deny("TRUST_SNAPSHOT_NOT_INSTALLED")
            if _time(now) >= _time(row[4]): return _deny("TRUST_SNAPSHOT_EXPIRED")
            return {"accepted":True,"sequence":row[0],"snapshotId":row[1],
                    "snapshotDigest":row[2],"payload":json.loads(row[3])}
        except Exception: return _deny("TRUST_SNAPSHOT_STORE_FAILURE")
    def key_for(self,key_id: str,purpose: str,now: str,*,artifact_issued_at: str) -> dict:
        """Resolve a verification key only for artifacts issued in its signing window."""
        snap=self.current(now)
        if not snap["accepted"]: return snap
        for record in snap["payload"]["keys"]:
            if record["keyId"] != key_id: continue
            if key_id in snap["payload"]["revokedKeyIds"] or record["status"]=="revoked":
                return _deny("TRUST_KEY_REVOKED")
            if record["purpose"] != purpose: return _deny("TRUST_KEY_PURPOSE_MISMATCH")
            if record["status"] not in {"active","verify-only"}: return _deny("TRUST_KEY_NOT_TRUSTED")
            current=_time(now)
            signed_at=_time(artifact_issued_at)
            start, signing_end, end=tuple(_time(record[k]) for k in ("notBefore","signingNotAfter","notAfter"))
            if signed_at > current: return _deny("TRUST_ARTIFACT_TIME_INVALID")
            if not start <= signed_at <= signing_end:
                return _deny("TRUST_KEY_SIGNING_WINDOW_CLOSED")
            if current >= end: return _deny("TRUST_KEY_OUTSIDE_VALIDITY")
            return {"accepted":True,"key":record}
        return _deny("TRUST_KEY_NOT_FOUND")
    def artifact_is_revoked(self,artifact_id: str,now: str) -> dict:
        if not isinstance(artifact_id,str) or not artifact_id:
            return _deny("INVALID_ARTIFACT_ID")
        snap=self.current(now)
        if not snap["accepted"]: return snap
        revoked=artifact_id in snap["payload"]["revokedArtifactIds"]
        return {"accepted":not revoked,"reasonCode":"TRUST_ARTIFACT_REVOKED" if revoked else "TRUST_ARTIFACT_ACTIVE"}
    def history(self) -> list[dict]:
        with closing(self._connect()) as db:
            rows=db.execute("SELECT sequence,snapshot_id,snapshot_digest,installed_at FROM trust_snapshot_history ORDER BY sequence").fetchall()
        return [{"sequence":r[0],"snapshotId":r[1],"snapshotDigest":r[2],"installedAt":r[3]} for r in rows]

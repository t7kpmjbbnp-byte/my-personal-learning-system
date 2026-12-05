const K = new Uint32Array([
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
  0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
  0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
  0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
  0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
  0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
]);
const INITIAL = new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
const DOMAIN = "SACH-TROI-EVENT-CHAIN\u0000v1\n";
const ZERO_HASH = "0".repeat(64);
const encoder = new TextEncoder();

function rotateRight(value, bits) {
  return (value >>> bits) | (value << (32 - bits));
}

export function sha256Hex(input) {
  const bytes = typeof input === "string" ? encoder.encode(input) : input;
  if (!(bytes instanceof Uint8Array)) throw new TypeError("SHA-256 input must be a string or Uint8Array");
  const bitLength = bytes.length * 8;
  const paddedLength = Math.ceil((bytes.length + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLength);
  padded.set(bytes);
  padded[bytes.length] = 0x80;
  const view = new DataView(padded.buffer);
  const high = Math.floor(bitLength / 0x100000000);
  const low = bitLength >>> 0;
  view.setUint32(paddedLength - 8, high, false);
  view.setUint32(paddedLength - 4, low, false);

  const hash = new Uint32Array(INITIAL);
  const words = new Uint32Array(64);
  for (let offset = 0; offset < paddedLength; offset += 64) {
    for (let i = 0; i < 16; i++) words[i] = view.getUint32(offset + i * 4, false);
    for (let i = 16; i < 64; i++) {
      const x = words[i - 15], y = words[i - 2];
      const s0 = rotateRight(x, 7) ^ rotateRight(x, 18) ^ (x >>> 3);
      const s1 = rotateRight(y, 17) ^ rotateRight(y, 19) ^ (y >>> 10);
      words[i] = (words[i - 16] + s0 + words[i - 7] + s1) >>> 0;
    }
    let [a,b,c,d,e,f,g,h] = hash;
    for (let i = 0; i < 64; i++) {
      const s1 = rotateRight(e, 6) ^ rotateRight(e, 11) ^ rotateRight(e, 25);
      const choice = (e & f) ^ (~e & g);
      const t1 = (h + s1 + choice + K[i] + words[i]) >>> 0;
      const s0 = rotateRight(a, 2) ^ rotateRight(a, 13) ^ rotateRight(a, 22);
      const majority = (a & b) ^ (a & c) ^ (b & c);
      const t2 = (s0 + majority) >>> 0;
      h=g; g=f; f=e; e=(d+t1)>>>0; d=c; c=b; b=a; a=(t1+t2)>>>0;
    }
    hash[0]=(hash[0]+a)>>>0; hash[1]=(hash[1]+b)>>>0;
    hash[2]=(hash[2]+c)>>>0; hash[3]=(hash[3]+d)>>>0;
    hash[4]=(hash[4]+e)>>>0; hash[5]=(hash[5]+f)>>>0;
    hash[6]=(hash[6]+g)>>>0; hash[7]=(hash[7]+h)>>>0;
  }
  return Array.from(hash, (word) => word.toString(16).padStart(8, "0")).join("");
}

function compareCodePoints(left, right) {
  const a = Array.from(left, (char) => char.codePointAt(0));
  const b = Array.from(right, (char) => char.codePointAt(0));
  const count = Math.min(a.length, b.length);
  for (let i = 0; i < count; i++) if (a[i] !== b[i]) return a[i] - b[i];
  return a.length - b.length;
}

function canonicalValue(value, seen) {
  if (value === null || typeof value === "boolean" || typeof value === "string") return JSON.stringify(value);
  if (typeof value === "number") {
    if (!Number.isSafeInteger(value)) throw new TypeError("Canonical JSON permits only safe integers");
    return JSON.stringify(value);
  }
  if (typeof value !== "object") throw new TypeError("Unsupported canonical JSON value");
  if (seen.has(value)) throw new TypeError("Canonical JSON does not permit cycles");
  seen.add(value);
  let result;
  if (Array.isArray(value)) {
    const ownKeys = Reflect.ownKeys(value);
    if (ownKeys.some((key) => key !== "length" && (typeof key !== "string" || !/^(0|[1-9]\\d*)$/.test(key) || Number(key) >= value.length))) {
      throw new TypeError("Canonical JSON arrays cannot have extra properties");
    }
    const items = [];
    for (let index = 0; index < value.length; index++) {
      if (!Object.prototype.hasOwnProperty.call(value, index)) throw new TypeError("Canonical JSON arrays cannot be sparse");
      items.push(canonicalValue(value[index], seen));
    }
    result = "[" + items.join(",") + "]";
  } else {
    const prototype = Object.getPrototypeOf(value);
    if (prototype !== Object.prototype && prototype !== null) throw new TypeError("Canonical JSON requires plain objects");
    const ownKeys = Reflect.ownKeys(value);
    if (ownKeys.some((key) => typeof key !== "string")) throw new TypeError("Canonical JSON does not permit symbol keys");
    const keys = ownKeys.sort(compareCodePoints);
    result = "{" + keys.map((key) => {
      const descriptor = Object.getOwnPropertyDescriptor(value, key);
      if (!descriptor?.enumerable || !Object.prototype.hasOwnProperty.call(descriptor, "value")) {
        throw new TypeError("Canonical JSON requires enumerable data properties");
      }
      return JSON.stringify(key) + ":" + canonicalValue(descriptor.value, seen);
    }).join(",") + "}";
  }
  seen.delete(value);
  return result;
}

export function canonicalJson(value) {
  return canonicalValue(value, new Set());
}

export function createChainRecord({ sequence, kind, occurredAt, payload, previousHash = ZERO_HASH }) {
  if (!Number.isSafeInteger(sequence) || sequence < 1) throw new TypeError("sequence must be a positive safe integer");
  if (typeof kind !== "string" || !/^[a-z][a-z0-9._-]{0,95}$/.test(kind)) throw new TypeError("kind is invalid");
  if (typeof occurredAt !== "string" || !Number.isFinite(Date.parse(occurredAt))) throw new TypeError("occurredAt must be a parseable timestamp");
  if (typeof previousHash !== "string" || !/^[a-f0-9]{64}$/.test(previousHash)) throw new TypeError("previousHash must be lowercase SHA-256 hex");
  const record = { sequence, kind, occurredAt: new Date(occurredAt).toISOString(), payload, previousHash };
  const recordHash = sha256Hex(DOMAIN + canonicalJson(record));
  return { ...record, recordHash };
}

export function verifyChain(records) {
  if (!Array.isArray(records)) throw new TypeError("records must be an array");
  let previousHash = ZERO_HASH;
  for (let index = 0; index < records.length; index++) {
    const record = records[index];
    const expectedSequence = index + 1;
    const expectedKeys = ["kind", "occurredAt", "payload", "previousHash", "recordHash", "sequence"];
    if (!record || typeof record !== "object" ||
        Reflect.ownKeys(record).length !== expectedKeys.length ||
        expectedKeys.some((key) => !Object.prototype.hasOwnProperty.call(record, key))) {
      return { valid: false, reason: "record_shape_invalid", sequence: expectedSequence };
    }
    if (record.sequence !== expectedSequence) {
      return { valid: false, reason: "sequence_mismatch", sequence: expectedSequence };
    }
    if (record.previousHash !== previousHash) {
      return { valid: false, reason: "previous_hash_mismatch", sequence: expectedSequence };
    }
    let expected;
    try {
      expected = createChainRecord(record);
    } catch {
      return { valid: false, reason: "record_invalid", sequence: expectedSequence };
    }
    if (record.recordHash !== expected.recordHash) {
      return { valid: false, reason: "record_hash_mismatch", sequence: expectedSequence };
    }
    previousHash = record.recordHash;
  }
  return { valid: true, sequence: records.length, headHash: previousHash };
}

export const EVENT_CHAIN_ZERO_HASH = ZERO_HASH;

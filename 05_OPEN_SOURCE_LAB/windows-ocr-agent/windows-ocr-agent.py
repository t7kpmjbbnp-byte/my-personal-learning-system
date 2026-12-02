import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
import keyring
from getpass import getpass
from pathlib import Path

API = "https://sach-troi-sync.h4grph4ms2.workers.dev"
CFG_DIR = Path.home() / ".sach-troi-ocr"
CFG = CFG_DIR / "config.json"
LIMIT = 2 * 1024 * 1024

class AgentError(Exception): pass

CREDENTIAL_SERVICE = "sach-troi-windows-ocr-agent"
CREDENTIAL_USER = "laptop-pairing-token"

def _credential_backend():
    backend = keyring.get_keyring()
    backend_name = backend.__class__.__module__ + "." + backend.__class__.__name__
    if sys.platform != "win32" or "Windows" not in backend_name or getattr(backend, "priority", 0) <= 0:
        raise AgentError("Không tìm thấy Windows Credential Manager; dừng để tránh lưu mã ghép dạng văn bản.")
    return backend

def _write_config(data):
    temporary = CFG.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(CFG)

def config():
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads(CFG.read_text(encoding="utf-8")) if CFG.exists() else {}
    if not isinstance(data, dict):
        raise AgentError("Tệp cấu hình không hợp lệ.")
    data.setdefault("api", API)
    data.setdefault("language", "vie+eng")
    if data["api"] != API:
        raise AgentError("API Worker không nằm trong danh sách được phép.")
    _credential_backend()
    token = keyring.get_password(CREDENTIAL_SERVICE, CREDENTIAL_USER)
    legacy_token = data.pop("token", None)
    if legacy_token:
        if not isinstance(legacy_token, str) or len(legacy_token) != 64 or any(c not in "0123456789abcdef" for c in legacy_token):
            raise AgentError("Mã ghép cũ trong config không hợp lệ.")
        if token and token != legacy_token:
            raise AgentError("Mã trong Credential Manager khác mã cũ; không tự ghi đè.")
        keyring.set_password(CREDENTIAL_SERVICE, CREDENTIAL_USER, legacy_token)
        token = legacy_token
        _write_config(data)
        print("Đã chuyển mã ghép cũ vào Windows Credential Manager và xóa khỏi config.")
    if not token:
        print("Dán mã ghép một lần từ mục Nguồn tài liệu trên iPhone.")
        token = getpass("Mã ghép (ẩn): ").strip()
        if len(token) != 64 or any(c not in "0123456789abcdef" for c in token):
            raise AgentError("Mã ghép không hợp lệ.")
        keyring.set_password(CREDENTIAL_SERVICE, CREDENTIAL_USER, token)
        print("Đã lưu mã ghép trong Windows Credential Manager.")
    if len(token) != 64 or any(c not in "0123456789abcdef" for c in token):
        raise AgentError("Mã ghép trong Credential Manager không hợp lệ.")
    _write_config(data)
    return {"token": token, **data}

class Client:
    def __init__(self, cfg): self.api, self.token = cfg.get("api", API).rstrip("/"), cfg["token"]
    def call(self, method, path, body=None, raw=False):
        data = body
        headers = {"Authorization": "Bearer " + self.token, "Cache-Control": "no-store"}
        if isinstance(body, dict):
            data = json.dumps(body, ensure_ascii=False).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.api + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=90) as res:
                payload = res.read(25 * 1024 * 1024 + 1)
                if len(payload) > 25 * 1024 * 1024: raise AgentError("Phản hồi quá lớn.")
                return payload if raw else json.loads(payload.decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read(2000).decode("utf-8", "replace")
            try: detail = json.loads(detail).get("error", detail)
            except Exception: pass
            raise AgentError("Worker HTTP %s: %s" % (e.code, detail))
        except urllib.error.URLError as e: raise AgentError("Không kết nối được Worker: %s" % e.reason)

def tesseract_path(explicit):
    candidates = [explicit, shutil.which("tesseract"), r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"]
    for p in candidates:
        if p and (Path(p).is_file() or shutil.which(p)): return p
    raise AgentError("Không tìm thấy Tesseract OCR.")

def check_languages(exe, language):
    result = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=20)
    installed = set((result.stdout + result.stderr).split())
    missing = [x for x in language.split("+") if x not in installed]
    if result.returncode or missing: raise AgentError("Tesseract thiếu ngôn ngữ: " + ", ".join(missing or ["không khởi động được"]))

def heartbeat(client, job_id, lease, stop, lost):
    while not stop.wait(90):
        try: client.call("POST", "/v1/intake/jobs/%s/heartbeat" % job_id, {"leaseId": lease})
        except Exception as e:
            print("[cảnh báo] Gia hạn lease thất bại:", e, file=sys.stderr); lost.set(); return

def render(source, kind, count, folder):
    if kind == "application/pdf":
        try: import fitz
        except ImportError: raise AgentError("Thiếu PyMuPDF: cài requirements.txt.")
        doc = fitz.open(stream=source, filetype="pdf")
        if doc.page_count != count: raise AgentError("Số trang PDF không khớp hồ sơ.")
        paths = []
        for i, page in enumerate(doc):
            path = folder / ("page-%03d.png" % (i+1))
            page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).save(path); paths.append(path)
        doc.close(); return paths
    if kind in ("image/jpeg", "image/png", "image/heic"):
        if count != 1: raise AgentError("Ảnh đơn phải khai báo một trang.")
        try:
            from PIL import Image
            if kind == "image/heic":
                import pillow_heif
                pillow_heif.register_heif_opener()
            import io
            im = Image.open(io.BytesIO(source)); im.load()
            path = folder / "page-001.png"; im.convert("RGB").save(path); return [path]
        except ImportError: raise AgentError("Thiếu Pillow hoặc pillow-heif cho HEIC; cài requirements.txt.")
    raise AgentError("Định dạng không hỗ trợ.")

def ocr(exe, path, language):
    result = subprocess.run([exe, str(path), "stdout", "-l", language, "--psm", "3"], capture_output=True, timeout=180)
    if result.returncode: raise AgentError("Tesseract lỗi: " + result.stderr.decode("utf-8", "replace")[-500:])
    return result.stdout.decode("utf-8", "replace").replace("\x00", "").strip()

def process(client, job, lease, exe, language):
    stop, lost = threading.Event(), threading.Event()
    thread = threading.Thread(target=heartbeat, args=(client, job["id"], lease, stop, lost), daemon=True); thread.start()
    try:
        q = urllib.parse.urlencode({"leaseId": lease})
        source = client.call("GET", "/v1/intake/jobs/%s/source?%s" % (job["id"], q), raw=True)
        if len(source) != job["sizeBytes"] or hashlib.sha256(source).hexdigest() != job["sha256"]:
            raise AgentError("File tải về không khớp size/SHA-256.")
        with tempfile.TemporaryDirectory(prefix="sach-troi-ocr-") as temp:
            paths = render(source, job["contentType"], job["pageCount"], Path(temp))
            pages = []
            for i, path in enumerate(paths, 1):
                if lost.is_set(): raise AgentError("Lease đã mất, dừng gửi kết quả.")
                print("OCR trang %s/%s..." % (i, len(paths)))
                pages.append({"pageNumber": i, "text": ocr(exe, path, language)})
            if lost.is_set(): raise AgentError("Lease đã mất.")
            version = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=10).stdout.splitlines()[0]
            report = {"sourceSha256": job["sha256"], "engine": "Tesseract", "engineVersion": version, "language": language, "pages": pages}
            payload = json.dumps({"leaseId": lease, "report": report}, ensure_ascii=False).encode()
            if len(payload) > LIMIT: raise AgentError("Báo cáo vượt giới hạn 2 MiB, không gửi một phần.")
            client.call("POST", "/v1/intake/jobs/%s/result" % job["id"], {"leaseId": lease, "report": report})
            print("[xong] Đã gửi OCR; hãy mở iPhone để kiểm tra.")
    finally:
        stop.set(); thread.join(timeout=2)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--poll-seconds", type=int, default=10)
    ap.add_argument("--tesseract")
    args = ap.parse_args()
    if not 3 <= args.poll_seconds <= 300: ap.error("--poll-seconds phải từ 3 đến 300")
    try:
        cfg = config(); exe = tesseract_path(args.tesseract); lang = cfg.get("language", "vie+eng")
        check_languages(exe, lang); client = Client(cfg)
        print("OCR agent sẵn sàng; file được xử lý cục bộ. Ctrl+C để dừng.")
        while True:
            data = client.call("GET", "/v1/intake/jobs")
            job = data.get("job")
            if not job:
                if args.once: print("Không có hồ sơ đang chờ."); return 0
                time.sleep(args.poll_seconds); continue
            print("[nhận việc]", job.get("title", job["id"]))
            try: process(client, job, data["leaseId"], exe, lang)
            except Exception as e: print("[lỗi]", e, file=sys.stderr)
            if args.once: return 0
    except KeyboardInterrupt: print("Đã dừng."); return 0
    except Exception as e: print("[khởi chạy thất bại]", e, file=sys.stderr); return 2

if __name__ == "__main__": raise SystemExit(main())

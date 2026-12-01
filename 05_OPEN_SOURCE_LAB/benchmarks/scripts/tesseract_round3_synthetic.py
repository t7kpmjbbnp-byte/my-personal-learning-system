#!/usr/bin/env python3
"""Repeatable synthetic Vietnamese OCR benchmark for Tesseract; never reads external inputs."""
from __future__ import annotations
import argparse, csv, hashlib, json, re, resource, shutil, struct, subprocess, time, unicodedata
from pathlib import Path
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

W, H = A4
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s).casefold()).strip()

def lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j-1] + (ca != cb)))
        prev = cur
    return prev[-1]

def score(ref, got):
    a, b = norm(ref), norm(got)
    return {"CER_percent": round(100 * lev(a, b) / max(1, len(a)), 3),
            "WER_percent": round(100 * lev(a.split(), b.split()) / max(1, len(a.split())), 3)}

def make_pdf(path):
    pdfmetrics.registerFont(TTFont("DV", FONT))
    c = canvas.Canvas(str(path), pagesize=A4)
    prose = [
        "Mã mẫu: SYN-ROUND3-001",
        "Thông tin: Tài liệu được tạo hoàn toàn bằng dữ liệu giả lập.",
        "Thông số: nhiệt độ 37,8 °C; huyết áp 118/76 mmHg.",
        "Chỉ số A: 138 mmol/L; chỉ số B: 4,1 mmol/L; giá trị C: 132 g/L.",
        "Kết luận: đây là mẫu kiểm thử kỹ thuật, không phải hồ sơ bệnh án."
    ]
    c.setFont("DV", 17); c.drawString(48, H-65, "PHIẾU THỬ NGHIỆM TỔNG HỢP VN-DOC-ROUND3")
    c.setFont("DV", 11)
    for i, line in enumerate(prose): c.drawString(48, H-115-i*30, line)
    c.showPage()
    table = [["Mã mẫu","Thông số","Giá trị","Đơn vị"],["SYN-01","Nhiệt độ","37,8","độ C"],
             ["SYN-02","Áp lực","118/76","mmHg"],["SYN-03","Chỉ số A","138","mmol/L"],
             ["SYN-04","Chỉ số B","4,1","mmol/L"]]
    widths, x0, ytop, rh = [105,145,105,110], 48, H-115, 44
    edges = [x0]
    for width in widths: edges.append(edges[-1] + width)
    c.setFont("DV", 16); c.drawString(48, H-60, "BẢNG SỐ LIỆU TỔNG HỢP")
    c.setFont("DV", 10)
    for r, row in enumerate(table):
        y = ytop-r*rh-rh
        for col, value in enumerate(row):
            c.rect(edges[col], y, widths[col], rh)
            c.drawCentredString((edges[col]+edges[col+1])/2, y+rh/2-4, value)
    c.showPage()
    nodes = {"ĐIỂM A":(110,H-210),"ĐIỂM B":(285,H-340),"ĐIỂM C":(460,H-210)}
    c.setFont("DV", 16); c.drawString(48,H-60,"HÌNH VÀ CHÚ THÍCH")
    for label,(x,y) in nodes.items():
        c.circle(x,y,43); c.setFont("DV",11); c.drawCentredString(x,y-4,label)
    c.line(150,H-235,245,H-315); c.line(325,H-315,420,H-235)
    c.setFont("DV",10); c.drawString(48,H-470,"Chú thích: Điểm A → Điểm B → Điểm C")
    c.save()
    return prose, table, edges, ytop, rh, nodes

def ocr_page(path, psm):
    header = path.read_bytes()[:24]
    iw, ih = struct.unpack(">II", header[16:24])
    tsv = subprocess.check_output(["tesseract",str(path),"stdout","-l","vie","--psm",str(psm),"tsv"],text=True,stderr=subprocess.DEVNULL)
    tokens = []
    for row in csv.DictReader(tsv.splitlines(), delimiter="\t"):
        txt = (row.get("text") or "").strip()
        try: conf = float(row.get("conf","-1"))
        except ValueError: conf = -1
        if txt and conf >= 0:
            tokens.append((txt,int(row["left"]),int(row["top"]),int(row["width"]),int(row["height"])))
    return iw, ih, tokens

def run(pdf, out, gt):
    t0 = time.perf_counter()
    subprocess.run(["pdftoppm","-png","-r","300",str(pdf),str(out/"page")],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    pages = sorted(out.glob("page-*.png"))
    if len(pages) != 3: raise RuntimeError("Expected three rendered pages")
    outputs, table_cells, node_checks = [], [["" for _ in range(4)] for _ in range(5)], []
    for page_no, path in enumerate(pages,1):
        iw, ih, tokens = ocr_page(path, 6 if page_no == 1 else 11)
        text = " ".join(t[0] for t in tokens)
        outputs.append({"pageIndex":page_no,"tokenCount":len(tokens),"text":text})
        scale = iw/W
        if page_no == 2:
            xedges = [v*scale for v in gt[2]]
            ytop = (H-gt[3])*scale
            rh = gt[4]*scale
            for txt,l,t,w,h in tokens:
                cx,cy = l+w/2,t+h/2
                col = next((j for j in range(4) if xedges[j] <= cx < xedges[j+1]),None)
                row = int((cy-ytop)//rh) if cy >= ytop else -1
                if col is not None and 0 <= row < 5: table_cells[row][col] = (table_cells[row][col]+" "+txt).strip()
        if page_no == 3:
            # Target the label band inside each known synthetic node. Whole-page PSM 11
            # misses these short labels; crop excludes the circle edge and caption.
            roi_dir = out / "node-roi"
            roi_dir.mkdir(exist_ok=True)
            with Image.open(path) as page_image:
                for index, (label, (nx, ny)) in enumerate(gt[5].items(), start=1):
                    cx, cy = nx*scale, (H-ny)*scale
                    half_w, half_h = 45*scale, 10*scale
                    crop = page_image.crop((int(cx-half_w), int(cy-half_h),
                                            int(cx+half_w), int(cy+half_h)))
                    crop = crop.resize((crop.width*2, crop.height*2))
                    crop_path = roi_dir / f"node-{index}.png"
                    crop.save(crop_path)
                    roi_text = subprocess.check_output(
                        ["tesseract", str(crop_path), "stdout", "-l", "vie", "--psm", "11"],
                        text=True, stderr=subprocess.DEVNULL
                    ).strip()
                    local = " ".join(t[0] for t in tokens if
                        ((t[1]+t[3]/2-cx)**2+(t[2]+t[4]/2-cy)**2)**0.5 <= 43*scale)
                    node_checks.append({
                        "label": label, "ocr_text_inside_node": local,
                        "whole_page_exact": norm(label) == norm(local),
                        "roi_ocr_text": roi_text, "roi_exact": norm(label) == norm(roi_text),
                    })
    exact = sum(norm(table_cells[r][c]) == norm(gt[1][r][c]) for r in range(5) for c in range(4))
    return {"seconds":round(time.perf_counter()-t0,3),"pages":outputs,
            "prose":score("PHIẾU THỬ NGHIỆM TỔNG HỢP VN-DOC-ROUND3\n"+"\n".join(gt[0]),outputs[0]["text"]),
            "table":{"exact_cells":exact,"total_cells":20,"ocr_cells":table_cells},
            "diagram":{"node_checks":node_checks,"whole_page_detected_inside_node_regions":sum(x["whole_page_exact"] for x in node_checks),"roi_detected_labels":sum(x["roi_exact"] for x in node_checks),"total":3,
                       "edge_detection":"not implemented"},
            "page_provenance":{"expected":[1,2,3],"observed":[x["pageIndex"] for x in outputs],"all_present":len(outputs)==3}}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--out",type=Path,default=Path("round3-output")); ap.add_argument("--repeat",type=int,default=2); a=ap.parse_args()
    if not shutil.which("tesseract") or not shutil.which("pdftoppm"): raise SystemExit("tesseract and pdftoppm are required")
    langs=subprocess.check_output(["tesseract","--list-langs"],text=True,stderr=subprocess.STDOUT)
    if not re.search(r"^vie$",langs,re.M): raise SystemExit("Tesseract vie language data missing")
    a.out.mkdir(parents=True,exist_ok=True); pdf=a.out/"synthetic_round3.pdf"; gt=make_pdf(pdf)
    runs=[]
    for i in range(a.repeat):
        d=a.out/f"repeat-{i+1}"; d.mkdir(exist_ok=True); runs.append(run(pdf,d,gt))
    normalized=[[norm(p["text"]) for p in r["pages"]] for r in runs]
    result={"benchmark":"VN-DOC-ROUND3","syntheticOnly":True,"tool":"Tesseract 5.5.0 / vie",
            "renderDpi":300,"repeatCount":a.repeat,"repeatableOCRText":all(x==normalized[0] for x in normalized[1:]),
            "peakChildProcessRssKb":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            "pdfSha256":hashlib.sha256(pdf.read_bytes()).hexdigest(),"runs":runs}
    (a.out/"results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"benchmark":result["benchmark"],"repeatable":result["repeatableOCRText"],
        "peakChildProcessRssKb":result["peakChildProcessRssKb"],
        "runs":[{"seconds":r["seconds"],"CER":r["prose"]["CER_percent"],"WER":r["prose"]["WER_percent"],
                 "tableExactCells":r["table"]["exact_cells"],"diagramWholePageLabels":r["diagram"]["whole_page_detected_inside_node_regions"],
                 "diagramRoiLabels":r["diagram"]["roi_detected_labels"],
                 "pageProvenance":r["page_provenance"]["all_present"]} for r in runs]},ensure_ascii=False,indent=2))
if __name__ == "__main__": main()

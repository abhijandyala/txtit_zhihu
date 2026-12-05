PDF=b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
JPG=b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01"+b"\x00"*100+b"\xff\xd9"
def test_files(owner):
    r=owner.post("/files",files={"file":("tscheck-price.pdf",PDF,"application/pdf")}); assert r.status_code in (200,201),r.text
    r2=owner.post("/files",files={"file":("tscheck-pic.jpg",JPG,"image/jpeg")}); assert r2.status_code in (200,201),r2.text
    r3=owner.post("/files",files={"file":("bad.exe",b"MZ"+b"\0"*50,"application/octet-stream")}); assert r3.status_code in (400,413,415,422)
    r4=owner.post("/files",files={"file":("big.pdf",PDF+b"\0"*(16*1024*1024),"application/pdf")}); assert r4.status_code in (400,413,415,422)
    files=owner.get("/files").json(); files=files.get("files",files) if isinstance(files,dict) else files
    names=[f.get("filename") or f.get("name") or f.get("original_name") for f in files]
    assert "tscheck-price.pdf" in str(files) and "tscheck-pic.jpg" in str(files)
    fid=[f for f in files if "tscheck-price.pdf" in str(f)][0]
    fid=fid.get("file_id") or fid.get("id")
    assert owner.delete(f"/files/{fid}").status_code in (200,204)
    assert "tscheck-price.pdf" not in str(owner.get("/files").json())

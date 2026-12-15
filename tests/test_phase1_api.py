from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from conftest import wait_for_job


def make_seat_image_bytes(fmt="PNG", transparent=False) -> bytes:
    mode = "RGBA" if transparent else "RGB"
    background = (255, 255, 255, 0) if transparent else "white"
    image = Image.new(mode, (1000, 700), background)
    draw = ImageDraw.Draw(image)
    colours = [(220, 38, 38), (37, 99, 235), (5, 150, 105), (217, 119, 6)]
    for row in range(5):
        for col in range(10):
            x = 100 + col * 78
            y = 140 + row * 82
            colour = colours[(row + col) % len(colours)]
            draw.rounded_rectangle([x, y, x + 48, y + 42], radius=8, fill=colour, outline="black", width=2)
    draw.rectangle([250, 35, 750, 90], fill=(15, 23, 42))
    buffer = BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


def make_vector_pdf_bytes() -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(width / 2, height - 45, "STAGE")
    pdf.setFont("Helvetica", 9)
    for row in range(4):
        row_label = chr(ord("A") + row)
        for col in range(8):
            x = 90 + col * 52
            y = height - 150 - row * 58
            pdf.setFillColorRGB(0.85, 0.2, 0.55)
            pdf.roundRect(x, y, 34, 30, 5, stroke=1, fill=1)
            pdf.setFillColorRGB(1, 1, 1)
            pdf.drawCentredString(x + 17, y + 11, f"{row_label}{col + 1}")
    pdf.setFillColorRGB(0, 0, 0)
    pdf.drawString(90, 80, "Orchestra")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def make_raster_pdf_bytes() -> bytes:
    image_bytes = make_seat_image_bytes("PNG")
    from reportlab.lib.utils import ImageReader

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.drawImage(ImageReader(BytesIO(image_bytes)), 0, 0, width=width, height=height)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def submit_and_wait(client, filename, data, content_type, **form):
    response = client.post(
        "/api/v1/layout-jobs",
        files={"file": (filename, data, content_type)},
        data=form,
    )
    assert response.status_code == 202, response.text
    job_id = response.json()["job_id"]
    job = wait_for_job(client, job_id)
    assert job["status"] == "succeeded", job
    result_response = client.get(f"/api/v1/layout-jobs/{job_id}/result")
    assert result_response.status_code == 200, result_response.text
    return job_id, job, result_response.json()


def test_health_and_frontend(client):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["phase"] == 1
    assert "learned_seat_detection" in health.json()["not_yet_implemented"]
    # Root must show only the new v10 demo, not the old primitive dashboard.
    index = client.get("/", follow_redirects=False)
    assert index.status_code == 307
    assert index.headers["location"] == "/demo.html"
    demo = client.get("/demo.html")
    assert demo.status_code == 200
    assert "Save to server" in demo.text


def test_rejects_spoofed_or_unsupported_file(client):
    response = client.post(
        "/api/v1/layout-jobs",
        files={"file": ("layout.pdf", b"not really a pdf", "application/pdf")},
    )
    assert response.status_code == 415


def test_colour_image_candidates_are_not_pink_only(client):
    _, _, result = submit_and_wait(
        client, "seats.png", make_seat_image_bytes("PNG"), "image/png"
    )
    assert result["classification"]["kind"] == "raster_image"
    assert len(result["classical_candidates"]) >= 40
    assert all(item["label"] is None for item in result["classical_candidates"])
    assert result["candidate_diagnostics"]["candidate_score_is_calibrated_confidence"] is False
    assert result["source"]["sha256"]
    assert result["coordinate_spaces"]["source"]["unit"] == "px"


def test_transparent_png_is_composited_and_reported(client):
    _, _, result = submit_and_wait(
        client,
        "transparent.png",
        make_seat_image_bytes("PNG", transparent=True),
        "image/png",
    )
    assert result["source"]["image"]["has_alpha"] is True
    assert result["source"]["image"]["alpha_composited_on"] == "white"
    assert len(result["classical_candidates"]) >= 40


def test_vector_pdf_classification_extraction_and_artifacts(client):
    job_id, job, result = submit_and_wait(
        client,
        "vector-layout.pdf",
        make_vector_pdf_bytes(),
        "application/pdf",
        page_number=1,
        dpi=180,
    )
    assert result["classification"]["kind"] == "vector_text"
    assert result["classification"]["representation_level"] == "individual_symbol_candidate"
    assert result["extraction"]["counts"]["characters"] >= 40
    assert result["extraction"]["counts"]["rectangles"] + result["extraction"]["counts"]["curves"] >= 20
    assert result["source"]["page_count"] == 1
    assert result["coordinate_spaces"]["source"]["name"] == "pdf_points_top_left"
    assert result["classical_candidates"]
    assert result["classical_candidates"][0]["source_geometry"]["coordinate_space"] == "pdf_points_top_left"
    assert job["diagnostics"]
    artifact_names = {item["name"] for item in result["artifacts"]}
    assert "pdf_page_candidate_overlay.png" in artifact_names
    artifact = client.get(f"/api/v1/layout-jobs/{job_id}/artifacts/pdf_page_candidate_overlay.png")
    assert artifact.status_code == 200
    assert artifact.headers["content-type"].startswith("image/png")


def test_raster_pdf_classification(client):
    _, _, result = submit_and_wait(
        client,
        "scanned-layout.pdf",
        make_raster_pdf_bytes(),
        "application/pdf",
        page_number=1,
        dpi=150,
    )
    assert result["classification"]["kind"] in {"raster_image", "hybrid"}
    assert result["classification"]["evidence"]["raster_image_page_coverage"] >= 0.5
    assert len(result["classical_candidates"]) >= 30


def test_invalid_page_fails_job_with_diagnostics(client):
    response = client.post(
        "/api/v1/layout-jobs",
        files={"file": ("vector-layout.pdf", make_vector_pdf_bytes(), "application/pdf")},
        data={"page_number": 99, "dpi": 150},
    )
    assert response.status_code == 202
    job = wait_for_job(client, response.json()["job_id"])
    assert job["status"] == "failed"
    assert "page count" in job["error"]["message"]
    assert job["diagnostics"]

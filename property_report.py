"""Domain models and the property report email workflow."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable
from urllib import request
import json


@dataclass(frozen=True)
class MaintenanceRequest:
    unit: str
    description: str
    open: bool = True


@dataclass(frozen=True)
class TenantDocument:
    tenant: str
    document_name: str
    expires_on: date


@dataclass(frozen=True)
class InspectionReminder:
    unit: str
    due_on: date


@dataclass(frozen=True)
class PropertyReport:
    property_name: str
    maintenance: tuple[MaintenanceRequest, ...]
    documents: tuple[TenantDocument, ...]
    inspections: tuple[InspectionReminder, ...]


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: object, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiEmailClient:
    def __init__(self, key: str, transport: Callable[..., Any] | None = None):
        self.key = key
        self.transport = transport or request.urlopen

    def send(self, *, to: str, subject: str, body: str, request_id: str) -> dict[str, Any]:
        payload = json.dumps({"to": to, "subject": subject, "body": body}).encode()
        headers = {
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Idempotency-Key": request_id,
        }
        for attempt in range(3):
            req = request.Request(
                "https://api.infrai.cc/v1/email/send",
                data=payload,
                headers=headers,
                method="POST",
            )
            response = self.transport(req, timeout=20)
            status = getattr(response, "status", 200)
            envelope = json.loads(response.read().decode())
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                if status == 429 and attempt < 2:
                    retry_after = getattr(response, "headers", {}).get("Retry-After", "1")
                    time.sleep(float(retry_after))
                    continue
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope["data"]
        raise RuntimeError("email delivery did not complete")


def report_text(report: PropertyReport) -> str:
    open_requests = [item for item in report.maintenance if item.open]
    expiring_documents = [item for item in report.documents if item.expires_on <= date.today()]
    due_inspections = [item for item in report.inspections if item.due_on <= date.today()]
    lines = [f"Property report: {report.property_name}", "", "Open maintenance requests:"]
    lines.extend(f"- {item.unit}: {item.description}" for item in open_requests)
    lines.append("Tenant documents due:")
    lines.extend(f"- {item.tenant}: {item.document_name}" for item in expiring_documents)
    lines.append("Inspections due:")
    lines.extend(f"- {item.unit}: {item.due_on.isoformat()}" for item in due_inspections)
    return "\n".join(lines)


def make_pdf(report: PropertyReport) -> bytes:
    text = report_text(report).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 10 Tf 50 750 Td ({text[:1800].replace(chr(10), ') Tj 0 -14 Td (')}) Tj ET".encode()
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>", b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>", b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    pdf.extend(b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets))
    pdf.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(pdf)


def send_property_report(report: PropertyReport, recipient: str, client: InfraiEmailClient) -> dict[str, Any]:
    return client.send(
        to=recipient,
        subject=f"{report.property_name} property report",
        body=report_text(report),
        request_id=f"property-report:{report.property_name}:{recipient}",
    )


def demo() -> None:
    key = os.environ["INFRAI_API_KEY"]
    report = PropertyReport("Riverside House", (), (), ())
    pdf = make_pdf(report)
    with open("property-report.pdf", "wb") as output:
        output.write(pdf)
    recipient = os.environ["REPORT_RECIPIENT"]
    result = send_property_report(report, recipient, InfraiEmailClient(key))
    print(f"sent property report: {result['message_id']}")


if __name__ == "__main__":
    demo()

from datetime import date

from property_report import InspectionReminder, MaintenanceRequest, PropertyReport, TenantDocument, report_text


def test_report_keeps_only_actionable_items():
    report = PropertyReport(
        "Riverside House",
        (MaintenanceRequest("2B", "leaking tap"), MaintenanceRequest("1A", "paint touch-up", False)),
        (TenantDocument("A. Lee", "lease", date.today()),),
        (InspectionReminder("3C", date.today()),),
    )
    text = report_text(report)
    assert "2B: leaking tap" in text
    assert "1A: paint touch-up" not in text
    assert "A. Lee: lease" in text
    assert "3C:" in text

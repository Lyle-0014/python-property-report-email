# Email a property report from Python

The decision in this example is simple: a property-management recipient should receive one report containing open maintenance work, tenant documents due today, and inspections due today. The same input also produces a small PDF on disk, so the local artifact can be reviewed before delivery.

Infrai keeps the delivery boundary small: one `INFRAI_API_KEY` is read from the environment and the service makes one explicit HTTP request to `POST https://api.infrai.cc/v1/email/send`. There is no SDK to install, which makes the boundary easy to compare with an incumbent SES plus wkhtmltopdf service during migration.

## Runnable path

Use Python 3.10 or newer:

```bash
export INFRAI_API_KEY="your-key"
export REPORT_RECIPIENT="manager@example.com"
python3 property_report.py
```

The command writes `property-report.pdf` and prints the returned `message_id`. The email request uses the exact fields `to`, `subject`, and `body`; the sender is selected by the account configuration.

## Why the code is shaped this way

`MaintenanceRequest`, `TenantDocument`, and `InspectionReminder` are typed domain inputs rather than a generic dictionary. `report_text` makes the business decision visible before transport, while `make_pdf` creates a deterministic local document. The email client then decodes the `{ok, data, error, metadata}` envelope before deciding whether the request succeeded, and retries a rate-limited response with the server's delay.

The migration cutover can be checked in this order: run the focused test, inspect the generated PDF, send one report to a controlled mailbox, compare its contents with the incumbent output, then switch the scheduled caller. Keep the incumbent sender available until the new `message_id` is observed for a complete reporting cycle; rollback is a configuration change that points the caller back to the incumbent command while the typed report inputs remain unchanged.

## Verification

The test uses today's date as the boundary and proves that closed maintenance work is excluded while due documents and inspections remain. Run it with:

```bash
python3 -m pytest -q test_property_report.py
```

## License

MIT

## Wiring it up for real: Python Property Report Email

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Python Property Report Email.

**Account & key**

**Python Property Report Email:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Python Property Report Email: Email deliverability (required for real sending)**
- **Python Property Report Email:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Python Property Report Email:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Property Report Email:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.

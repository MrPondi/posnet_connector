# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Frappe/ERPNext app (`posnet_connector`, requires `erpnext` and `polish_payments`, which requires `woocommerce_conduit`) that prints fiscal receipts on a Posnet fiscal printer, over the network. It talks the printer's own POSNET protocol on its TCP port, as InsERT's Menedżer Urządzeń Zewnętrznych did for Subiekt nexo, without such a device manager. The shop's printer is a **Posnet Temo Online**, on the same network as ERPNext.

It is the printer half of polish_payments' fiscal receipts: polish_payments invoices the shop's orders once paid; a consumer's order (no NIP) first waits as a Fiscal Receipt, a doctype of polish_payments' that keeps its fiscal state. When staff print one, polish_payments calls the hook `fiscal_printer`, then makes and submits the Sales Invoice. This app implements that hook. It knows nothing of KSeF: ksef_bridge sends every submitted invoice, with no check of the receipt, and isn't a dependency.

The repo root is the app dir; the Python package is the nested `posnet_connector/` folder. The Frappe module is `posnet_connector/posnet_connector/` ("Posnet Connector"), which will hold all doctypes.

**Status:** nothing is built yet: the app is its scaffold. [ROADMAP.md](ROADMAP.md) is the implementation plan, with what was read of the POSNET protocol so far. The Architecture below is the design it follows, all of it planned: keep it true as code lands.

## Development setup

The bench is the frappe_docker devcontainer that `development/CLAUDE.md` and polish_payments' [CLAUDE.md](../polish_payments/CLAUDE.md) describe: edit from the host (`/home/dev/workspace/frappe_docker/development/frappe-bench/apps/posnet_connector`, where git is), run bench only in the container `frappe_docker_devcontainer-frappe-1` (bench at `/workspace/development/frappe-bench`), start it with `/home/dev/workspace/frappe_docker/development/start-frappe.sh`. The one site is `development.localhost` (developer mode, `allow_tests`), company Prestige Garden. The app is in the bench's `apps.txt` but not yet installed on the site: `bench --site development.localhost install-app posnet_connector` when the first doctype lands.

The app is on its own branch `version-16`, like the bench's Frappe 16 and ERPNext 16. polish_payments' [ROADMAP.md](../polish_payments/ROADMAP.md) ("Invoices once an order is paid in full, and their fiscal receipts") is the other half of the design: read it before changing what the hook takes or answers.

## Commands

Run bench in the container, from the bench root:

```bash
docker exec -u frappe -w /workspace/development/frappe-bench frappe_docker_devcontainer-frappe-1 bash -lc '<bench command>'
```

```bash
bench --site development.localhost migrate                       # after doctype JSON, custom field or patch changes
bench --site development.localhost clear-cache
bench --site development.localhost run-tests --app posnet_connector
bench build --app posnet_connector
```

`bench start`'s worker keeps the code it started with: restart bench after changing code a job runs. For a quick script against the site, run a file with `env/bin/python` that `os.chdir("sites")`, then calls `frappe.init("development.localhost")` and `frappe.connect()`; it must be under `/workspace`, and not be named like a standard library module. Delete it after.

Lint/format (in the app dir): `pre-commit run --all-files` (ruff, eslint, prettier); `git add` new files first. Python style: **tabs**, double quotes, line length 110, target py314 (`[tool.ruff]` in `pyproject.toml`).

CI calls the custom apps' shared workflows in woocommerce_conduit (`.github/workflows/` there, `@version-16`; see its `.github/shared-ci/README.md`). `ci.yml` installs ERPNext, woocommerce_conduit (`version-16`), polish_payments (`version-16`) and the app on the Frappe and ERPNext versions pinned in conduit's `versions.yml` (v16.65.0 / v16.63.0, what the bench runs), then runs `run-tests --app posnet_connector`; `linter.yml` runs pre-commit, Frappe's Semgrep rules and pip-audit. prestige_garden's Integration also installs this app with all the others.

## Roadmap and follow-ups

[ROADMAP.md](ROADMAP.md) is the plan and lists what is still to be built, each entry with why it matters and where to start. Add to it whenever you come across a feature to build, a gap, or a follow-up that the current task won't cover. Put a choice the user or the accountant has to make under Open questions. Remove an entry in the commit that does it.

## Architecture (planned)

- **Where things belong.** polish_payments owns the rule (which sales are printed), the Fiscal Receipt and its fiscal state, the print and the invoice made after it, and everything that makes a receipt print exactly once across a rollback. This app owns the printer: its settings, the protocol, and the answer to one receipt. It never writes the Fiscal Receipt or the Sales Invoice; its form script for the Fiscal Receipt only shows, as an error banner, the failure polish_payments wrote there (one of three categories: invalid order, printer failed, not tried).
- **The hook.** `fiscal_printer = "posnet_connector.receipt.print_receipt"`, `print_receipt(receipt: dict) -> dict`; polish_payments calls the last app's (`frappe.get_hooks("fiscal_printer")[-1]`). Its exact shape is in ROADMAP.md ("The contract with polish_payments"), a copy of polish_payments' to change together. It takes one Fiscal Receipt as plain data (`fiscal_receipt`, `order` (the shop's order number, for the receipt's footer), `company`, `currency`, `lines`, `payments`, `total`; gross, rounded to the grosz, lines and payments each adding up to the total; the Sales Order's items first, then the shipping and fees polish_payments makes into lines from its charges; the payments are the advances that pay it) and answers an `outcome`: Printed (`receipt_no`, `printed_at` in Poland's time, `printer_id`), Offline (nothing was sent: no connection, or the printer's lock busy), Refused (nothing fiscal was printed; `category` `invalid_order` for this app's own checks, `printer_failed` for the printer's refusal or its clock disagreeing; `code`, `message`) or Uncertain (the connection was lost after the receipt began, and its outcome couldn't be read back), each with the exchange's `log`. polish_payments calls it only while its switch (`print_receipts_before_invoices`, one for the whole site) is on; this app has no such switch.
- **One Posnet Printer per Company**: host, port (default 6666), enabled, a Test Connection button that prints nothing, the VAT slots as the printer has them, the payment types by Mode of Payment (a table staff edit, filled with defaults on a new printer). Printer configuration lives there, never in code or site config.
- **The client** (`posnet.py`) speaks POSNET frames over TCP: CRC-16/XMODEM, Windows-1250, a token on every command. One connection at a time, under one lock. Unreachable before a receipt begins is Offline at once, never retried; a connection dropped after it began is reconnected and the outcome read from the printer.

## Gotchas

- **Every receipt on a fiscalised printer is real**, with legal weight: it can't be undone. There is no test mode. Never print on the shop's printer to try code; a non-fiscal printout (`formstart`) is the safe way to check the connection.
- Tests never reach a printer: they run against a fake printer (a local TCP server that speaks the frames), and the client refuses a real connection under `frappe.in_test`. Tests that log errors patch `frappe.log_error` (the Error Log outlives the rollback).
- **The protocol has no password and no encryption.** Never forward the printer's port outside the shop's network.
- The printer serves one client at a time: while Subiekt nexo's device manager holds it, ERPNext can't print, and the other way round.
- POSNET text is Windows-1250. A character it lacks must be replaced before sending, or the receipt garbles or is refused.
- The 2010 protocol specification read so far is for the Thermal printers; the Temo Online's own programmer's instructions, for its firmware, are the source of truth (ROADMAP.md).
- Frappe 16's `IntegrationTestCase` rolls back once a test class is done, not after each test. Never import `erpnext.tests.utils`: it commits ERPNext's whole set of test records.
- Don't hand-edit inside a doctype's auto-generated `DF` types block: export it with `TypeExporter(frappe.get_doc("DocType", name)).export_types()` (`frappe.types.exporter`) and let ruff format it.

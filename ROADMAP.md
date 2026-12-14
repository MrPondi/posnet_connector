# Roadmap

The plan of `posnet_connector`, by phase. Nothing is built yet. Each entry says why it matters and where to start. Remove an entry in the commit that does it, and move its design into CLAUDE.md's Architecture.

## What it is for

A sale to a buyer without a NIP is registered on the fiscal printer before its invoice may exist. polish_payments invoices an order once it is paid in full. When the order has no NIP, it makes a **Fiscal Receipt** instead (a doctype of polish_payments', named from its own series, `PAR-.YYYY.-`), which waits for staff to print it: printing calls its hook `fiscal_printer`, then makes and submits the Sales Invoice in the same transaction, dated with the receipt. No consumer invoice waits as a draft, as invoice numbers are final and gapless (a deleted draft leaves a hole). ksef_bridge then sends every submitted invoice to KSeF and emails it to the customer, with no check of the receipt, so this app doesn't depend on it. Printing happens only while polish_payments' switch is on ("Print Fiscal Receipts Before Consumer Invoices", `print_receipts_before_invoices`); until the old finance program is retired it is off, and every invoice is submitted with nothing printed. This app doesn't check it, as polish_payments calls the hook only while it is on. The whole flow, and how a receipt prints exactly once across a rollback, is in polish_payments' [ROADMAP.md](https://github.com/MrPondi/polish_payments/blob/version-16/ROADMAP.md) ("Invoices once an order is paid in full, and their fiscal receipts").

This app is the printer's side: it takes one Fiscal Receipt and prints it on the shop's **Posnet Temo Online**, over the network, as InsERT's Menedżer Urządzeń Zewnętrznych does for Subiekt nexo today. ERPNext runs on the same network as the printer, which is off most of the time: staff turn it on when they print.

## The contract with polish_payments

polish_payments' hook, agreed with the user (2026-12-13), changed for the Fiscal Receipt (2026-12-14). This is a copy of polish_payments' [ROADMAP.md](https://github.com/MrPondi/polish_payments/blob/version-16/ROADMAP.md) ("The hook is agreed first"): change both together. This app is built against it, without waiting for the rest of polish_payments' side.

```python
# this app's hooks.py; polish_payments calls the last app's: frappe.get_hooks("fiscal_printer")[-1]
fiscal_printer = "posnet_connector.receipt.print_receipt"

def print_receipt(receipt: dict) -> dict: ...

receipt = {
	"fiscal_receipt": "PAR-2027-00012",  # the Fiscal Receipt's name, for the connector's lock and log only
	"order": "12345",  # the shop's order number (the Sales Order's po_no), printed in the receipt's footer
	"company": "Prestige Garden",  # says which printer
	"currency": "PLN",  # any other: Refused, invalid order
	"lines": [  # the Sales Order's items, then its shipping and fees (a line per VAT rate)
		{"name": "Robot koszący …", "qty": 1.0, "rate": 6699.0, "amount": 6699.0, "discount": 0.0, "vat_rate": 23.0},
	],
	"payments": [{"mode_of_payment": "Przelewy24", "amount": 6699.0}],  # the advances that pay the order
	"total": 6699.0,  # the Sales Order's grand total, the invoice's to be
}
answer = {
	"outcome": "Printed",  # or "Offline", "Refused", "Uncertain"
	"receipt_no": "…", "printed_at": datetime,  # Poland's time, naive; Printed only
	"printer_id": "…",  # the printer's unique number; Printed only
	"category": "invalid_order",  # or "printer_failed"; Refused only
	"code": None, "message": "…",  # the printer's code and message, or the connector's reason
	"log": "…",  # the exchange, kept on the Fiscal Receipt
}
```

- **In:** one Fiscal Receipt at a time, as plain data. An item's line is named by the ERPNext Item's name, the Sales Order line's `item_name`, and nothing else (decided): not the item code that ERPNext's print shows before it, nor the description. Amounts are gross, in the order's currency, rounded to the grosz; `rate` × `qty` − `discount` is `amount`, and the lines' amounts add up to `total`, as do the payments'. The payments are the advances that pay the order, each by its Payment Entry's Mode of Payment, as the shop's invoices have no payments of their own.
- **Shipping and fees become lines in polish_payments**, not in this app. The Sales Order keeps them (and its invoice after it) as Actual charges in its taxes table, their VAT split across the goods' rates by their share, as woocommerce_conduit books them. Before calling the hook, polish_payments turns each such charge into a line per VAT rate of the goods, named as the charge row followed by its VAT rate, always, even when the goods have one rate ("Przesyłka 23%", "Przesyłka 8%"; decided), as the printer refuses a name it sold before at another rate; the last line taking the grosz of rounding, and refuses an order whose charges don't reconcile. So `lines` are the order's items followed by those lines, and this app treats every line alike.
- **Out**, one `outcome`, each with the exchange's `log` (polish_payments keeps it on the Fiscal Receipt):
  - **Printed**, with `receipt_no`, `printed_at` (Poland's time, naive; the invoice made after it takes it) and `printer_id`, the printer's unique number;
  - **Offline**: it couldn't connect, the printer didn't answer before the receipt began, or the printer was busy (its lock held past the wait). Nothing was sent. It is normal, as the printer is off most of the time: answered at once, never retried, never an error;
  - **Refused**: nothing fiscal was printed, with its `category` (below), `code` and `message`: this app's own checks refused the order before sending (no code), or the printer rejected the receipt and it was cancelled (the printer's code and message). The printer's clock disagreeing with the server's is Refused, printer failed;
  - **Uncertain**: the connection was lost after the receipt began, and its outcome couldn't be read back.
- **Every failure has one of three categories** (decided), which polish_payments writes on the Fiscal Receipt and this app's banner shows:
  1. **Invalid order** (`invalid_order`): this app's checks, before anything is sent (a currency other than PLN, the lines or payments not adding up to the total, a VAT rate without a slot, a Mode of Payment without a type). A bulk print carries on with the next Fiscal Receipt.
  2. **Printer failed** (`printer_failed` on a Refused): Offline, Uncertain, a Refused by the printer, or its clock disagreeing with the server's. A bulk print stops: the rest of the run aren't sent.
  3. **Not tried**: an earlier Fiscal Receipt of the run failed at the printer (2), so nothing was sent for this one. polish_payments answers it without calling the hook.
- **This app never writes the Fiscal Receipt or the Sales Invoice.** polish_payments writes the outcome, makes the invoice once printed, and keeps the marker that catches a process killed mid-receipt.
- **A bulk print tries the printer once.** It is polish_payments' list action on the Fiscal Receipts, run in a background job. The first failure at the printer makes the rest of the run fail without connecting again (polish_payments remembers it), so a batch never waits out a timeout per receipt.

## The printer and the protocol, as read so far

From Posnet's "Specyfikacja protokołu POSNET" (DBC-I-DEV-45 v021, 2010, for the Thermal FV EJ printers; a copy is at `https://www.soft-bit.pl/downloads/all/Posnet/pliki/DBC-I-DEV-45-021_specyfikacja_protokolu_Posnet_w_drukarkach.pdf`). The online printers keep this protocol and add commands. Not yet tried against a printer.

- **The connection:** TCP, port 6666 by default; the printer's configuration printout gives its port. The printer must be set to the POSNET protocol (not THERMAL) and the Windows-1250 code page. It serves one client at a time.
- **Frames:**
  - `STX` (02h), the command, `TAB`; then each parameter as a two-letter name and its value, followed by `TAB`; an optional token `@NNNN` (four digits) and `TAB`; then `#`, the CRC16 in hex, and `ETX` (03h).
  - **The CRC** is CRC-16/XMODEM (CCITT polynomial, initial 0) over everything between `STX` and `#`. Checked against the spec's tables: `Ala ma kota.` gives `2432`.
  - **Answers:** the command echoed back means done. `?nnnn` is an error number (listed at the end of the spec). A frame of `ERR` answers a malformed frame.
- **Data types:**
  - Amounts are in grosze, with no separator.
  - Quantities are decimal, with `.` or `,`.
  - Text is Windows-1250; characters above 127 print only if Polish.
  - Dates are `yyyy-mm-dd`.
- **Modes:** commands run in order, each answered once done. Only `sprn` and `sdev` can be sent asynchronously, prefixed with `!`, and are answered at once.
- **A receipt:**
  - `trinit` starts it: `bm0` online mode, up to 500 lines; `bm1` block mode, up to 157 lines.
  - `trline` adds a line: `na` name (up to 40 characters), `vt` VAT slot 0–6, `pr` price, `il` quantity (default 1), `wa` the line's total, `rw`/`rp` a discount by amount or percent, `rn` the discount's name, `op` a description (up to 35), `jm` the unit (up to 4).
  - `trpayment` adds a payment: `ty` 0 cash, 2 card, 3 cheque, 4 voucher, 5 credit, 6 other, 7 voucher, 8 the customer's account; `wa` the amount; `na` its name; `re` change.
  - `trend` ends it: `to` the fiscal total, which must match; `fp` the payments. **From here the receipt is fiscal.**
  - `prncancel` (also `trcancel`) voids an open receipt. It prints "ANULOWANY", and is no sale.
  - Example: `trinit bm0`, `trline naJabłka vt1 pr200 wa200`, `trpayment ty2 wa200`, `trend to200 fp200`.
- **VAT rates are slots (A–G), not percentages:** `vatget` reads which slot holds which rate, so the map is read from the printer, never put in code. `vatset` is a service matter, not this app's.
- **Status and recovery:**
  - `scnt`: the counters. `bn` is the last receipt's number, `nu` the printer's unique number, `rd` the count of daily reports.
  - `strns`: the transaction. `to` 1 means a receipt is open; `ts` is the kind of document being printed or printed last (16 a receipt, 17 one in block mode); then the rates' totals and the payments.
  - `rpt @token`: repeats the answer to the command sent with that token. The printer keeps about 32 answers, within 1 KiB.
  - `sdev`: the device. `sprn`: the mechanism (0 no error, 1 lever up, 2 no access, 3 cover open).
  - `sid`: the firmware's type and version.
  - `rtcget`: the printer's clock.
- **Reports:** `dailyrep`, the daily report, is due after each day with sales. Staff print it on the printer (Not planned).
- **Lines after the receipt:** `trftrln` prints numbered extra lines in the footer. The receipt shows the shop's order number there, and nothing else (decided).
- **Online printers' additions** (not in the 2010 spec): `trnipset` puts the buyer's NIP on a receipt, which this app never needs, as only sales without a NIP are printed. There are also e-receipts.

## Phase 0: foundations

- **The current specification.** Get the programmer's instructions for the Temo Online's firmware (`sid` gives its version) from Posnet: `https://www.posnet.com/dla-programisty`, or wsparcie@posnet.com. Build against that, and note here what differs from the 2010 spec. The documentation is on its way; until it comes, the client follows the 2010 spec.
- **No printer to try code on** (decided): the shop gets no non-fiscalised unit or emulator, so the app is built against the documentation and the fake printer alone. The first contact with the shop's printer is the Test Connection button, which prints nothing; the first receipt it prints is a real sale, printed with a person watching it.
- **A Posnet Printer** per Company (named after it), holding:
  - `enabled`, the host and the port, both entered on the form (the port defaults to the printer's 6666): the shop's printer's address is never in code;
  - the connect timeout, a few seconds: a printer that is off must be found Offline fast;
  - the VAT slots, read from the printer with `vatget` (a Read VAT Rates button), never typed;
  - the payment types: a table of Mode of Payment → POSNET payment type and name, which staff can change (decided). A new Posnet Printer comes with it filled in, for the Modes of Payment that exist: Przelewy24 → 2, card (decided); Credit Agricole Raty → 5, credit; Przelew bankowy (polish_payments' bank transfer) → 8, the transfer type (its number checked against the Temo Online's documentation); ERPNext's Cash → 0. A Mode of Payment without a row is Refused, invalid order.

  Printer configuration lives here, never in code or site config.
- **The client** (`posnet.py`), plain Python with no Frappe inside, so it can be tested and run alone:
  - frames, CRC, Windows-1250 (a character it lacks is replaced before sending);
  - a token on every command, and `rpt` after a reconnect;
  - timeouts, and one connection at a time, under a lock per printer (Redis) shared by every print.
  - It refuses a real connection under `frappe.in_test`.
- **A fake printer for tests:** a local TCP server that speaks the frames. It keeps an open receipt and the counters, and can drop the connection at any step, refuse with an error, or not answer.
- **A Test Connection button** on the Posnet Printer, to the host and port on the form. It reads `sid`, `sdev`, `sprn`, `rtcget` and `scnt`, and prints nothing. It says whether the printer is on, its firmware, paper and cover, and how far its clock is from the server's.
- **CI:** `.github/workflows/ci.yml` installs ERPNext, woocommerce_conduit and polish_payments from GitHub. Its "Find tests" step fails until the first test exists.

## Phase 1: receipts (the hook)

Built against the contract above, with a fake polish_payments call in the tests; tried together with polish_payments once it calls the hook.

- **Before a receipt:**
  - The printer's lock (one per printer) is waited for a few seconds; still held, it is **Offline**.
  - Connect and read `sdev`, `sprn` and `strns`. No connection or no answer means **Offline**.
  - A receipt left open (`strns` `to` 1, from a crash) is cancelled with `prncancel`: it never ended, so it is no sale. The log says so.
  - Check that the printer's clock agrees with the server's, as the invoice takes the receipt's date. Otherwise **Refused**, printer failed.
- **The receipt:**
  - `trinit bm0`.
  - A `trline` per line: its `name` cut to 40 characters (stable, as the printer refuses a name it sold before at another VAT rate), the VAT slot from the rate, the gross price and quantity, and the line's gross total. A discount goes in `rw`.
  - A `trpayment` per payment, by its Mode of Payment's type.
  - `trftrln` with the shop's order number (`order`), where the Temo Online's specification puts footer lines.
  - `trend`, with the total and the payments.
  - Then `scnt` for the receipt's number and the printer's unique number: **Printed**.
- **Checked before sending anything:**
  - The currency must be PLN.
  - The lines must add up to the total, to the grosz, each line's `rate` × `qty` − `discount` to its `amount`, and the payments to the total.
  - Every rate must have a slot, and every Mode of Payment a type.
  - Otherwise it is Refused, invalid order, with nothing sent.
- **A dropped connection, once the receipt began:**
  - Reconnect a few times within a minute.
  - Repeat the last answer with `rpt`, and read `strns` and `scnt`.
    - A receipt counter one higher, with the last document a receipt: **Printed**.
    - A receipt still open, before `trend`: cancel it with `prncancel` and answer **Refused** ("connection lost; the receipt was cancelled"), so the Fiscal Receipt can be printed again.
  - Anything else, or no connection again: **Uncertain**.
- **The printer's errors** (`?nnnn`, `ERR`) are given back with their descriptions from the spec, in Polish as the printer's documentation has them, for the person who reads them on the Fiscal Receipt.
- **Logging:** every exchange of a receipt (the frames, without anything secret) is kept for the Fiscal Receipt. polish_payments keeps it in its log field, from the hook's answer. Failed exchanges (Refused, Uncertain) are kept in full.
- **The error banner on the Fiscal Receipt** (decided): this app's form script for polish_payments' Fiscal Receipt (`doctype_js` in `hooks.py`) shows the last failure as a red banner at the top of the form (`frm.dashboard.set_headline_alert`), from the fields polish_payments writes: the category, in words staff understand (the order is invalid, the printer failed, not tried as an earlier receipt failed), and the message, with the printer's error described. It only reads the Fiscal Receipt, and shows nothing once it is Printed.

## Later

- **E-receipts** (e-paragony), if the shop wants them for its online buyers.
- **Another make of printer** (Novitus, Elzab) would be an app of its own implementing the same hook, not a branch of this one.

## Open questions

- **The firmware and its specification:** which version the Temo Online runs, and the matching programmer's instructions from Posnet (on their way).

## Not planned

- **The daily report** (`dailyrep`): staff print it on the printer themselves (decided), so this app has no button or schedule for it.

### Posnet Connector

Prints the fiscal receipts of ERPNext Sales Invoices on a [Posnet](https://www.posnet.com.pl/) fiscal printer, over the network: the printer's own POSNET protocol on its TCP port, with no device manager in between.

It is the printer half of [polish_payments](https://github.com/MrPondi/polish_payments)' fiscal receipts. polish_payments makes the shop's Sales Invoices once an order is paid, and decides which sales need a receipt first (those without the buyer's NIP). Such an order waits as a Fiscal Receipt; printing one calls polish_payments' hook `fiscal_printer`, which this app implements, and its Sales Invoice is made after it.

> **Status:** nothing is built yet. [ROADMAP.md](ROADMAP.md) is the plan, with what was read of the POSNET protocol so far.

It needs ERPNext and polish_payments (which needs woocommerce_conduit).

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app erpnext --branch version-16
bench get-app https://github.com/MrPondi/woocommerce_conduit --branch version-16
bench get-app https://github.com/MrPondi/polish_payments --branch version-16
bench get-app $URL_OF_THIS_REPO --branch version-16
bench install-app posnet_connector
```

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/posnet_connector
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### CI

This app can use GitHub Actions for CI. The following workflows are configured:

- CI: Installs this app and runs unit tests on every push to `version-16` branch.
- Linters: Runs [Frappe Semgrep Rules](https://github.com/frappe/semgrep-rules) and [pip-audit](https://pypi.org/project/pip-audit/) on every pull request.

### License

gpl-3.0

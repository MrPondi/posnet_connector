app_name = "posnet_connector"
app_title = "Posnet Connector"
app_publisher = "Karol Parzonka"
app_description = (
	"Prints the fiscal receipts of ERPNext Sales Invoices on a Posnet fiscal printer, over the network"
)
app_email = "me@pondi.dev"
app_license = "gpl-3.0"

# Sales Invoices and Companies are ERPNext's; the receipts this app prints are asked for by
# polish_payments, through its hook `fiscal_printer`
required_apps = ["erpnext", "MrPondi/polish_payments"]

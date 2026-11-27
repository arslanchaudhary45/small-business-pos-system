# Small Business POS System

Manage sales, invoices, receipts, and daily revenue. Data is stored in `pos.json` next to the code. Use it from the command line or from the web app below.

## Web app

```bash
cd small-business-pos-system
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web app covers products and sales, builds invoices with receipts, and shows daily revenue on the dashboard.
 Set the `PORT` environment variable to run on a different port.

## Requirements

- Python 3.12+
- Flask (for the web app only; see `requirements.txt`)

## Command line

```bash
cd small-business-pos-system
python3 pos.py --help
```

### Products

```bash
python3 pos.py add-product --name <name> --price <price> --stock <stock>
python3 pos.py list-products
python3 pos.py edit-product 1 --name <new-value>
python3 pos.py delete-product 1
```

### Sales

```bash
python3 pos.py add-sale --product-id <product_id> --quantity <quantity> --date <date>
python3 pos.py list-sales
python3 pos.py edit-sale 1 --invoice-no <new-value>
python3 pos.py delete-sale 1
```

## Tests

```bash
python -m pytest tests/ -q
```

## Data

Records are saved in `pos.json` in this folder.

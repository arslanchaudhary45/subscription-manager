# Subscription Manager

Track recurring subscriptions, renewal dates, and monthly costs. Data is stored in `subscriptions.json` next to the code. Use it from the command line or from the web app below.

## Web app

```bash
cd subscription-manager
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web app covers all subscriptions with monthly and yearly cost totals, upcoming renewals, and one-click renewal.
 Set the `PORT` environment variable to run on a different port.

## Requirements

- Python 3.12+
- Flask (for the web app only; see `requirements.txt`)

## Command line

```bash
cd subscription-manager
python3 subscriptions.py --help
```

### Subscriptions

```bash
python3 subscriptions.py add-subscription --name <name> --cost <cost> --cycle <cycle> --renewal-date <renewal_date>
python3 subscriptions.py list-subscriptions
python3 subscriptions.py edit-subscription 1 --name <new-value>
python3 subscriptions.py delete-subscription 1
```

## Tests

```bash
python -m pytest tests/ -q
```

## Data

Records are saved in `subscriptions.json` in this folder.

import csv
import json

import requests

API = "https://api.supplier-example.com/v2"
API_KEY = "put-your-key-here"


def main():
    with open("items.csv") as f:
        items = list(csv.DictReader(f))

    results = []
    for item in items:
        r = requests.get(f"{API}/lookup/{item['sku']}", headers={"X-Api-Key": API_KEY})
        if r.status_code == 200:
            data = r.json()
            results.append({"sku": item["sku"], "price": data["price"], "stock": data["stock"], "supplier": data["supplier"]})
        print(len(results))

    with open("results.json", "w") as f:
        json.dump(results, f)


main()

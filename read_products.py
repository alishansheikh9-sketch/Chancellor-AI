import csv

with open("dataset/products.csv", "r", encoding="utf-8-sig") as file:
    products = list(csv.DictReader(file))

print(f"Total Products Loaded: {len(products)}\n")

for p in products:
    print(f"ID #{p['product_id']} | {p['brand']} {p['model']} ({p['variant']}) - {p['color']}")
    print(f"  Category: {p['category']} | Condition: {p['condition']} | PTA: {p['pta_status']}")
    if p['battery_health'] != "N/A":
        print(f"  Battery Health: {p['battery_health']}")
    print(f"  Warranty: {p['warranty']} | Box/Accessories: {p['box_accessories']}")
    print(f"  Price: Rs. {int(p['price']):,} PKR | Stock: {p['stock']} units")
    print(f"  Notes: {p['notes']}")
    print("-" * 65)

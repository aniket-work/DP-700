# Generates the synthetic Northwind Trail Outfitters sample data for DP-700 Episode 01.
# All names, stores, products and orders are fictional. Deterministic (fixed seed), so re-running gives identical files.
import csv, os, random
from datetime import date, timedelta

random.seed(700)
HERE = os.path.dirname(os.path.abspath(__file__))

CATEGORIES = {
    "Backpacks": (["Summit 28L Daypack", "Ridge 45L Backpack", "Expedition 65L Pack", "Alpine 75L Pack", "Trailblazer 32L Pack", "Canyoneer 50L Pack", "Ultralight 38L Pack"], (59, 289)),
    "Tents and Shelters": (["Basecamp 2P Tent", "Basecamp 4P Tent", "Stormguard 3P Tent", "Bivy Shelter Solo", "Tarp Shelter Ultralight", "Family Dome 6P Tent"], (89, 549)),
    "Footwear": (["Granite Hiking Boots", "Riverstone Trail Runners", "Snowline Winter Boots", "Creek Waterproof Sandals", "Approach Shoes Pro", "Summit Leather Boots"], (49, 239)),
    "Apparel": (["Down Jacket Expedition", "Rain Shell Stormproof", "Merino Base Layer Top", "Fleece Midlayer", "Hiking Pants Convertible", "Insulated Vest"], (29, 329)),
    "Camping Gear": (["Titanium Cook Set", "Canister Stove Compact", "Sleeping Bag 20F", "Sleeping Pad Insulated", "Headlamp 400 Lumens", "Water Filter Pump", "Camp Chair Folding"], (19, 279)),
    "Climbing": (["Climbing Harness Sport", "Climbing Rope 60m", "Chalk Bag Classic", "Belay Device Assisted"], (24, 219)),
    "Navigation and Safety": (["Trail Map Compass", "GPS Handheld Navigator", "First Aid Kit Backcountry", "Emergency Bivy Sack"], (14, 399)),
}
products = []
pid = 1
for cat, (names, (lo, hi)) in CATEGORIES.items():
    for n in names:
        price = round(random.uniform(lo, hi) - 0.01, 0) + 0.99
        cost = round(price * random.uniform(0.45, 0.62), 2)
        products.append(dict(product_id=f"P{pid:03d}", product_name=n, category=cat,
                             unit_price=f"{price:.2f}", unit_cost=f"{cost:.2f}",
                             supplier=f"Supplier {chr(65 + (pid * 7) % 6)}"))
        pid += 1
assert len(products) == 40, len(products)

stores = [
    ("S01", "Northwind Downtown Seattle", "Retail Store", "West", "Seattle", "WA"),
    ("S02", "Northwind Boulder", "Retail Store", "West", "Boulder", "CO"),
    ("S03", "Northwind Portland", "Retail Store", "West", "Portland", "OR"),
    ("S04", "Northwind Denver Outlet", "Outlet Store", "West", "Denver", "CO"),
    ("S05", "Northwind Chicago", "Retail Store", "Midwest", "Chicago", "IL"),
    ("S06", "Northwind Minneapolis", "Retail Store", "Midwest", "Minneapolis", "MN"),
    ("S07", "Northwind Burlington", "Retail Store", "Northeast", "Burlington", "VT"),
    ("S08", "Northwind Boston", "Retail Store", "Northeast", "Boston", "MA"),
    ("S09", "Northwind Asheville", "Retail Store", "South", "Asheville", "NC"),
    ("S10", "Northwind Online Store", "E-commerce", "Online", "Online", "NA"),
    ("S11", "Northwind Marketplace Channel", "E-commerce", "Online", "Online", "NA"),
    ("S12", "Northwind Mobile App", "E-commerce", "Online", "Online", "NA"),
]

# Holiday peak: more orders in Nov and Dec 2025
months = [(2025, 1), (2025, 2), (2025, 3), (2025, 4), (2025, 5), (2025, 6), (2025, 7), (2025, 8), (2025, 9),
          (2025, 10), (2025, 11), (2025, 12), (2026, 1), (2026, 2), (2026, 3)]
weights = [4, 4, 5, 6, 8, 9, 10, 9, 6, 6, 12, 14, 5, 4, 5]
orders = []
for i in range(1, 201):
    y, m = random.choices(months, weights)[0]
    d = date(y, m, random.randint(1, 28))
    st = random.choices(stores, [6, 5, 5, 4, 5, 4, 4, 5, 4, 12, 7, 6])[0]
    p = random.choice(products)
    qty = random.choices([1, 2, 3, 4, 5], [55, 25, 11, 6, 3])[0]
    disc = random.choices([0.0, 0.05, 0.10, 0.15, 0.20, 0.25], [45, 10, 18, 10, 10, 7])[0]
    if m in (11, 12):
        disc = random.choices([0.0, 0.10, 0.20, 0.25, 0.30], [25, 20, 25, 18, 12])[0]
    price = float(p["unit_price"])
    orders.append(dict(order_id=f"ORD{i:05d}", order_date=d.isoformat(), store_id=st[0], product_id=p["product_id"],
                       quantity=qty, unit_price=f"{price:.2f}", discount_pct=f"{disc:.2f}",
                       sales_amount=f"{qty * price * (1 - disc):.2f}",
                       payment_method=random.choices(["Credit Card", "Debit Card", "Gift Card", "Digital Wallet"], [52, 20, 8, 20])[0]))
orders.sort(key=lambda r: (r["order_date"], r["order_id"]))
for i, r in enumerate(orders, 1):
    r["order_id"] = f"ORD{i:05d}"

def write(name, rows, cols):
    with open(os.path.join(HERE, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(name, len(rows))

write("northwind_products.csv", products, ["product_id", "product_name", "category", "unit_price", "unit_cost", "supplier"])
write("northwind_stores.csv", [dict(zip(["store_id", "store_name", "channel", "region", "city", "state"], s)) for s in stores],
      ["store_id", "store_name", "channel", "region", "city", "state"])
write("northwind_orders.csv", orders, ["order_id", "order_date", "store_id", "product_id", "quantity", "unit_price", "discount_pct", "sales_amount", "payment_method"])

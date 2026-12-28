
import sys
import csv

for line in sys.stdin:

    try:
        row = next(csv.reader([line]))

        # Skip CSV header
        if row[0] == "transaction_id":
            continue

        # Read columns
        transaction_id = row[0]
        country = row[1]
        product_id = row[2]
        product_name = row[3]
        quantity = int(row[4])
        unit_price_pence = int(row[5])
        timestamp = row[6]

        # Calculate revenue
        revenue = quantity * unit_price_pence

        # Extract hour and date
        hour = timestamp[11:13]
        day = timestamp[:10]

        # Emit key-value pairs
        print(f"COUNTRY|{country}\t{revenue}")

        print(f"PRODUCT|{product_id}\t{quantity}")

        print(f"PRODUCT_REVENUE|{product_id}\t{revenue}")

        print(f"HOUR|{hour}\t{revenue}")

        print(f"DAY|{day}\t{revenue}")

        print(f"TOTAL|Revenue\t{revenue}")

        print("TOTAL|Transactions\t1")

    except (ValueError, IndexError, StopIteration):
        continue


import sys

current_key = None
total = 0

for line in sys.stdin:

    try:
        key, value = line.strip().split("\t")

        value = int(value)

        if current_key == key:

            total += value

        else:

            if current_key is not None:
                print(f"{current_key}\t{total}")

            current_key = key
            total = value

    except ValueError:
        continue

# Print the final key
if current_key is not None:
    print(f"{current_key}\t{total}")

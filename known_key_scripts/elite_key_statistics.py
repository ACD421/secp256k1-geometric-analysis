import numpy as np
from itertools import combinations
import matplotlib.pyplot as plt

# Your elite keys, as hex strings (from your output)
elite_hex = [
    "ff000000000000000000000000ae04b776009c00000000000000000000000000",
    "13de903f00851f06ccc8cf9660b1669534fb17c6b914",
    "37a80000b0b1567f887f050f8208fe07fff5d7c90bccfaa664df",
    "47f584e297261e6193b17f451e99eb3000127",
    "26b68bcef3b30fb7b22a88f3a4ccf3426976a0e2db6a3c9273c56e35d5a",
    "249cd56ecd954100000000000000000000000000",
    "217a1d4e3d87dbc0bfda76de5beb3a71124b7",
    "7bebc5668b3d634c87b583d1eca1dd0791c",
    "31167bd91ba4cec5e49f455ed2196a87bdc77f7",
    "16fb8029046f633858755f8e1a5242ca8e30"
]

def pad_hex_to_32_bytes(h):
    h = h.lower().lstrip("0x")
    return h.rjust(64, "0")  # left pad to 64 hex chars (32 bytes)

# Pad all keys, convert to int
elite_ints = [int(pad_hex_to_32_bytes(h), 16) for h in elite_hex]

mean_val = int(np.mean(elite_ints))
median_val = int(np.median(elite_ints))
std_dev = np.std(elite_ints)
magic_42 = (1 << 42) - 1  # 42-bit constant (all ones)

print("\nElite Keys (padded, as integers):")
for i, (h, n) in enumerate(zip(elite_hex, elite_ints), 1):
    print(f"#{i:2d}: 0x{pad_hex_to_32_bytes(h)}\n    = {n}")

print(f"\nMean:   {mean_val}")
print(f"Median: {median_val}")
print(f"StdDev: {std_dev:.2e}")
print(f"Magic 42-bit const: {magic_42} (0x{magic_42:X})")

print("\nDistances from mean:")
for i, n in enumerate(elite_ints, 1):
    print(f"#{i:2d}: {abs(n - mean_val)}")

print("\nDistances from median:")
for i, n in enumerate(elite_ints, 1):
    print(f"#{i:2d}: {abs(n - median_val)}")

print("\nDistances from 42-bit magic constant:")
for i, n in enumerate(elite_ints, 1):
    print(f"#{i:2d}: {abs(n - magic_42)}")

# Pairwise absolute differences
pairwise = [abs(a - b) for a, b in combinations(elite_ints, 2)]
print(f"\nPairwise distances: min={min(pairwise)} max={max(pairwise)} mean={int(np.mean(pairwise))}")

print("\nSorted elite values (int):")
for n in sorted(elite_ints):
    print(n)

# Histogram (log10 scale, to avoid matplotlib crash)
elite_logs = [np.log10(n) if n > 0 else 0 for n in elite_ints]

plt.figure(figsize=(10,4))
plt.hist(elite_logs, bins=10, color='grey', edgecolor='black')
plt.title("Elite Key Value Distribution (log10 scale)")
plt.xlabel("log10(Key Value)")
plt.ylabel("Count")
plt.show()

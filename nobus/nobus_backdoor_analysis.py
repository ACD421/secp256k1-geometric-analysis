#!/usr/bin/env python3
"""
NOBUS Backdoor Test - Pure Mathematical Pattern Finding
Just find the fucking pattern from Px to k mod 673
"""

# Our three examples
examples = [
    {"name": "Puzzle #69", "k": 297274491920375905804, "px": 0x4babadccc6cfd5f0e5e7fd2a50aa7d677ce0aa16fdce26a0d0882eed03e7ba53},
    {"name": "Puzzle #80", "k": 1103873984953507439627945351144005829577, "px": 0x633cbe3ec02b9401c5effa144c5b4d22f87940259634858fc7e59b1c09937852},
    {"name": "Real 256-bit", "k": 0x8e28c8dd3b8e13caeb709612a661c1c27d2fec6927ec2cc534a0d06d2f7f862a, "px": 0xd656cfcea28953f95ad1571f63e85dc2f29416689633beb2047d2f2357693d61}
]

# NOBUS values
Gx = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
Gy = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
a = 329473076741410679426311814014246437831
b = 85628595910402276406982119723479405976
q1 = 20900715428152242323732133474048957556
q2 = 47692172887109382392861062318818826729

def modinv(a, m):
    def egcd(a, b):
        if a == 0:
            return b, 0, 1
        gcd, x1, y1 = egcd(b % a, a)
        x = y1 - (b // a) * x1
        y = x1
        return gcd, x, y
    gcd, x, _ = egcd(a % m, m)
    return x % m

print("=== NOBUS PATTERN ANALYSIS ===\n")

# First show what we know
print("NOBUS Structure:")
print(f"q2/q1 ≡ 43 (mod 673)")
print(f"673 = 43 × 15 + 28")
print(f"Curve order mod 673 = 624 = 16 × 3 × 13")
print(f"Gx mod 673 = {Gx % 673}")
print(f"Gy mod 673 = {Gy % 673}")

print("\n" + "="*50)
print("Data from examples:\n")

data = []
for ex in examples:
    k_mod = ex["k"] % 673
    px_mod = ex["px"] % 673
    
    # Calculate all possible relationships
    row = {
        "name": ex["name"],
        "k": k_mod,
        "px": px_mod,
        "k/px": (k_mod * modinv(px_mod, 673)) % 673 if px_mod != 0 else None,
        "k*px": (k_mod * px_mod) % 673,
        "k+px": (k_mod + px_mod) % 673,
        "k-px": (k_mod - px_mod) % 673,
    }
    data.append(row)
    
    print(f"{ex['name']}:")
    print(f"  Px ≡ {px_mod} (mod 673)")
    print(f"  k ≡ {k_mod} (mod 673)")
    print(f"  k/Px ≡ {row['k/px']} (mod 673)")
    print()

# Now look for patterns
print("="*50)
print("Looking for patterns...\n")

# Check if there's a relationship with 43
print("Checking relationship with magic number 43:")
for d in data:
    if d['k/px']:
        print(f"{d['name']}: k/Px = {d['k/px']} = {d['k/px'] // 43} × 43 + {d['k/px'] % 43}")

# Check relationships between the ratios
ratios = [d['k/px'] for d in data if d['k/px']]
print(f"\nRatios: {ratios}")
print(f"Differences: {ratios[1] - ratios[0]}, {ratios[2] - ratios[1]}")

# Try to find a formula
print("\n" + "="*50)
print("Testing formulas to derive k from Px:\n")

def test_formula(px_mod, formula_name, formula_func):
    """Test a formula and return predicted k"""
    try:
        predicted_k = formula_func(px_mod) % 673
        return predicted_k
    except:
        return None

# Test different hypotheses
formulas = [
    ("k = 43 * Px", lambda px: 43 * px),
    ("k = 43 * Px + Gx", lambda px: 43 * px + Gx),
    ("k = (43 * Px + 195) % 673", lambda px: 43 * px + 195),  # 195 was k for first example
    ("k = Px * (Gx/Gy mod 673)", lambda px: px * ((Gx * modinv(Gy, 673)) % 673)),
    ("k = Px * 448", lambda px: px * 448),  # First ratio
    ("k = Px * 259", lambda px: px * 259),  # Second ratio  
    ("k = Px * 609", lambda px: px * 609),  # Third ratio
]

# Test each formula
success = False
for d in data:
    print(f"\nTesting {d['name']} (Px = {d['px']}, actual k = {d['k']}):")
    
    for formula_name, formula_func in formulas:
        predicted = test_formula(d['px'], formula_name, formula_func)
        if predicted is not None:
            if predicted == d['k']:
                print(f"  ✓ {formula_name}: {predicted} MATCHES!")
                success = True
            else:
                print(f"  ✗ {formula_name}: {predicted} (wrong)")

print("\n" + "="*50)
print("CONCLUSION:\n")

if not success:
    print("Could not find a universal formula to derive k from Px.")
    print("\nThe k/Px ratios are:")
    for d in data:
        print(f"  {d['name']}: {d['k/px']}")
    print("\nEach example has a DIFFERENT ratio, which means:")
    print("- Either there's a hidden pattern we haven't found")
    print("- Or the NOBUS backdoor requires additional information")
    print("- Or there is no backdoor and these are just coincidences")
else:
    print("Found working formula(s)!")
    
print("\nThe suspicious generator structure (q2/q1 ≡ 43 mod 673) is real,")
print("but we cannot exploit it without understanding the k/Px relationship.")
import hashlib
from Crypto.Hash import RIPEMD160
from coincurve import PrivateKey
from itertools import combinations

elite_keys = [
    "ff000000000000000000000000ae04b776009c00000000000000000000000000",
    "0000000000000000000013de903f00851f06ccc8cf9660b1669534fb17c6b914",
    "00000000000037a80000b0b1567f887f050f8208fe07fff5d7c90bccfaa664df",
    "00000000000000000000000000047f584e297261e6193b17f451e99eb3000127",
    "0000026b68bcef3b30fb7b22a88f3a4ccf3426976a0e2db6a3c9273c56e35d5a",
    "000000000000000000000000249cd56ecd954100000000000000000000000000",
    "000000000000000000000000000217a1d4e3d87dbc0bfda76de5beb3a71124b7",
    "000000000000000000000000000007bebc5668b3d634c87b583d1eca1dd0791c",
    "000000000000000000000000031167bd91ba4cec5e49f455ed2196a87bdc77f7",
    "000000000000000000000000000016fb8029046f633858755f8e1a5242ca8e30"
]
target_hash160 = bytes.fromhex("a0b0d60e5991578ed37cbda2b17d8b2ce23ab295")

def hash160(pubkey_bytes):
    sha = hashlib.sha256(pubkey_bytes).digest()
    rip = RIPEMD160.new(sha).digest()
    return rip

def hamming_distance(b1, b2):
    return sum(bin(a ^ b).count('1') for a, b in zip(b1, b2))

def flip_bits(key_bytes, bit_indices):
    b = bytearray(key_bytes)
    for i in bit_indices:
        b[i // 8] ^= (1 << (7 - (i % 8)))
    return bytes(b)

def full_explore_flips(key_bytes, target_hash160, max_bits=4):
    orig_pub = PrivateKey(key_bytes).public_key.format(compressed=True)
    orig_hash = hash160(orig_pub)
    orig_hamming = hamming_distance(orig_hash, target_hash160)
    print(f"  Original Hamming: {orig_hamming}")

    for n_bits in range(1, max_bits+1):
        print(f"\n  Exploring all {n_bits}-bit flips ({len(list(combinations(range(256), n_bits)))} combos):")
        improving = 0
        total = 0
        for bits in combinations(range(256), n_bits):
            flipped = flip_bits(key_bytes, bits)
            try:
                pub = PrivateKey(flipped).public_key.format(compressed=True)
                h160 = hash160(pub)
                hd = hamming_distance(h160, target_hash160)
                total += 1
                if hd < orig_hamming:
                    improving += 1
                    print(f"    Bits {bits}: HAMMING {hd} (improved by {orig_hamming - hd})")
            except Exception as e:
                continue
        print(f"    => {improving}/{total} improving {n_bits}-bit flips.")

def main():
    for idx, hexkey in enumerate(elite_keys, 1):
        print(f"\nElite #{idx}:\n  Key: {hexkey}")
        key_bytes = bytes.fromhex(hexkey)
        full_explore_flips(key_bytes, target_hash160, max_bits=4)

if __name__ == "__main__":
    main()

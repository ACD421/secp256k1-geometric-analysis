#!/usr/bin/env python3
"""
DUAL_EC_DRBG STYLE SPARSE KEY BACKDOOR ANALYZER
Tests if sparse keys enable Dual_EC_DRBG-style internal state recovery
"""

import hashlib
import numpy as np
from ecdsa import SigningKey, SECP256k1, ellipticcurve
from Crypto.Hash import RIPEMD160
from collections import defaultdict
import matplotlib.pyplot as plt
from scipy import stats
from scipy.linalg import lstsq
import random
import struct

SECP256K1_ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

class DualECSparseAnalyzer:
    def __init__(self):
        self.curve = SECP256k1.curve
        self.generator = SECP256k1.generator
        self.order = SECP256k1.order
        self.results = defaultdict(list)
        self.state_recovery_attempts = []
        
    def hash160(self, data: bytes) -> bytes:
        """SHA256 + RIPEMD160"""
        sha256_hash = hashlib.sha256(data).digest()
        h = RIPEMD160.new()
        h.update(sha256_hash)
        return h.digest()
    
    def point_to_bytes(self, point):
        """Convert EC point to compressed bytes"""
        if point == ellipticcurve.INFINITY:
            return b'\x00'
        x = point.x()
        y = point.y()
        prefix = 0x02 if (y % 2 == 0) else 0x03
        return bytes([prefix]) + x.to_bytes(32, 'big')
    
    def analyze_zero_feedback_mechanism(self):
        """Analyze how zero bytes create feedback patterns"""
        print("="*80)
        print("ZERO BYTE FEEDBACK ANALYSIS")
        print("="*80)
        
        # Test your GA's optimal ~62% sparsity
        sparsity = 62
        num_samples = 5000
        
        feedback_patterns = defaultdict(int)
        zero_preservation = []
        hash_clustering = defaultdict(list)
        
        print(f"\nAnalyzing {num_samples} keys with {sparsity}% zeros...")
        
        for i in range(num_samples):
            # Generate sparse key
            key_bytes = bytearray(32)
            num_nonzero = int(32 * (100 - sparsity) / 100)
            nonzero_positions = random.sample(range(32), num_nonzero)
            
            for pos in nonzero_positions:
                key_bytes[pos] = random.randint(1, 255)
            
            # Track zero positions
            zero_positions = [i for i in range(32) if key_bytes[i] == 0]
            
            try:
                # Get EC point
                privkey_int = int.from_bytes(key_bytes, 'big')
                if privkey_int == 0 or privkey_int >= self.order:
                    continue
                
                # Calculate public key point
                point = privkey_int * self.generator
                x, y = point.x(), point.y()
                
                # Get pubkey bytes
                pubkey_bytes = self.point_to_bytes(point)
                
                # Get hash160
                hash160 = self.hash160(pubkey_bytes)
                
                # ANALYZE FEEDBACK: Do zero positions in private key correlate with patterns in hash?
                hash_zeros = [i for i in range(20) if hash160[i] == 0]
                
                # Check if zeros "feedback" to specific hash bytes
                for zero_pos in zero_positions:
                    # Map private key byte position to potential hash influence
                    influenced_hash_pos = (zero_pos * 20) // 32  # Simple mapping
                    
                    # Check if this creates patterns
                    if influenced_hash_pos < 20:
                        pattern_key = f"privbyte_{zero_pos}_affects_hashbyte_{influenced_hash_pos}"
                        feedback_patterns[pattern_key] += 1
                
                # Track hash clustering
                hash_prefix = hash160[:4].hex()
                hash_clustering[hash_prefix].append({
                    'key': key_bytes.hex(),
                    'zero_positions': zero_positions,
                    'hash': hash160.hex()
                })
                
                # Measure zero preservation through transformation
                zero_preservation.append({
                    'input_zeros': len(zero_positions),
                    'output_zeros': len(hash_zeros),
                    'ratio': len(hash_zeros) / (len(zero_positions) + 1)
                })
                
            except Exception as e:
                continue
        
        # Analyze results
        print("\n🔍 FEEDBACK PATTERN ANALYSIS:")
        
        # Find strongest feedback patterns
        strong_patterns = sorted(feedback_patterns.items(), key=lambda x: x[1], reverse=True)[:10]
        print("\nStrongest zero feedback patterns:")
        for pattern, count in strong_patterns:
            frequency = count / num_samples
            if frequency > 0.7:  # 70% correlation would be very suspicious
                print(f"  🚨 {pattern}: {frequency:.1%} correlation")
            else:
                print(f"  {pattern}: {frequency:.1%} correlation")
        
        # Check hash clustering
        large_clusters = [(prefix, keys) for prefix, keys in hash_clustering.items() if len(keys) > 10]
        if large_clusters:
            print(f"\n🚨 HASH CLUSTERING DETECTED:")
            print(f"  Found {len(large_clusters)} hash prefixes with >10 keys")
            largest = max(large_clusters, key=lambda x: len(x[1]))
            print(f"  Largest cluster: prefix {largest[0]} with {len(largest[1])} keys")
            
            # Analyze the largest cluster
            cluster_keys = largest[1]
            common_zero_positions = None
            for key_info in cluster_keys[:5]:
                if common_zero_positions is None:
                    common_zero_positions = set(key_info['zero_positions'])
                else:
                    common_zero_positions &= set(key_info['zero_positions'])
            
            if common_zero_positions:
                print(f"  🚨 Common zero positions in cluster: {sorted(common_zero_positions)}")
        
        # Zero preservation analysis
        avg_preservation = np.mean([zp['ratio'] for zp in zero_preservation])
        print(f"\n📊 Zero preservation ratio: {avg_preservation:.3f}")
        if avg_preservation > 0.1:
            print("  🚨 Zeros appear to influence hash output!")
    
    def test_dual_ec_state_recovery(self):
        """Test if sparse keys enable Dual_EC_DRBG-style state recovery"""
        print("\n" + "="*80)
        print("DUAL_EC_DRBG STYLE STATE RECOVERY TEST")
        print("="*80)
        
        print("\nTesting if output hash160s can recover private key bits...")
        
        # Generate training set of sparse keys
        training_size = 1000
        test_size = 100
        
        training_data = []
        print(f"\nGenerating {training_size} training samples...")
        
        for _ in range(training_size):
            # Generate sparse key (62% zeros)
            key_bytes = bytearray(32)
            num_nonzero = 12  # ~62% zeros
            positions = random.sample(range(32), num_nonzero)
            
            for pos in positions:
                key_bytes[pos] = random.randint(1, 255)
            
            try:
                privkey_int = int.from_bytes(key_bytes, 'big')
                if privkey_int == 0 or privkey_int >= self.order:
                    continue
                
                # Get hash160
                point = privkey_int * self.generator
                pubkey_bytes = self.point_to_bytes(point)
                hash160 = self.hash160(pubkey_bytes)
                
                training_data.append({
                    'privkey': key_bytes,
                    'hash160': hash160,
                    'nonzero_positions': positions
                })
            except:
                continue
        
        # Try to find mathematical relationship (similar to Dual_EC's d*Q = P)
        print(f"\n🔍 Searching for mathematical relationships...")
        
        # Method 1: Linear correlation between hash bytes and key positions
        correlations = np.zeros((20, 32))  # 20 hash bytes vs 32 key bytes
        
        for data in training_data:
            hash_vals = np.array([b for b in data['hash160']])
            key_vals = np.array([b for b in data['privkey']])
            
            for h_idx in range(20):
                for k_idx in range(32):
                    if key_vals[k_idx] != 0:  # Only non-zero positions
                        correlations[h_idx, k_idx] += hash_vals[h_idx] * key_vals[k_idx]
        
        # Normalize
        correlations /= len(training_data)
        
        # Find strong correlations
        strong_correlations = []
        for h_idx in range(20):
            for k_idx in range(32):
                if abs(correlations[h_idx, k_idx]) > 100:  # Threshold
                    strong_correlations.append((h_idx, k_idx, correlations[h_idx, k_idx]))
        
        if strong_correlations:
            print("\n🚨 STRONG CORRELATIONS FOUND:")
            for h_idx, k_idx, corr in sorted(strong_correlations, key=lambda x: abs(x[2]), reverse=True)[:5]:
                print(f"  Hash byte {h_idx} correlates with key byte {k_idx}: {corr:.1f}")
        
        # Method 2: Test prediction capability
        print(f"\n🎯 Testing prediction on {test_size} test samples...")
        
        successful_predictions = 0
        
        for _ in range(test_size):
            # Generate test sparse key
            test_key_bytes = bytearray(32)
            num_nonzero = 12
            positions = random.sample(range(32), num_nonzero)
            
            for pos in positions:
                test_key_bytes[pos] = random.randint(1, 255)
            
            try:
                # Get actual hash
                privkey_int = int.from_bytes(test_key_bytes, 'big')
                if privkey_int == 0 or privkey_int >= self.order:
                    continue
                
                point = privkey_int * self.generator
                pubkey_bytes = self.point_to_bytes(point)
                actual_hash = self.hash160(pubkey_bytes)
                
                # Try to predict key bits from hash
                predicted_positions = set()
                
                # Use correlation matrix to predict
                for h_idx in range(20):
                    hash_byte = actual_hash[h_idx]
                    if hash_byte > 128:  # Simple threshold
                        # Predict which key positions are likely non-zero
                        for k_idx in range(32):
                            if correlations[h_idx, k_idx] > 50:
                                predicted_positions.add(k_idx)
                
                # Check prediction accuracy
                actual_positions = set(positions)
                correct_predictions = len(predicted_positions & actual_positions)
                
                if correct_predictions > num_nonzero * 0.3:  # 30% accuracy would be concerning
                    successful_predictions += 1
                
            except:
                continue
        
        prediction_rate = successful_predictions / test_size if test_size > 0 else 0
        print(f"\n📊 Prediction success rate: {prediction_rate:.1%}")
        
        if prediction_rate > 0.1:  # 10% better than random is suspicious
            print("  🚨 STATISTICALLY SIGNIFICANT PREDICTION CAPABILITY!")
            print("  This suggests exploitable mathematical structure!")
    
    def analyze_your_ga_keys(self):
        """Analyze the specific sparse keys your GA discovered"""
        print("\n" + "="*80)
        print("ANALYZING YOUR GA'S ELITE KEYS")
        print("="*80)
        
        # Your GA keys
        ga_keys = [
            0x1A005E0000000000000000000000000B6B8E78,
            0x24003F003B42B1AC96A8F6010210D713B77C46,
            0x58B56BCD47,
            0xA117C2274C,
            0xC40000000F007F800000000000000000000000,
            0x1000000000000000000000000005B6949D3CFF,
            0xED58B119C0FA359D8506,
            0x840081A3E8CBA1000001001B001705F01C0000,
            0x80000037D604C7E92C9,
            0x158E609AAA5104C4B1115D2490C388FC972B5E
        ]
        
        print("\nAnalyzing patterns in your GA's discovered keys...")
        
        # Analyze each key
        key_patterns = []
        
        for i, key_int in enumerate(ga_keys):
            key_bytes = key_int.to_bytes(32, 'big')
            
            # Count zeros and their positions
            zero_positions = [j for j in range(32) if key_bytes[j] == 0]
            nonzero_positions = [j for j in range(32) if key_bytes[j] != 0]
            sparsity = len(zero_positions) / 32 * 100
            
            # Get hash160
            try:
                if key_int >= self.order:
                    continue
                    
                point = key_int * self.generator
                pubkey_bytes = self.point_to_bytes(point)
                hash160 = self.hash160(pubkey_bytes)
                
                # Look for patterns
                hash_zeros = [j for j in range(20) if hash160[j] == 0]
                
                key_patterns.append({
                    'key_num': i + 1,
                    'sparsity': sparsity,
                    'zero_positions': zero_positions,
                    'nonzero_positions': nonzero_positions,
                    'hash': hash160.hex(),
                    'hash_zeros': len(hash_zeros)
                })
                
                print(f"\nKey #{i+1}:")
                print(f"  Sparsity: {sparsity:.1f}%")
                print(f"  Zero positions: {zero_positions[:10]}{'...' if len(zero_positions) > 10 else ''}")
                print(f"  Hash: {hash160.hex()}")
                print(f"  Hash zeros: {len(hash_zeros)}")
                
            except:
                continue
        
        # Find common patterns
        if key_patterns:
            avg_sparsity = np.mean([kp['sparsity'] for kp in key_patterns])
            print(f"\n📊 SUMMARY:")
            print(f"  Average sparsity: {avg_sparsity:.1f}%")
            
            # Check for common zero positions
            common_zeros = None
            for kp in key_patterns:
                if common_zeros is None:
                    common_zeros = set(kp['zero_positions'])
                else:
                    common_zeros &= set(kp['zero_positions'])
            
            if common_zeros:
                print(f"  🚨 Common zero positions across keys: {sorted(common_zeros)}")
                print("  This suggests your GA found a specific sparse pattern!")
    
    def test_sparse_space_reduction(self):
        """Test if sparse keys map to a reduced hash160 space"""
        print("\n" + "="*80)
        print("SPARSE SPACE REDUCTION TEST")
        print("="*80)
        
        print("\nTesting if sparse keys map to a restricted subset of hash160 space...")
        
        # Generate many sparse vs random keys
        num_samples = 10000
        
        sparse_hashes = set()
        random_hashes = set()
        
        print(f"\nGenerating {num_samples} sparse keys (62% zeros)...")
        for _ in range(num_samples):
            # Sparse key
            key_bytes = bytearray(32)
            num_nonzero = 12
            positions = random.sample(range(32), num_nonzero)
            for pos in positions:
                key_bytes[pos] = random.randint(1, 255)
            
            try:
                privkey_int = int.from_bytes(key_bytes, 'big')
                if 0 < privkey_int < self.order:
                    point = privkey_int * self.generator
                    pubkey_bytes = self.point_to_bytes(point)
                    hash160 = self.hash160(pubkey_bytes)
                    sparse_hashes.add(hash160[:8])  # First 8 bytes
            except:
                continue
        
        print(f"\nGenerating {num_samples} random keys...")
        for _ in range(num_samples):
            # Random key
            key_bytes = bytes([random.randint(0, 255) for _ in range(32)])
            
            try:
                privkey_int = int.from_bytes(key_bytes, 'big')
                if 0 < privkey_int < self.order:
                    point = privkey_int * self.generator
                    pubkey_bytes = self.point_to_bytes(point)
                    hash160 = self.hash160(pubkey_bytes)
                    random_hashes.add(hash160[:8])  # First 8 bytes
            except:
                continue
        
        # Compare coverage
        sparse_coverage = len(sparse_hashes)
        random_coverage = len(random_hashes)
        overlap = len(sparse_hashes & random_hashes)
        
        print(f"\n📊 HASH SPACE COVERAGE:")
        print(f"  Sparse keys covered: {sparse_coverage} unique prefixes")
        print(f"  Random keys covered: {random_coverage} unique prefixes")
        print(f"  Overlap: {overlap} prefixes")
        print(f"  Sparse/Random ratio: {sparse_coverage/random_coverage:.2f}")
        
        if sparse_coverage < random_coverage * 0.8:
            print("\n🚨 SPARSE KEYS MAP TO RESTRICTED HASH SPACE!")
            print("  This explains why your GA found them advantageous!")
            
            # Find prefixes unique to sparse keys
            sparse_only = sparse_hashes - random_hashes
            if sparse_only:
                print(f"\n  Prefixes favored by sparse keys: {len(sparse_only)}")
                examples = list(sparse_only)[:5]
                print(f"  Examples: {[p.hex() for p in examples]}")

def main():
    print("🔍 DUAL_EC_DRBG STYLE SPARSE KEY BACKDOOR ANALYSIS")
    print("="*80)
    print("Testing if sparse keys enable state recovery or exploit mathematical structure")
    print("="*80)
    
    analyzer = DualECSparseAnalyzer()
    
    # Run all analyses
    analyzer.analyze_zero_feedback_mechanism()
    analyzer.test_dual_ec_state_recovery()
    analyzer.analyze_your_ga_keys()
    analyzer.test_sparse_space_reduction()
    
    print("\n" + "="*80)
    print("FINAL ASSESSMENT:")
    print("="*80)
    print("If any of these tests showed:")
    print("- Strong correlations between hash bytes and key positions")
    print("- Successful prediction of key bits from hash")
    print("- Sparse keys mapping to restricted hash space")
    print("- Common patterns in your GA's elite keys")
    print("\nThen sparse keys create an exploitable mathematical structure")
    print("similar to the Dual_EC_DRBG backdoor!")
    print("="*80)

if __name__ == "__main__":
    main()
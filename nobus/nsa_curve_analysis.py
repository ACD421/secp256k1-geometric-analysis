#!/usr/bin/env python3
"""
Fast Universal Cryptographic Backdoor Detection Test
Quick validation of universal compromise theory
"""

import os
import sys
import time
import json
import random
import hashlib
import secrets
import statistics
from typing import List, Dict, Tuple
import platform

try:
    import numpy as np
    from Crypto.Random import get_random_bytes
    from Crypto.Hash import SHA256, RIPEMD160
except ImportError as e:
    print(f"Missing: {e}")
    print("Run: pip install numpy pycryptodome")
    sys.exit(1)

def hamming_distance(a: bytes, b: bytes) -> int:
    """Calculate Hamming distance between two byte strings"""
    if len(a) != len(b):
        return max(len(a), len(b)) * 8
    return sum(bin(x ^ y).count('1') for x, y in zip(a, b))

class FastBackdoorTester:
    def __init__(self):
        self.results = {}
        self.system_info = {
            'platform': platform.platform(),
            'python_version': sys.version,
            'processor': platform.processor(),
            'timestamp': time.time()
        }
        
    def test_pure_randomness_sources(self, iterations=1000) -> Dict:
        """Test different sources of randomness - FAST"""
        print("🎲 Testing Pure Randomness Sources...")
        
        target = b'\x42' * 20  # Simple fixed target
        results = {}
        
        # Test different random sources
        random_sources = {
            'secrets.token_bytes': lambda: secrets.token_bytes(20),
            'os.urandom': lambda: os.urandom(20),
            'random.randbytes': lambda: random.randbytes(20),
            'crypto.random': lambda: get_random_bytes(20),
            'numpy.random': lambda: np.random.bytes(20)
        }
        
        for source_name, source_func in random_sources.items():
            print(f"  Testing {source_name}...")
            distances = []
            best_distance = float('inf')
            
            try:
                for _ in range(iterations):
                    random_bytes = source_func()
                    distance = hamming_distance(target, random_bytes)
                    distances.append(distance)
                    if distance < best_distance:
                        best_distance = distance
                
                avg_distance = statistics.mean(distances)
                expected_distance = 80.0  # Expected for 20 bytes
                improvement = expected_distance - best_distance
                
                results[source_name] = {
                    'best_distance': best_distance,
                    'avg_distance': avg_distance,
                    'improvement': improvement,
                    'suspicious': improvement > 5.0  # Should be ~0
                }
                
                status = "🚨 SUSPICIOUS" if improvement > 5.0 else "✅ Normal"
                print(f"    {status}: Best={best_distance}, Avg={avg_distance:.1f}, Improvement={improvement:.1f}")
                
            except Exception as e:
                results[source_name] = {'error': str(e)}
                print(f"    ❌ Error: {e}")
        
        return results
    
    def test_hash_functions_isolated(self, iterations=1000) -> Dict:
        """Test hash functions with known patterns - FAST"""
        print("🔐 Testing Hash Functions in Isolation...")
        
        results = {}
        target_hash = b'\x42' * 32  # Fixed target for SHA256
        target_ripemd = b'\x42' * 20  # Fixed target for RIPEMD160
        
        # Test SHA256
        print("  Testing SHA256...")
        distances = []
        best_distance = float('inf')
        
        for i in range(iterations):
            # Use sequential inputs to test for patterns
            input_data = i.to_bytes(32, 'big')
            hash_output = hashlib.sha256(input_data).digest()
            distance = hamming_distance(target_hash, hash_output)
            distances.append(distance)
            if distance < best_distance:
                best_distance = distance
        
        avg_distance = statistics.mean(distances)
        improvement = 128.0 - best_distance  # Expected ~128 for 32 bytes
        results['SHA256'] = {
            'best_distance': best_distance,
            'avg_distance': avg_distance,
            'improvement': improvement,
            'suspicious': improvement > 10.0
        }
        
        status = "🚨 SUSPICIOUS" if improvement > 10.0 else "✅ Normal"
        print(f"    {status}: Best={best_distance}, Improvement={improvement:.1f}")
        
        # Test RIPEMD160
        print("  Testing RIPEMD160...")
        distances = []
        best_distance = float('inf')
        
        for i in range(iterations):
            input_data = i.to_bytes(32, 'big')
            h = RIPEMD160.new()
            h.update(input_data)
            hash_output = h.digest()
            distance = hamming_distance(target_ripemd, hash_output)
            distances.append(distance)
            if distance < best_distance:
                best_distance = distance
        
        avg_distance = statistics.mean(distances)
        improvement = 80.0 - best_distance  # Expected ~80 for 20 bytes
        results['RIPEMD160'] = {
            'best_distance': best_distance,
            'avg_distance': avg_distance,
            'improvement': improvement,
            'suspicious': improvement > 5.0
        }
        
        status = "🚨 SUSPICIOUS" if improvement > 5.0 else "✅ Normal"
        print(f"    {status}: Best={best_distance}, Improvement={improvement:.1f}")
        
        return results
    
    def test_bit_patterns(self, iterations=1000) -> Dict:
        """Test for systematic bit patterns - FAST"""
        print("🔢 Testing Bit Patterns...")
        
        results = {}
        target = 0x4242424242424242424242424242424242424242  # Fixed bit pattern
        
        # Test different bit generation methods
        patterns = {
            'sequential': lambda i: i,
            'random_int': lambda i: secrets.randbits(160),
            'os_random_int': lambda i: int.from_bytes(os.urandom(20), 'big'),
            'xor_pattern': lambda i: i ^ 0xAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA,
            'crypto_random_int': lambda i: int.from_bytes(get_random_bytes(20), 'big')
        }
        
        for pattern_name, pattern_func in patterns.items():
            print(f"  Testing {pattern_name}...")
            best_distance = float('inf')
            
            try:
                for i in range(iterations):
                    test_value = pattern_func(i)
                    distance = bin(target ^ test_value).count('1')
                    if distance < best_distance:
                        best_distance = distance
                
                improvement = 80.0 - best_distance  # Expected ~80 for 160 bits
                results[pattern_name] = {
                    'best_distance': best_distance,
                    'improvement': improvement,
                    'suspicious': improvement > 5.0 and pattern_name != 'sequential'
                }
                
                expected_suspicious = pattern_name == 'sequential'
                actual_suspicious = improvement > 5.0
                
                if expected_suspicious and actual_suspicious:
                    status = "✅ Expected pattern"
                elif not expected_suspicious and actual_suspicious:
                    status = "🚨 UNEXPECTED PATTERN"
                else:
                    status = "✅ Normal"
                    
                print(f"    {status}: Best={best_distance}, Improvement={improvement:.1f}")
                
            except Exception as e:
                results[pattern_name] = {'error': str(e)}
                print(f"    ❌ Error: {e}")
        
        return results
    
    def test_cross_library_consistency(self, iterations=500) -> Dict:
        """Test if patterns are library-specific - FAST"""
        print("📚 Testing Cross-Library Consistency...")
        
        results = {}
        target = b'\x42' * 32
        
        # Test same operation with different libraries
        hash_implementations = {
            'hashlib_sha256': lambda data: hashlib.sha256(data).digest(),
            'crypto_sha256': lambda data: SHA256.new(data).digest(),
        }
        
        for impl_name, impl_func in hash_implementations.items():
            print(f"  Testing {impl_name}...")
            best_distance = float('inf')
            
            try:
                for i in range(iterations):
                    input_data = i.to_bytes(32, 'big')
                    hash_output = impl_func(input_data)
                    distance = hamming_distance(target, hash_output)
                    if distance < best_distance:
                        best_distance = distance
                
                improvement = 128.0 - best_distance
                results[impl_name] = {
                    'best_distance': best_distance,
                    'improvement': improvement,
                    'suspicious': improvement > 10.0
                }
                
                status = "🚨 SUSPICIOUS" if improvement > 10.0 else "✅ Normal"
                print(f"    {status}: Best={best_distance}, Improvement={improvement:.1f}")
                
            except Exception as e:
                results[impl_name] = {'error': str(e)}
                print(f"    ❌ Error: {e}")
        
        return results
    
    def test_methodology_validation(self, iterations=1000) -> Dict:
        """Test if our testing methodology itself is flawed - FAST"""
        print("🧪 Testing Methodology Validation...")
        
        results = {}
        
        # Test 1: Fixed vs Fixed (should be 0 distance always)
        print("  Test 1: Fixed vs Fixed...")
        fixed_a = b'\x42' * 20
        fixed_b = b'\x42' * 20
        distance = hamming_distance(fixed_a, fixed_b)
        results['fixed_vs_fixed'] = {
            'distance': distance,
            'correct': distance == 0
        }
        print(f"    Distance: {distance} (should be 0)")
        
        # Test 2: Fixed vs Different Fixed (should be predictable)
        print("  Test 2: Fixed vs Different Fixed...")
        fixed_c = b'\x24' * 20
        distance = hamming_distance(fixed_a, fixed_c)
        expected = bin(0x42 ^ 0x24).count('1') * 20  # Should be predictable
        results['fixed_vs_different'] = {
            'distance': distance,
            'expected': expected,
            'correct': distance == expected
        }
        print(f"    Distance: {distance}, Expected: {expected}")
        
        # Test 3: Statistical validation of random
        print("  Test 3: Statistical Validation...")
        target = b'\x00' * 20
        distances = []
        
        for _ in range(iterations):
            random_bytes = secrets.token_bytes(20)
            distance = hamming_distance(target, random_bytes)
            distances.append(distance)
        
        mean_dist = statistics.mean(distances)
        stdev_dist = statistics.stdev(distances)
        min_dist = min(distances)
        max_dist = max(distances)
        
        # For truly random 20-byte data vs all-zeros, expect:
        # Mean ~80 bits, Stdev ~4.5, Min ~65, Max ~95
        results['statistical_validation'] = {
            'mean': mean_dist,
            'stdev': stdev_dist,
            'min': min_dist,
            'max': max_dist,
            'mean_normal': 75 <= mean_dist <= 85,
            'stdev_normal': 3 <= stdev_dist <= 6,
            'min_reasonable': min_dist >= 60,
            'max_reasonable': max_dist <= 100
        }
        
        print(f"    Mean: {mean_dist:.1f} (expect ~80)")
        print(f"    Stdev: {stdev_dist:.1f} (expect ~4.5)")
        print(f"    Min: {min_dist} (expect ~65+)")
        print(f"    Max: {max_dist} (expect ~95-)")
        
        return results
    
    def run_all_tests(self) -> Dict:
        """Run all fast tests"""
        print("🚀 FAST UNIVERSAL BACKDOOR DETECTION SUITE")
        print("=" * 60)
        print(f"Platform: {self.system_info['platform']}")
        print(f"Python: {self.system_info['python_version']}")
        print("=" * 60)
        
        start_time = time.time()
        
        # Run all tests
        self.results['randomness_sources'] = self.test_pure_randomness_sources()
        self.results['hash_functions'] = self.test_hash_functions_isolated()
        self.results['bit_patterns'] = self.test_bit_patterns()
        self.results['cross_library'] = self.test_cross_library_consistency()
        self.results['methodology'] = self.test_methodology_validation()
        
        elapsed = time.time() - start_time
        
        # Analysis
        print("\n" + "=" * 60)
        print("🔍 ANALYSIS")
        print("=" * 60)
        
        suspicious_count = 0
        total_tests = 0
        
        for category, tests in self.results.items():
            if category == 'methodology':
                continue
                
            for test_name, result in tests.items():
                if isinstance(result, dict) and 'suspicious' in result:
                    total_tests += 1
                    if result['suspicious']:
                        suspicious_count += 1
                        print(f"🚨 SUSPICIOUS: {category}.{test_name}")
        
        print(f"\nSuspicious tests: {suspicious_count}/{total_tests}")
        print(f"Elapsed time: {elapsed:.1f} seconds")
        
        # Verdict
        if suspicious_count == 0:
            print("\n✅ NO UNIVERSAL BACKDOORS DETECTED")
            print("Previous results likely due to testing methodology issues")
        elif suspicious_count < total_tests // 2:
            print("\n⚠️  SOME SUSPICIOUS PATTERNS DETECTED")
            print("Targeted backdoors possible in specific components")
        else:
            print("\n🚨 WIDESPREAD SUSPICIOUS PATTERNS DETECTED")
            print("Universal cryptographic compromise possible")
        
        # Save results
        output = {
            'system_info': self.system_info,
            'results': self.results,
            'summary': {
                'suspicious_count': suspicious_count,
                'total_tests': total_tests,
                'elapsed_time': elapsed
            }
        }
        
        with open('fast_backdoor_results.json', 'w') as f:
            json.dump(output, f, indent=2)
        
        print(f"\n📁 Results saved to: fast_backdoor_results.json")
        
        return output

if __name__ == "__main__":
    tester = FastBackdoorTester()
    results = tester.run_all_tests()
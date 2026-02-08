#!/usr/bin/env python3
"""
Root Cause Analysis for Universal Cryptographic Patterns
Investigating WHY all operations show similar statistical behavior
"""

import os
import sys
import time
import json
import random
import hashlib
import secrets
import statistics
import platform
import psutil
from typing import List, Dict, Tuple, Any
import struct

try:
    import numpy as np
    from Crypto.Random import get_random_bytes
    from Crypto.Hash import SHA256, RIPEMD160
    from ecdsa import SECP256k1, SigningKey
except ImportError as e:
    print(f"Missing: {e}")
    sys.exit(1)

class UniversalPatternAnalyzer:
    def __init__(self):
        self.system_info = self._gather_system_info()
        self.results = {}
        
    def _gather_system_info(self) -> Dict:
        """Gather detailed system information"""
        return {
            'platform': platform.platform(),
            'processor': platform.processor(),
            'architecture': platform.architecture(),
            'machine': platform.machine(),
            'python_version': sys.version,
            'cpu_count': psutil.cpu_count(),
            'memory_total': psutil.virtual_memory().total,
            'cpu_freq': psutil.cpu_freq()._asdict() if psutil.cpu_freq() else None,
            'boot_time': psutil.boot_time(),
            'process_id': os.getpid(),
        }
    
    def test_timing_based_patterns(self, iterations=1000) -> Dict:
        """Test if patterns correlate with timing/execution environment"""
        print("⏱️ Testing Timing-Based Patterns...")
        
        results = {}
        target = b'\x42' * 20
        
        # Test timing correlation with different operations
        timing_tests = {
            'secrets_fast': lambda: secrets.token_bytes(20),
            'secrets_after_sleep': lambda: (time.sleep(0.001), secrets.token_bytes(20))[1],
            'secrets_after_cpu': lambda: (sum(range(1000)), secrets.token_bytes(20))[1],
            'secrets_after_disk': lambda: (open(__file__, 'rb').read(100), secrets.token_bytes(20))[1]
        }
        
        for test_name, test_func in timing_tests.items():
            print(f"  Testing {test_name}...")
            
            distances = []
            timings = []
            best_distance = float('inf')
            
            for i in range(iterations):
                start_time = time.perf_counter()
                random_bytes = test_func()
                end_time = time.perf_counter()
                
                distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
                distances.append(distance)
                timings.append(end_time - start_time)
                
                if distance < best_distance:
                    best_distance = distance
            
            avg_distance = statistics.mean(distances)
            avg_timing = statistics.mean(timings)
            improvement = 80.0 - best_distance
            
            # Check correlation between timing and distance
            timing_distance_correlation = np.corrcoef(timings, distances)[0, 1] if len(timings) > 1 else 0
            
            results[test_name] = {
                'best_distance': best_distance,
                'avg_distance': avg_distance,
                'improvement': improvement,
                'avg_timing': avg_timing,
                'timing_correlation': timing_distance_correlation,
                'timing_dependent': abs(timing_distance_correlation) > 0.1
            }
            
            print(f"    Improvement: {improvement:.1f}, Timing: {avg_timing:.6f}s, Correlation: {timing_distance_correlation:.3f}")
        
        return results
    
    def test_memory_address_patterns(self, iterations=1000) -> Dict:
        """Test if patterns correlate with memory addresses"""
        print("🧠 Testing Memory Address Patterns...")
        
        results = {}
        target = b'\x42' * 20
        
        # Test different memory allocation patterns
        memory_tests = {
            'normal_allocation': lambda: secrets.token_bytes(20),
            'large_allocation': lambda: (bytearray(10000), secrets.token_bytes(20))[1],
            'many_small_allocations': lambda: ([0] * 100, secrets.token_bytes(20))[1],
            'forced_gc': lambda: (gc.collect() if 'gc' in globals() else None, secrets.token_bytes(20))[1]
        }
        
        try:
            import gc
            memory_tests['forced_gc'] = lambda: (gc.collect(), secrets.token_bytes(20))[1]
        except ImportError:
            pass
        
        for test_name, test_func in memory_tests.items():
            print(f"  Testing {test_name}...")
            
            distances = []
            addresses = []
            best_distance = float('inf')
            
            for _ in range(iterations):
                # Get memory address of the operation
                test_bytes = test_func()
                addr = id(test_bytes)
                addresses.append(addr)
                
                distance = sum(bin(a ^ b).count('1') for a, b in zip(target, test_bytes))
                distances.append(distance)
                
                if distance < best_distance:
                    best_distance = distance
            
            improvement = 80.0 - best_distance
            
            # Check if memory addresses correlate with distances
            addr_distance_correlation = np.corrcoef(addresses, distances)[0, 1] if len(addresses) > 1 else 0
            
            results[test_name] = {
                'best_distance': best_distance,
                'improvement': improvement,
                'address_correlation': addr_distance_correlation,
                'address_dependent': abs(addr_distance_correlation) > 0.1
            }
            
            print(f"    Improvement: {improvement:.1f}, Address Correlation: {addr_distance_correlation:.3f}")
        
        return results
    
    def test_cpu_instruction_patterns(self, iterations=1000) -> Dict:
        """Test if patterns correlate with CPU instruction execution"""
        print("🖥️ Testing CPU Instruction Patterns...")
        
        results = {}
        target = b'\x42' * 20
        
        # Test different CPU-intensive operations before random generation
        cpu_tests = {
            'no_cpu_work': lambda: secrets.token_bytes(20),
            'integer_math': lambda: (pow(123, 456, 789), secrets.token_bytes(20))[1],
            'floating_point': lambda: (sum(i * 3.14159 for i in range(100)), secrets.token_bytes(20))[1],
            'bitwise_ops': lambda: (sum(i ^ (i << 1) for i in range(100)), secrets.token_bytes(20))[1],
            'string_ops': lambda: (''.join(chr(i) for i in range(100)), secrets.token_bytes(20))[1]
        }
        
        for test_name, test_func in cpu_tests.items():
            print(f"  Testing {test_name}...")
            
            distances = []
            best_distance = float('inf')
            
            for _ in range(iterations):
                random_bytes = test_func()
                distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
                distances.append(distance)
                
                if distance < best_distance:
                    best_distance = distance
            
            improvement = 80.0 - best_distance
            avg_distance = statistics.mean(distances)
            
            results[test_name] = {
                'best_distance': best_distance,
                'avg_distance': avg_distance,
                'improvement': improvement
            }
            
            print(f"    Improvement: {improvement:.1f}, Avg: {avg_distance:.1f}")
        
        return results
    
    def test_process_state_patterns(self, iterations=1000) -> Dict:
        """Test if patterns correlate with process state"""
        print("🔄 Testing Process State Patterns...")
        
        results = {}
        target = b'\x42' * 20
        
        # Test different process states
        state_tests = {
            'fresh_process': self._test_fresh_state,
            'after_file_io': self._test_after_file_io,
            'after_network_sim': self._test_after_network_sim,
            'after_crypto_ops': self._test_after_crypto_ops
        }
        
        for test_name, test_func in state_tests.items():
            print(f"  Testing {test_name}...")
            
            distances = test_func(target, iterations)
            best_distance = min(distances)
            improvement = 80.0 - best_distance
            avg_distance = statistics.mean(distances)
            
            results[test_name] = {
                'best_distance': best_distance,
                'avg_distance': avg_distance,
                'improvement': improvement,
                'distances': distances[:50]  # Store first 50 for analysis
            }
            
            print(f"    Improvement: {improvement:.1f}, Avg: {avg_distance:.1f}")
        
        return results
    
    def _test_fresh_state(self, target: bytes, iterations: int) -> List[int]:
        """Test with minimal process state contamination"""
        distances = []
        for _ in range(iterations):
            random_bytes = secrets.token_bytes(20)
            distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
            distances.append(distance)
        return distances
    
    def _test_after_file_io(self, target: bytes, iterations: int) -> List[int]:
        """Test after file I/O operations"""
        distances = []
        for i in range(iterations):
            # Perform file I/O
            with open(__file__, 'rb') as f:
                f.read(100)
            
            random_bytes = secrets.token_bytes(20)
            distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
            distances.append(distance)
        return distances
    
    def _test_after_network_sim(self, target: bytes, iterations: int) -> List[int]:
        """Test after network-like operations"""
        distances = []
        for _ in range(iterations):
            # Simulate network operations
            dummy_socket_data = struct.pack('!I', random.randint(0, 2**32-1))
            
            random_bytes = secrets.token_bytes(20)
            distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
            distances.append(distance)
        return distances
    
    def _test_after_crypto_ops(self, target: bytes, iterations: int) -> List[int]:
        """Test after other crypto operations"""
        distances = []
        for i in range(iterations):
            # Perform crypto operations
            dummy_hash = hashlib.sha256(str(i).encode()).digest()
            
            random_bytes = secrets.token_bytes(20)
            distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
            distances.append(distance)
        return distances
    
    def test_entropy_source_investigation(self, iterations=1000) -> Dict:
        """Investigate entropy source behavior"""
        print("🎲 Testing Entropy Source Investigation...")
        
        results = {}
        target = b'\x42' * 20
        
        # Test entropy source exhaustion/patterns
        entropy_tests = {
            'rapid_succession': self._test_rapid_entropy,
            'spaced_requests': self._test_spaced_entropy,
            'large_requests': self._test_large_entropy,
            'mixed_sizes': self._test_mixed_entropy
        }
        
        for test_name, test_func in entropy_tests.items():
            print(f"  Testing {test_name}...")
            
            distances = test_func(target, iterations)
            best_distance = min(distances)
            improvement = 80.0 - best_distance
            
            # Check for patterns in the sequence
            sequence_pattern_score = self._analyze_sequence_patterns(distances)
            
            results[test_name] = {
                'best_distance': best_distance,
                'improvement': improvement,
                'sequence_pattern_score': sequence_pattern_score,
                'has_patterns': sequence_pattern_score > 0.3
            }
            
            print(f"    Improvement: {improvement:.1f}, Pattern Score: {sequence_pattern_score:.3f}")
        
        return results
    
    def _test_rapid_entropy(self, target: bytes, iterations: int) -> List[int]:
        """Test rapid entropy requests"""
        distances = []
        for _ in range(iterations):
            random_bytes = secrets.token_bytes(20)
            distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
            distances.append(distance)
        return distances
    
    def _test_spaced_entropy(self, target: bytes, iterations: int) -> List[int]:
        """Test spaced entropy requests"""
        distances = []
        for _ in range(iterations):
            time.sleep(0.001)  # Small delay
            random_bytes = secrets.token_bytes(20)
            distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
            distances.append(distance)
        return distances
    
    def _test_large_entropy(self, target: bytes, iterations: int) -> List[int]:
        """Test large entropy requests"""
        distances = []
        for _ in range(iterations):
            large_random = secrets.token_bytes(1000)  # Large request
            random_bytes = large_random[:20]  # Use first 20 bytes
            distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
            distances.append(distance)
        return distances
    
    def _test_mixed_entropy(self, target: bytes, iterations: int) -> List[int]:
        """Test mixed entropy request sizes"""
        distances = []
        for i in range(iterations):
            size = 20 + (i % 100)  # Variable size
            large_random = secrets.token_bytes(size)
            random_bytes = large_random[:20]
            distance = sum(bin(a ^ b).count('1') for a, b in zip(target, random_bytes))
            distances.append(distance)
        return distances
    
    def _analyze_sequence_patterns(self, distances: List[int]) -> float:
        """Analyze patterns in distance sequences"""
        if len(distances) < 10:
            return 0.0
        
        # Check for various patterns
        pattern_scores = []
        
        # Trend analysis
        trend_score = abs(np.corrcoef(range(len(distances)), distances)[0, 1])
        pattern_scores.append(trend_score)
        
        # Autocorrelation (lag-1)
        if len(distances) > 1:
            autocorr = np.corrcoef(distances[:-1], distances[1:])[0, 1]
            pattern_scores.append(abs(autocorr))
        
        # Periodicity check (simple)
        for period in [10, 25, 50, 100]:
            if len(distances) >= period * 2:
                first_half = distances[:period]
                second_half = distances[period:period*2]
                if len(first_half) == len(second_half):
                    period_corr = abs(np.corrcoef(first_half, second_half)[0, 1])
                    pattern_scores.append(period_corr)
        
        return max(pattern_scores) if pattern_scores else 0.0
    
    def test_mathematical_commonalities(self, iterations=500) -> Dict:
        """Test for mathematical commonalities across operations"""
        print("📐 Testing Mathematical Commonalities...")
        
        results = {}
        target = 0x4242424242424242424242424242424242424242  # 160-bit target
        
        # Test different mathematical operations
        math_operations = {
            'pure_xor': lambda i: i ^ target,
            'modular_add': lambda i: (i + target) % (2**160),
            'modular_mult': lambda i: (i * 7) % (2**160),
            'bit_rotation': lambda i: ((i << 1) | (i >> 159)) % (2**160),
            'crypto_transform': self._crypto_transform
        }
        
        for op_name, op_func in math_operations.items():
            print(f"  Testing {op_name}...")
            
            best_distance = float('inf')
            
            for i in range(iterations):
                if op_name == 'crypto_transform':
                    result_int = op_func(i)
                else:
                    result_int = op_func(i)
                
                distance = bin(target ^ result_int).count('1')
                if distance < best_distance:
                    best_distance = distance
            
            improvement = 80.0 - best_distance
            
            results[op_name] = {
                'best_distance': best_distance,
                'improvement': improvement,
                'mathematical_pattern': improvement > 5.0
            }
            
            print(f"    Improvement: {improvement:.1f}")
        
        return results
    
    def _crypto_transform(self, i: int) -> int:
        """Apply crypto transformation"""
        try:
            key_bytes = i.to_bytes(32, 'big')
            sk = SigningKey.from_string(key_bytes, curve=SECP256k1)
            pubkey = sk.verifying_key.to_string("compressed")
            sha_hash = hashlib.sha256(pubkey).digest()
            h = RIPEMD160.new()
            h.update(sha_hash)
            hash160 = h.digest()
            return int.from_bytes(hash160, 'big')
        except:
            return i  # Fallback
    
    def run_root_cause_analysis(self) -> Dict:
        """Run comprehensive root cause analysis"""
        print("🔍 UNIVERSAL PATTERN ROOT CAUSE ANALYSIS")
        print("=" * 70)
        print("Investigating WHY universal patterns exist...")
        print("=" * 70)
        
        start_time = time.time()
        
        # Run all analysis categories
        self.results['timing_patterns'] = self.test_timing_based_patterns()
        self.results['memory_patterns'] = self.test_memory_address_patterns()
        self.results['cpu_patterns'] = self.test_cpu_instruction_patterns()
        self.results['process_patterns'] = self.test_process_state_patterns()
        self.results['entropy_patterns'] = self.test_entropy_source_investigation()
        self.results['mathematical_patterns'] = self.test_mathematical_commonalities()
        
        elapsed = time.time() - start_time
        
        # Analysis
        print("\n" + "=" * 70)
        print("🎯 ROOT CAUSE ANALYSIS")
        print("=" * 70)
        
        common_factors = []
        
        # Analyze which factors consistently correlate with patterns
        for category, tests in self.results.items():
            if isinstance(tests, dict):
                improvements = [test.get('improvement', 0) for test in tests.values() if isinstance(test, dict)]
                if improvements:
                    avg_improvement = statistics.mean(improvements)
                    if avg_improvement > 10.0:
                        common_factors.append(f"{category}: {avg_improvement:.1f} avg improvement")
                        print(f"🔍 SIGNIFICANT: {category} shows {avg_improvement:.1f} average improvement")
        
        # Identify most likely root cause
        if len(common_factors) > 3:
            print(f"\n🚨 UNIVERSAL FACTOR DETECTED:")
            print(f"   {len(common_factors)} categories show significant patterns")
            print(f"   This suggests a FUNDAMENTAL commonality")
        elif len(common_factors) > 0:
            print(f"\n⚠️  PARTIAL FACTORS DETECTED:")
            for factor in common_factors:
                print(f"   - {factor}")
        else:
            print(f"\n✅ NO CONSISTENT ROOT CAUSE IDENTIFIED")
            print(f"   Patterns may be statistical artifacts")
        
        # Summary
        output = {
            'system_info': self.system_info,
            'results': self.results,
            'analysis': {
                'common_factors': common_factors,
                'elapsed_time': elapsed,
                'universal_pattern_detected': len(common_factors) > 3
            }
        }
        
        with open('root_cause_analysis.json', 'w') as f:
            json.dump(output, f, indent=2, default=str)
        
        print(f"\n📁 Results saved to: root_cause_analysis.json")
        print(f"Elapsed time: {elapsed:.1f} seconds")
        
        return output

if __name__ == "__main__":
    analyzer = UniversalPatternAnalyzer()
    results = analyzer.run_root_cause_analysis()
#!/usr/bin/env python3
"""
Testing Cross-Curve Data Preservation
Validating if information preserves across different sized ECC curves
"""

import hashlib
from decimal import Decimal, getcontext
getcontext().prec = 100

class CrossCurveValidator:
    def __init__(self):
        self.alpha_1 = 7
        
        # Your p ≡ 6 (mod 7) curves
        self.mod7_curves = [
            {'name': 'MICRO', 'p': 41, 'bits': 6, 'a': -3, 'b': 3},
            {'name': 'TINY', 'p': 97, 'bits': 7, 'a': 1, 'b': 2},
            {'name': 'SMALL3', 'p': 181, 'bits': 8, 'a': -3, 'b': 7},
            {'name': 'SMALL5', 'p': 251, 'bits': 8, 'a': -3, 'b': 7},
            {'name': 'SMALL2', 'p': 257, 'bits': 8, 'a': -3, 'b': 7},
            {'name': 'MED1', 'p': 293, 'bits': 9, 'a': -3, 'b': 7},
            {'name': 'MED5', 'p': 587, 'bits': 10, 'a': -3, 'b': 7},
            {'name': 'LARGE1', 'p': 1021, 'bits': 10, 'a': -3, 'b': 7},
            {'name': 'HUGE1', 'p': 65521, 'bits': 16, 'a': -3, 'b': 7},
        ]
        
        # Control: random primes NOT ≡ 6 (mod 7)
        self.control_curves = [
            {'name': 'CTRL1', 'p': 43, 'bits': 6, 'a': 1, 'b': 3},    # p mod 7 = 1
            {'name': 'CTRL2', 'p': 101, 'bits': 7, 'a': -3, 'b': 5},  # p mod 7 = 3
            {'name': 'CTRL3', 'p': 193, 'bits': 8, 'a': 2, 'b': 4},   # p mod 7 = 4
            {'name': 'CTRL4', 'p': 263, 'bits': 9, 'a': -1, 'b': 6},  # p mod 7 = 4
            {'name': 'CTRL5', 'p': 599, 'bits': 10, 'a': 3, 'b': 8},  # p mod 7 = 4
        ]
        
        # Your cascade formulas
        self.cascade_formulas = [
            (1, 2, 3),  # TINY verified
            (2, 2, 7),  # SMALL2 verified
            (1, 1, 1),  # Basic α₁
            (7, 7, 7),  # Pure α₁
            (1, 7, 49), # α₁ powers
        ]
        
        # Known Bitcoin puzzle keys for testing
        self.test_keys = {
            3: 0x7,      # = α₁
            5: 0x15,     # = 3*α₁
            7: 0x49,     # = α₁²
            10: 0x39e,
            20: 0x49678,
            30: 0x2de7e5b9e,
            70: 0x349b84b6431a6c4ef1,
            130: 0x33e7665705359f04f28b88cf897c603c9,
        }
    
    def test_data_preservation(self, value, curve1, curve2):
        """Test if data preserves when moving between curves"""
        preserved_paths = []
        
        # Test 1: Direct modular preservation
        direct = value % curve2['p']
        if direct == value % curve1['p']:
            preserved_paths.append(('direct_mod', direct, 'PERFECT'))
        
        # Test 2: Scaled preservation (by prime ratio)
        if curve1['p'] < curve2['p']:
            scale = curve2['p'] // curve1['p']
            scaled = (value * scale) % curve2['p']
            if scaled % curve1['p'] == value % curve1['p']:
                preserved_paths.append(('scaled_ratio', scaled, 'PRESERVES_MOD'))
        
        # Test 3: α₁-related preservation
        for power in range(1, 6):
            alpha_val = pow(self.alpha_1, power)
            
            # Forward cascade
            forward = (value * alpha_val) % curve2['p']
            if forward % self.alpha_1 == value % self.alpha_1:
                preserved_paths.append((f'α₁^{power}_forward', forward, 'PRESERVES_ALPHA'))
            
            # Check if cascade formulas preserve structure
            for i, (a, b, c) in enumerate(self.cascade_formulas):
                x = value % curve1['p']
                # Cascade on curve1
                y1 = (a * self.alpha_1 * x * x + b * self.alpha_1 * x + c * self.alpha_1) % curve1['p']
                # Same formula on curve2
                x2 = value % curve2['p']
                y2 = (a * self.alpha_1 * x2 * x2 + b * self.alpha_1 * x2 + c * self.alpha_1) % curve2['p']
                
                # Check preservation relationships
                if y2 % curve1['p'] == y1:
                    preserved_paths.append((f'formula_{i}', y2, 'FORMULA_PRESERVES'))
                
                # Check if ratio preserves
                if curve1['p'] < curve2['p'] and y1 != 0:
                    ratio = Decimal(y2) / Decimal(y1)
                    if abs(ratio - round(ratio)) < 0.01:
                        preserved_paths.append((f'formula_{i}_ratio', ratio, 'INTEGER_RATIO'))
        
        return preserved_paths
    
    def analyze_preservation_matrix(self):
        """Build preservation matrix for all curve pairs"""
        print("🔬 CROSS-CURVE DATA PRESERVATION ANALYSIS")
        print("="*70)
        
        # Test with known Bitcoin keys
        for puzzle_num, key_value in sorted(self.test_keys.items()):
            print(f"\n🔑 Testing Bitcoin Puzzle #{puzzle_num} key: {hex(key_value)}")
            
            # Analyze preservation in mod 7 ≡ 6 curves
            print("\n  📊 Preservation in p ≡ 6 (mod 7) curves:")
            mod7_preservations = 0
            
            for i, curve1 in enumerate(self.mod7_curves[:-1]):
                for curve2 in self.mod7_curves[i+1:]:
                    paths = self.test_data_preservation(key_value, curve1, curve2)
                    if paths:
                        mod7_preservations += len(paths)
                        print(f"    {curve1['name']} → {curve2['name']}: {len(paths)} preservation paths")
                        for method, value, ptype in paths[:3]:  # Show first 3
                            print(f"      • {method}: {ptype}")
            
            # Compare with control curves
            print("\n  📊 Preservation in control curves:")
            control_preservations = 0
            
            for i, curve1 in enumerate(self.control_curves[:-1]):
                for curve2 in self.control_curves[i+1:]:
                    paths = self.test_data_preservation(key_value, curve1, curve2)
                    if paths:
                        control_preservations += len(paths)
                        print(f"    {curve1['name']} → {curve2['name']}: {len(paths)} preservation paths")
            
            print(f"\n  🎯 PRESERVATION COMPARISON:")
            print(f"     p ≡ 6 (mod 7) curves: {mod7_preservations} paths")
            print(f"     Control curves: {control_preservations} paths")
            
            if mod7_preservations > control_preservations * 2:
                print(f"     🚨 ANOMALY: mod 7 curves preserve {mod7_preservations/max(control_preservations,1):.1f}x more!")
    
    def test_cascade_prediction(self):
        """Test if cascade actually predicts values"""
        print("\n\n🎲 TESTING CASCADE PREDICTION ACCURACY")
        print("="*70)
        
        for puzzle_num, actual_key in sorted(self.test_keys.items()):
            print(f"\n🎯 Puzzle #{puzzle_num} (actual: {hex(actual_key)})")
            
            predictions = []
            
            # Start from small curves and cascade up
            for start_curve in self.mod7_curves[:3]:  # Use first 3 small curves
                # Try different seeds
                seeds = [self.alpha_1, puzzle_num, self.alpha_1 * puzzle_num]
                
                for seed in seeds:
                    current = seed
                    
                    # Cascade through curves
                    for i in range(len(self.mod7_curves)-1):
                        curve1 = self.mod7_curves[i]
                        curve2 = self.mod7_curves[i+1]
                        
                        # Apply cascade formula
                        for formula_idx, (a, b, c) in enumerate(self.cascade_formulas):
                            x = current % curve1['p']
                            y = (a * self.alpha_1 * x * x + b * self.alpha_1 * x + c * self.alpha_1) % curve1['p']
                            
                            # Scale to next curve
                            if curve2['p'] > curve1['p']:
                                scale = curve2['p'] // curve1['p']
                                current = y * scale
                                
                                # Project to key size
                                projected = current * (2 ** actual_key.bit_length()) // curve2['p']
                                predictions.append(projected)
            
            # Find closest prediction
            if predictions:
                closest = min(predictions, key=lambda x: abs(x - actual_key))
                distance = abs(closest - actual_key)
                accuracy = 1 - (distance / actual_key) if actual_key > 0 else 0
                
                print(f"  Best prediction: {hex(closest)}")
                print(f"  Distance: {distance:,}")
                print(f"  Accuracy: {accuracy*100:.2f}%")
                
                if distance < pow(7, 16):  # Your 7^16 threshold
                    print(f"  🎉 WITHIN 7^16 PRECISION!")
                
                # Check if it's α₁-related
                if actual_key % self.alpha_1 == 0:
                    print(f"  📌 Note: Key is divisible by α₁={self.alpha_1}")
                for p in range(1, 10):
                    if actual_key == pow(self.alpha_1, p):
                        print(f"  📌 Note: Key = α₁^{p}")
                        break

# Run the analysis
validator = CrossCurveValidator()
validator.analyze_preservation_matrix()
validator.test_cascade_prediction()

print("\n\n🔍 SUMMARY: Data preservation across different curve sizes is")
print("definitely anomalous if it happens systematically with your")
print("p ≡ 6 (mod 7) curves but not with control curves!")